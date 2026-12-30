# /// script
# requires-python = ">=3.11"
# ///
"""Media visible to the local preview and requests made by a seeking browser."""

import socket
import sys
import tempfile
import unittest
from http.client import HTTPResponse
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "speech"))
from preview_media import media_files, send_file


class MediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "deck"
        self.root.mkdir()

    def test_collects_decoded_paths_including_missing_media_and_local_font_link(self):
        (self.root / "themes/fonts").mkdir(parents=True)
        (self.root / "fonts").symlink_to("themes/fonts")
        markup = """
        <style>
          @font-face { src: url(./fonts/Face.woff2) }
          section { background-image: url( "pic (1).png" ) }
        </style>
        <svg data-marpit-svg="">
          <image xlink:href="chart.svg#anchor"/><use href="symbols.svg#dot"/>
          <foreignObject><section>
            <figure style="background-image:url(&quot;bg.webp&quot;);"></figure>
            <img src="./assets/A%20%23B.JPG?v=3#part">
            <video poster="frame.jpg" src="movie.mp4#t=2">
              <source src="alternate.webm">
            </video>
            <audio src="a%2520b.mp3"></audio>
          </section></foreignObject>
        </svg>
        """
        names = [
            "fonts/Face.woff2",
            "pic (1).png",
            "chart.svg",
            "symbols.svg",
            "bg.webp",
            "assets/A #B.JPG",
            "frame.jpg",
            "movie.mp4",
            "alternate.webm",
            "a%20b.mp3",
        ]
        self.assertEqual(media_files(markup, self.root), {s: self.root / s for s in names})

    def test_ignores_notes_scripts_links_css_comments_and_unreferenced_images(self):
        (self.root / "unused.png").touch()
        markup = """
        <script src="script.png">const img = '<img src="fake.png">'</script>
        <!-- <img src="comment.png"> -->
        <style>/* url(comment.png) */ p::before { content: 'url(label.png)' }</style>
        <a href="link.png">url(text.png)</a>
        <div class="bespoke-marp-note"><img src="notes.png"></div>
        <img src="slide.png">
        """
        self.assertEqual(media_files(markup, self.root), {"slide.png": self.root / "slide.png"})

    def test_excludes_remote_unsafe_and_nonmedia_files_even_through_symlinks(self):
        (self.root / "outside").symlink_to(self.root.parent)
        (self.root / "loop.png").symlink_to("loop.png")
        (self.root / "notes.png").symlink_to("script.md")
        sources = [
            "../private.png",
            "%2e%2e/private.png",
            "/etc/private.png",
            "file:///tmp/media.png",
            "//host/image.png",
            "https://host/asset.webp",
            "data:image/png;base64,...",
            "script.md",
            "notes.png",
            "tool.js",
            "index.html",
            "outside/secret.mp4",
            "loop.png",
            "%00.png",
            "//[malformed/image.png",
        ]
        markup = "".join(f'<img src="{src}">' for src in sources)
        self.assertEqual(media_files(markup, self.root), {})

    def request(self, path, *, method="GET", byte_range=None, disconnect=False):
        root = self.root

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                send_file(self, path, root)

            do_HEAD = do_GET

            def log_message(self, *args):
                pass

        line = f"Range: {byte_range}\r\n" if byte_range else ""
        client, server = socket.socketpair()
        with client, server:
            client.settimeout(2)
            server.settimeout(2)
            client.sendall(f"{method} / HTTP/1.0\r\n{line}\r\n".encode())
            if disconnect:
                client.close()
                Handler(server, ("127.0.0.1", 1234), None)
                return
            Handler(server, ("127.0.0.1", 1234), None)
            server.close()
            with HTTPResponse(client) as response:
                response.begin()
                return response.status, response.headers, response.fp.read()

    def test_serves_wav_and_svg_with_mime_and_cache_policy_and_head_without_body(self):
        for name, mime in [("narration.wav", "audio/wav"), ("figure.svg", "image/svg+xml")]:
            path = self.root / name
            path.write_bytes(b"sample")
            for method in ("GET", "HEAD"):
                status, headers, body = self.request(path, method=method)
                self.assertEqual(status, 200)
                self.assertEqual(headers["Content-Type"], mime)
                self.assertEqual(headers["Content-Length"], "6")
                self.assertEqual(headers["Accept-Ranges"], "bytes")
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(body, b"sample" if method == "GET" else b"")

    def test_rechecks_missing_or_replaced_paths_at_request_time(self):
        path = media_files('<img src="image.png">', self.root)["image.png"]
        self.assertEqual(self.request(path)[0], 404)
        for target in [self.root.parent / "private.png", self.root / "script.md"]:
            target.write_text("private")
            path.symlink_to(target)
            status, _, body = self.request(path)
            self.assertEqual(status, 404)
            self.assertNotIn(b"private", body)
            path.unlink()

    def test_movie_range_is_clamped_and_supports_suffixes_and_open_ends(self):
        path = self.root / "movie.mp4"
        path.write_bytes(b"0123456789")
        for value, expected, part in [
            ("2-5", b"2345", "2-5"),
            ("7-", b"789", "7-9"),
            ("-3", b"789", "7-9"),
            ("9-99", b"9", "9-9"),
            ("-99", b"0123456789", "0-9"),
        ]:
            status, headers, body = self.request(path, byte_range="bytes=" + value)
            self.assertEqual(status, 206)
            self.assertEqual(headers["Content-Type"], "video/mp4")
            self.assertEqual(headers["Content-Range"], f"bytes {part}/10")
            self.assertEqual(headers["Content-Length"], str(len(expected)))
            self.assertEqual(body, expected)

    def test_invalid_or_unsatisfiable_range_returns_length_and_no_body(self):
        path = self.root / "file.webm"
        path.write_bytes(b"abc")
        for value in ["3-", "-0", "2-1", "x-y", "-", "1-2,0-0"]:
            status, headers, body = self.request(path, byte_range="bytes=" + value)
            self.assertEqual(status, 416)
            self.assertEqual(headers["Content-Range"], "bytes */3")
            self.assertEqual(headers["Content-Length"], "0")
            self.assertEqual(body, b"")

    def test_disconnected_client_during_playback_does_not_raise(self):
        path = self.root / "movie.mp4"
        path.write_bytes(b"clip")
        self.request(path, disconnect=True)
