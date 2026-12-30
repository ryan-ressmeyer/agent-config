# /// script
# requires-python = ">=3.11"
# ///
"""Serve one trusted deck on loopback. Only the terminal chooses inputs and options."""

import contextlib
import copy
import fcntl
import json
import os
import secrets
import shutil
import subprocess
import threading
import tomllib
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import preview
from preview import marp_preview
from preview_media import media_files, send_file

SLIDE_POLICY = (
    "sandbox allow-same-origin; default-src 'none'; frame-ancestors 'self'; base-uri 'none'; "
    "img-src 'self' data:; media-src 'self' data:; font-src 'self' data:; "
    "style-src 'unsafe-inline' 'self'"
)


def prepare(root):
    out = root / "preview"
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise ValueError(f"expected a private directory at {out}")
    if shutil.which("git"):
        tracked = subprocess.run(
            ["git", "--no-optional-locks", "ls-files", "-z", "--", "preview"],
            cwd=root,
            check=False,
            capture_output=True,
        )
        if tracked.stdout:
            raise ValueError(
                f"{out} contains tracked files. Choose a deck without tracked preview files."
            )
    out.mkdir(mode=0o700, exist_ok=True)
    if not any(out.iterdir()):
        with (out / ".gitignore").open("x") as ignore:
            ignore.write("*\n")
    elif not (out / ".gitignore").is_file():
        raise ValueError(f"{out} is already in use. Move it aside before starting preview.")
    preview.validate_output(out, managed=True)
    return out


def configured(options, out):
    """Re-read deck defaults for each build so a bad save is recoverable in the browser."""
    args = copy.copy(options)
    if not args.config and (out / "settings.toml").is_file():
        args.config = out / "settings.toml"
    cfg = args.config or out.parent / "presentation.toml"
    conf = tomllib.loads(cfg.read_text()) if cfg.exists() else {}
    local = preview.timing.settings(
        conf.get("preview", {}), "preview", ("title", "legacy_cues", "mixed_notes", "partial")
    )
    args.title = args.title or local.get("title", out.parent.name)
    if not isinstance(args.title, str):
        raise TypeError("preview.title must be text")
    for flag in ("legacy_cues", "mixed_notes", "partial"):
        value = local.get(flag, flag == "partial")
        if type(value) is not bool:
            raise TypeError(f"preview.{flag} must be true or false")
        setattr(args, flag, getattr(args, flag) or value)
    return args


def stamp(path):
    try:
        info = path.stat()
        return info.st_ino, info.st_size, info.st_mtime_ns
    except OSError:
        return None


class Session:
    def __init__(self, options, engine, out, temp):
        self.options = options
        self.out = out
        self.root = out.parent
        self.temp = temp
        self.engine = lru_cache(maxsize=1)(engine)
        self.lock = threading.Lock()
        self.worker = None
        self.error = ""
        self.version = 0
        self.media = {}
        self.files = {}
        self.previous = {}
        self.checksum = None
        self.attempt = None
        self.dictionary = None
        self.page = self.controls()
        if (out / "index.html").exists():
            # Load trusted data into the installed player, never execute a saved page on localhost.
            html = (out / "index.html").read_text()
            saved = html.partition('id="deck">')[2].partition("</script>")[0]
            if saved:
                slides = json.loads(saved)
                if slides:
                    self.install(*self.snapshot(slides, out))

    def controls(self, version=0):
        controls = (preview.HERE / "live.html").read_text().replace("{{VERSION}}", str(version))
        if not version:
            return (
                '<!doctype html><html lang="en"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<link rel="icon" href="data:,"><title>Presentation preview</title>'
                '<body style="font:16px system-ui;margin:8vh auto;padding:1rem;max-width:46rem;'
                'background:#f8f9f6;color:#1b3436"><h2>Presentation preview</h2>'
                + controls
                + "</body></html>"
            ).encode()
        return controls

    def snapshot(self, slides, folder):
        media = media_files(slides, self.root)
        # Gecko rejects 'self' in a srcdoc policy. A real document under media/
        # gives relative assets a same-origin URL without a <base> exception.
        slides = slides.replace(marp_preview.media_policy(self.root), "", 1)
        version = self.version + 1
        frame = f"media/slides-{version}.html"
        payload = (folder / "timeline.json").read_text()
        page = preview.player_page(
            payload, {"src": frame}, self.controls(version), f"{version}/"
        ).encode()
        # Pin a coherent audio/timeline pair while the open tab finishes listening.
        dest = self.temp / f"{version}.wav"
        dest.unlink(missing_ok=True)
        checksum = json.loads(payload)["audio"]["sha256"]
        source = (
            self.files[f"{self.version}/narration.wav"]
            if checksum == self.checksum
            else folder / preview.AUDIO_FILE
        )
        os.link(source, dest)
        files = {
            f"{version}/narration.wav": dest,
            f"{version}/timeline.json": payload.encode(),
            frame: slides.encode(),
        }
        return page, media, files, checksum

    def install(self, page, media, files, checksum):
        self.checksum = checksum
        self.version += 1
        self.page, self.media = page, media
        for stale in self.previous.values():
            if isinstance(stale, Path):
                stale.unlink(missing_ok=True)
        self.previous, self.files = self.files, files

    def inputs(self):
        opts = self.options
        paths = {
            opts.slides,
            opts.script or self.root / "script.md",
            opts.config or self.root / "presentation.toml",
            self.out / "settings.toml",
            *self.media.values(),
            *self.root.glob(".marprc*"),
            *self.root.glob("marp.config.*"),
            *(self.root / "themes").rglob("*.css"),
            *(self.root / "themes").rglob("*.woff2"),
            *(self.root / "fonts").glob("*.woff2"),
        }
        if self.dictionary:
            paths.add(self.dictionary)
        return {p: stamp(p) for p in paths}

    def status(self):
        with self.lock:
            inputs = self.inputs()
            return {
                "version": self.version,
                "building": bool(self.worker),
                "error": self.error,
                "dirty": inputs != self.attempt,
                "change": str(hash(frozenset(inputs.items()))),
            }

    def update(self):
        with self.lock:
            if self.worker:
                return False
            self.error = ""
            self.attempt = self.inputs()
            self.worker = threading.Thread(target=self.build)
            self.worker.start()
            return True

    def build(self):
        try:
            args = configured(self.options, self.out)
            _, dictionary = preview.settings(args)
            with self.lock:
                if self.dictionary and self.dictionary != dictionary:
                    self.attempt.pop(self.dictionary, None)
                self.dictionary = dictionary
                if dictionary:
                    self.attempt.setdefault(dictionary, stamp(dictionary))
            data = preview.measure(args)
            with TemporaryDirectory(dir=self.out) as staging:
                folder = Path(staging)
                slides = preview.generate(
                    data,
                    folder,
                    args,
                    lambda voices, device, speed: self.engine(tuple(voices), device, speed),
                )
                bundle = self.snapshot(slides, folder)
                checksum = data["audio"]["sha256"]
                if self.status()["dirty"]:
                    return  # A second save would make this build stale.
                preview.publish(folder, self.out, checksum, managed=True)
                with self.lock:
                    old = set(self.media.values())
                    self.install(*bundle)
                    # Don't clear an edit made while rendering or synthesizing.
                    for path in old - set(self.media.values()):
                        self.attempt.pop(path, None)
                    for path in self.media.values():
                        self.attempt.setdefault(path, stamp(path))
        # Report renderer and model failures to the tab instead of losing the worker silently.
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            with self.lock:
                self.error = str(exc) or type(exc).__name__
        finally:
            with self.lock:
                self.worker = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Never log the private session URL or the stream of status requests.
        pass

    def reply(self, code, body=b"", mime="text/plain", *, slides=False):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "SAMEORIGIN" if slides else "DENY")
        if slides:
            self.send_header("Content-Security-Policy", SLIDE_POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            with contextlib.suppress(ConnectionError):
                self.wfile.write(body)

    def handle_request(self):
        server = self.server
        origin = "http://" + server.authority
        if (
            self.headers.get("Host") != server.authority
            or self.headers.get("Origin", origin) != origin
        ):
            return self.reply(403)
        path = urlsplit(self.path).path
        if not path.startswith(server.prefix):
            return self.reply(404)
        route = unquote(path[len(server.prefix) :])
        state = server.state
        if self.command == "POST":
            if route != "update" or self.headers.get("Origin") != origin:
                return self.reply(403)
            return self.reply(202 if state.update() else 409)
        if route == "status":
            return self.reply(200, json.dumps(state.status()).encode(), "application/json")
        if route in ("", "index.html"):
            return self.reply(200, state.page, "text/html")
        with state.lock:
            target = state.files.get(route) or state.previous.get(route)
            root = state.temp
            if target is None and route.startswith("media/"):
                target = state.media.get(route[6:])
                root = state.root
        if not target:
            return self.reply(404)
        if isinstance(target, bytes):
            if route.endswith(".html"):
                return self.reply(200, target, "text/html", slides=True)
            return self.reply(200, target, "application/json")
        send_file(self, target, root)

    do_HEAD = do_GET = do_POST = handle_request


@contextlib.contextmanager
def session(args, engine):
    if not args.slides.is_file():
        raise ValueError(f"missing {args.slides}. Start preview in the presentation directory.")
    args.slides = args.slides.resolve()
    out = prepare(args.slides.parent)
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f"preview is already running for {out.parent}") from exc
        with (
            TemporaryDirectory(dir=out) as temp,
            ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as http,
        ):
            host, port = http.server_address
            http.authority = f"{host}:{port}"
            http.prefix = "/" + secrets.token_urlsafe(24) + "/"
            http.url = "http://" + http.authority + http.prefix
            state = http.state = Session(args, engine, out, Path(temp))
            state.update()
            try:
                yield http
            finally:
                worker = state.worker
                if worker:
                    worker.join()
    finally:
        os.close(fd)


def run(args, engine):
    with session(args, engine) as http:
        print(f"Preview at {http.url}\nPress Ctrl+C to stop.", flush=True)
        if not args.no_open:
            webbrowser.open(http.url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
