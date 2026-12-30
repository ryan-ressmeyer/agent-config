# /// script
# requires-python = ">=3.11"
# ///
"""Collect local media references from Marp and stream selected files to a browser."""

import os
import re
import stat
from contextlib import suppress
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, urlsplit

MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".bmp": "image/bmp",
    ".apng": "image/apng",
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".ogv": "video/ogg",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
}

# Skip comments and quoted strings before looking for the next CSS url().
CSS_URLS = re.compile(
    r"""/\*.*?\*/|"[^"]*"|'[^']*'|\burl\(\s*("[^"]*"|'[^']*'|[^'")\s]+)\s*\)""",
    re.IGNORECASE | re.DOTALL,
)


class _References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()
        self.style = False
        self.note_depth = 0

    def css(self, text):
        for match in CSS_URLS.finditer(text):
            if match[1]:
                self.urls.add(match[1].strip("'\""))

    def handle_data(self, data):
        if self.style:
            self.css(data)

    def handle_endtag(self, tag):
        if tag == "style":
            self.style = False
        if tag == "div" and self.note_depth:
            self.note_depth -= 1

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == "div" and (
            self.note_depth or "bespoke-marp-note" in (props.get("class") or "").split()
        ):
            self.note_depth += 1
        if self.note_depth or tag == "script":
            return
        self.style = tag == "style"
        if props.get("style"):
            self.css(props["style"])
        if tag in ("img", "video", "audio", "source"):
            self.urls.add(props.get("src"))
        if tag == "video":
            self.urls.add(props.get("poster"))
        if tag in ("image", "use"):
            self.urls.add(props.get("href") or props.get("xlink:href"))


def _target(path, root):
    target = path.resolve()
    mime = MEDIA.get(path.suffix.lower())
    if not mime or mime != MEDIA.get(target.suffix.lower()) or not target.is_relative_to(root):
        raise ValueError("not local media")
    return target


def media_files(markup: str, root: Path) -> dict[str, Path]:
    """Keep lexical names so missing and replaced files can trigger a refresh."""
    parser = _References()
    parser.feed(markup)
    parser.close()
    files = {}
    for source in filter(None, parser.urls):
        try:
            url = urlsplit(source.strip())
            if url.scheme or url.netloc:
                continue
            name = Path(unquote(url.path, errors="strict"))
            if name.is_absolute() or ".." in name.parts or "\\" in str(name):
                continue
            path = root / name
            _target(path, root)
            files[name.as_posix()] = path
        except (OSError, RuntimeError, ValueError):
            continue
    return files


def _open_media(path, root):
    # Follow safe, local aliases (e.g. fonts -> themes/fonts) once. Walk that
    # resolved path without following any symlink swapped in during the request.
    relative = _target(path, root).relative_to(root)
    flags = os.O_RDONLY | os.O_NOFOLLOW
    parent = os.open(root, flags | os.O_DIRECTORY)
    try:
        for part in relative.parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(relative.name, flags | os.O_NONBLOCK, dir_fd=parent)
    finally:
        os.close(parent)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError("not a regular file")
    return os.fdopen(fd, "rb")


def _byte_range(value, size):
    """Convert a single browser range to a half-open interval."""
    match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", value.strip(), re.IGNORECASE)
    if not match:
        raise ValueError("expected a single byte range")
    first, last = match.groups()
    if first:
        start = int(first)
        stop = min(size, int(last) + 1) if last else size
    else:
        start, stop = max(0, size - int(last)), size
    if start >= stop:
        raise ValueError("unsatisfiable byte range")
    return start, stop


def _empty(handler, code, content_range=None):
    handler.send_response(code)
    if content_range:
        handler.send_header("Content-Range", content_range)
    handler.send_header("Content-Length", "0")
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()


def send_file(handler: BaseHTTPRequestHandler, path: Path, root: Path) -> None:
    """Serve a caller-selected media file or narration WAV under its resolved root."""
    with suppress(ConnectionError, TimeoutError):
        try:
            stream = _open_media(path, root)
        except (OSError, RuntimeError, ValueError):
            return _empty(handler, 404)
        with stream:
            size = os.fstat(stream.fileno()).st_size
            start, stop = 0, size
            value = handler.headers.get("Range") if handler.command == "GET" else None
            if value is not None:
                try:
                    start, stop = _byte_range(value, size)
                except ValueError:
                    return _empty(handler, 416, f"bytes */{size}")
                stream.seek(start)
                handler.send_response(206)
                handler.send_header("Content-Range", f"bytes {start}-{stop - 1}/{size}")
            else:
                handler.send_response(200)
            remaining = stop - start
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Accept-Ranges", "bytes")
            handler.send_header("Content-Length", str(remaining))
            handler.send_header("Content-Type", MEDIA[path.suffix.lower()])
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("Content-Security-Policy", "sandbox; script-src 'none'")
            handler.end_headers()
            if handler.command != "HEAD":
                while chunk := stream.read(min(128 * 1024, remaining)):
                    handler.wfile.write(chunk)
                    remaining -= len(chunk)
