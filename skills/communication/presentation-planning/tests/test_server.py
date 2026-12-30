# /// script
# requires-python = ">=3.11"
# ///
"""Run the loopback service against temporary presentations without a speech model."""

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

SPEECH = Path(__file__).resolve().parents[1] / "scripts" / "speech"
sys.path.insert(0, str(SPEECH))
import preview


@contextlib.contextmanager
def running(root, engine, *flags):
    import preview_server

    cli = preview.parser(serve=True)
    args = cli.parse_args(
        ["--slides", str(root / "slides.md"), "--cache-dir", str(root / "cache"), *flags]
    )
    with preview_server.session(args, engine) as http:
        thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.025})
        thread.start()
        try:
            yield http.url
        finally:
            http.shutdown()
            thread.join()


def status(url):
    with urlopen(url + "status", timeout=5) as response:
        return json.load(response)


def wait(url):
    until = time.monotonic() + 20
    while time.monotonic() < until:
        current = status(url)
        if not current["building"]:
            return current
        time.sleep(0.05)
    raise TimeoutError(current)


def post(url, **headers):
    origin = "http://" + urlsplit(url).netloc
    request = Request(url + "update", headers={"Origin": origin, **headers}, method="POST")
    try:
        with urlopen(request, timeout=5) as response:
            return response.status
    except HTTPError as exc:
        exc.close()
        raise


class LocalPreviewTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="server test ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.out = self.root / "preview"
        self.slides = self.root / "slides.md"
        self.script = self.root / "script.md"
        self.script.write_text("## @a\nHello.\n## @b\nTODO: finish\n")
        self.slides.write_text("# A\n![figure](figure.svg)\n---\n# B\n")
        (self.root / "figure.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.calls = []

    def engine(self, voices, device, speed):
        def say(voice, text):
            self.calls.append((voice, speed, text))
            if text == "Bad.":
                raise ValueError("cannot synthesize this")
            return bytes(48000)

        return say

    @unittest.skipUnless(shutil.which("marp"), "needs Marp")
    def test_update_keeps_one_wav_for_unchanged_audio(self):
        with running(self.root, self.engine) as url:
            self.assertFalse(wait(url)["error"])
            post(url)
            self.assertFalse(wait(url)["error"])
            self.assertEqual(len({file.stat().st_ino for file in self.out.rglob("*.wav")}), 1)

    def test_command_in_path_offers_local_preview_without_output_flag(self):
        command = self.root / "preview"
        command.symlink_to(SPEECH / "preview")
        self.assertTrue(os.access(command, os.X_OK), "installable preview command missing")
        result = subprocess.run(
            [command, "--help"],
            check=False,
            capture_output=True,
            text=True,
            cwd=self.root,
            env=dict(os.environ, UV_OFFLINE="1"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--no-open", result.stdout)
        self.assertIn("--port", result.stdout)
        self.assertNotIn("--output", result.stdout)

    def test_wrong_deck_and_existing_user_files_are_left_alone(self):
        self.slides.unlink()
        with self.assertRaisesRegex(ValueError, "slides.md"), running(self.root, self.engine):
            pass
        self.assertFalse(self.out.exists())
        self.slides.write_text("# A")
        self.out.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError), running(self.root, self.engine):
            pass
        self.out.unlink()
        self.out.mkdir()
        notes = self.out / "notes.md"
        notes.write_text("personal")
        with self.assertRaises(ValueError), running(self.root, self.engine):
            pass
        self.assertEqual(list(self.out.iterdir()), [notes])
        self.assertEqual(notes.read_text(), "personal")

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_never_hides_or_updates_tracked_material(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.out.mkdir()
        (self.out / ".gitignore").write_text("*\n")
        subprocess.run(["git", "add", "-f", "preview/.gitignore"], cwd=self.root, check=True)
        with self.assertRaisesRegex(ValueError, "tracked"), running(self.root, self.engine):
            pass

    @unittest.skipUnless(shutil.which("marp") and shutil.which("git"), "needs Marp and git")
    def test_private_output_watcher_reuse_and_recovery(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)

        def visible():
            return subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=all"], cwd=self.root
            )

        def bundle():
            return [(self.out / f).read_bytes() for f in preview.FILES]

        original = visible()
        with (
            tempfile.TemporaryDirectory() as cache,
            running(self.root, self.engine, "--cache-dir", cache) as url,
        ):
            state = wait(url)
            self.assertFalse(state["error"], state)
            self.assertFalse(state["dirty"])
            self.assertEqual(visible(), original)
            with (
                self.assertRaisesRegex(ValueError, "already running"),
                running(self.root, self.engine),
            ):
                pass
            self.assertEqual((self.out / ".gitignore").read_text(), "*\n")
            self.assertEqual(self.out.stat().st_mode & 0o077, 0)
            self.assertEqual(self.calls, [("am_michael", 1.0, "Hello.")])
            saved = bundle()
            self.assertNotIn(b"Update preview", saved[2])
            self.assertIsNone(json.loads(saved[1])["audio"]["seconds"])
            (self.root / "figure.svg").write_text("<svg/>")
            self.assertTrue(status(url)["dirty"])
            self.assertEqual(post(url), 202)
            state = wait(url)
            self.assertFalse(state["dirty"], state)
            self.assertEqual(json.loads(bundle()[1])["cache"], {"hits": 1, "misses": 0})
            saved = bundle()
            self.script.write_text("## @a\nBad.")
            post(url)
            failed = wait(url)
            self.assertIn("cannot synthesize", failed["error"])
            self.assertEqual(failed["version"], state["version"])
            self.assertEqual(saved, bundle())
            self.script.write_text("## @a\nNew.")
            post(url)
            fresh = wait(url)
            self.assertGreater(fresh["version"], state["version"])
            self.assertFalse(fresh["error"])
            self.assertIn(b"New.", bundle()[2])
            self.assertEqual(visible(), original)
        self.assertEqual({f.name for f in self.out.iterdir()}, set(preview.FILES) | {".gitignore"})
        self.assertEqual(visible(), original)

    @unittest.skipUnless(shutil.which("marp"), "needs Marp")
    def test_preview_settings_and_dictionary_reloaded_after_saves(self):
        self.out.mkdir(mode=0o700)
        (self.out / ".gitignore").write_text("*\n")
        cfg = self.out / "settings.toml"
        cfg.write_text(
            '[preview]\ntitle="Talk"\nlegacy_cues=true\npartial=false\n'
            '[speech]\nspeed=1.2\npronunciation="say.toml"\n[timing]\nbudget_seconds=10\n'
        )
        dictionary = self.out / "say.toml"
        dictionary.write_text('[replacements]\nV1="V one"')
        self.script.write_text("## @a..b\nV1 (advance) (pause 2s)")
        with running(self.root, self.engine) as url:
            state = wait(url)
            self.assertFalse(state["error"], state)
            self.assertEqual(self.calls, [("am_michael", 1.2, "V one")])
            report = json.loads((self.out / "timeline.json").read_text())
            self.assertEqual(
                (report["title"], report["audio"]["seconds"], report["budget_seconds"]),
                ("Talk", 3, 10),
            )
            dictionary.write_text('[replacements]\nV1="Vee one"')
            self.assertTrue(status(url)["dirty"])
            post(url)
            self.assertFalse(wait(url)["dirty"])
            self.assertEqual(self.calls[-1], ("am_michael", 1.2, "Vee one"))
            cfg.write_text(cfg.read_text().replace('pronunciation="say.toml"', ""))
            post(url)
            self.assertFalse(wait(url)["dirty"], "no pending change when removing a dictionary")
            cfg.write_text("[bad")
            self.assertTrue(status(url)["dirty"])
            post(url)
            self.assertTrue(wait(url)["error"])
        with running(self.root, self.engine) as url:
            self.assertTrue(wait(url)["error"])
            with urlopen(url) as response:
                report = json.loads(
                    response.read().partition(b'id="report">')[2].partition(b"</script>")[0]
                )
                self.assertEqual(report["passages"][0]["events"][0]["expanded"], "V1")
                self.assertEqual(report, json.loads((self.out / "timeline.json").read_text()))
            cfg.write_text("[preview]\nlegacy_cues=true")
            post(url)
            self.assertFalse(wait(url)["error"])
            (self.root / ".marprc.yml").write_text("allowLocalFiles: true")
            self.assertTrue(status(url)["dirty"])

    @unittest.skipUnless(shutil.which("marp"), "needs Marp")
    def test_edits_during_a_build_are_pending_and_duplicate_requests_do_not_stack(self):
        started, release = threading.Event(), threading.Event()

        def block(*args):
            def say(*args):
                started.set()
                if not release.wait(10):
                    raise TimeoutError()
                return bytes(48000)

            return say

        with running(self.root, block) as url:
            try:
                self.assertTrue(started.wait(10))
                self.assertTrue(status(url)["building"])
                with self.assertRaises(HTTPError) as conflict:
                    post(url)
                self.assertEqual(conflict.exception.code, 409)
                self.script.write_text("## @a\nNew edit.")
            finally:
                release.set()
            self.assertTrue(wait(url)["dirty"])
            self.assertFalse((self.out / "index.html").exists(), "published a stale build")
            post(url)
            self.assertFalse(wait(url)["dirty"])
            self.assertIn("New edit.", (self.out / "index.html").read_text())

    @unittest.skipUnless(shutil.which("marp"), "needs Marp")
    def test_slide_page_resolves_assets_without_a_srcdoc_base(self):
        with running(self.root, self.engine) as url:
            self.assertFalse(wait(url)["error"])

            def frame_url():
                with urlopen(url) as reply:
                    self.assertEqual(reply.headers["X-Frame-Options"], "DENY")
                    page = reply.read()
                deck = json.loads(page.partition(b'id="deck">')[2].partition(b"</script>")[0])
                self.assertIs(type(deck), dict, "HTTP slides need their own URL for Gecko")
                return urljoin(url, deck["src"])

            slide = frame_url()
            self.assertEqual(urljoin(slide, "figure.svg"), url + "media/figure.svg")
            with urlopen(slide) as reply:
                self.assertEqual(reply.headers.get_content_type(), "text/html")
                self.assertEqual(reply.headers["X-Frame-Options"], "SAMEORIGIN")
                policy = reply.headers["Content-Security-Policy"]
                for rule in (
                    "sandbox allow-same-origin",
                    "default-src 'none'",
                    "base-uri 'none'",
                    "frame-ancestors 'self'",
                    "img-src 'self' data:",
                    "media-src 'self' data:",
                ):
                    self.assertIn(rule, policy)
                self.assertNotIn("allow-scripts", policy)
                markup = reply.read()
                self.assertTrue(b"data-marpit-svg" in markup)
                self.assertFalse(b"<base " in markup or b"<script" in markup)
            self.slides.write_text(self.slides.read_text().replace("# B", "# B\nRevised figure"))
            post(url)
            self.assertFalse(wait(url)["error"])
            updated = frame_url()
            self.assertNotEqual(slide, updated)
            with urlopen(slide) as previous, urlopen(updated) as current:
                self.assertEqual(previous.read(), markup)
                self.assertTrue(b"Revised figure" in current.read())
            with self.assertRaises(HTTPError) as missing:
                urlopen(url + "media/other.html")
            missing.exception.close()
            self.assertEqual(missing.exception.code, 404)

    @unittest.skipUnless(shutil.which("marp"), "needs Marp")
    def test_only_session_player_and_referenced_assets_are_public(self):
        (self.root / "unrelated.svg").write_text("<svg/>")
        with running(self.root, self.engine) as url:
            self.assertFalse(wait(url)["error"])
            base = urlsplit(url)
            self.assertEqual(base.hostname, "127.0.0.1")
            with urlopen(url + "media/figure.svg") as r:
                self.assertEqual(r.read(), (self.root / "figure.svg").read_bytes())
            for path in (
                "script.md",
                "media/script.md",
                "media/unrelated.svg",
                "media/../figure.svg",
                "update",
                "preview/.gitignore",
                "../status",
            ):
                with self.subTest(path=path), self.assertRaises(HTTPError) as missing:
                    urlopen(url + path)
                missing.exception.close()
            for headers in ({"Host": "another.local"}, {"Origin": "https://elsewhere.invalid"}):
                with self.assertRaises(HTTPError) as refused:
                    post(url, **headers)
                self.assertEqual(refused.exception.code, 403)
            for request in (
                Request(url + "update", method="POST"),
                "http://" + base.netloc + "/status",
            ):
                with self.assertRaises(HTTPError) as blocked:
                    urlopen(request)
                blocked.exception.close()
