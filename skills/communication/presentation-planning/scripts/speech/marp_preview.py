# /// script
# requires-python = ">=3.11"
# ///
"""Render a fresh, script-free Marp view for the private narration player."""

import base64
import contextlib
import html
import io
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

from compile import main as compile_deck
from parser import parse_slides


class RenderedSlides(HTMLParser):
    """Check the actual renderer output before binding any cues by slide position."""

    def __init__(self, markup):
        super().__init__()
        self.slides = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == "svg" and "data-marpit-svg" in props:
            self.slides.append({"fragments": 0, "media": [], "viewbox": props.get("viewbox")})
        if not self.slides:
            return
        if "data-marpit-fragment" in props:
            self.slides[-1]["fragments"] += 1
        if tag in ("img", "video", "source") and props.get("src"):
            self.slides[-1]["media"].append(props["src"])


def check_visuals(data, ids, rendered, root):
    if len(ids) != len(rendered):
        raise ValueError(
            f"Marp produced {len(rendered)} rendered slides for {len(ids)} IDs. Check slide separators."
        )
    by_id = dict(zip(ids, rendered))
    issues = data["playback_issues"]
    for row in data["passages"]:
        for sid in row["slide_ids"]:
            slide = by_id[sid]
            for source in slide["media"]:
                url = urlsplit(source)
                if url.scheme == "data":
                    continue
                if url.netloc or url.scheme not in ("", "file"):
                    issues.append(f"@{sid}: remote media blocked in local preview")
                elif not (root / unquote(url.path)).is_file():
                    issues.append(f"@{sid}: missing media {source}")
            if row["gaps"]:
                continue
            reveals = sum(
                e.get("action") == "fragment" and e["slide_id"] == sid for e in row["events"]
            )
            extra = slide["fragments"] - reveals
            if extra and f"@{sid}: {extra} uncued fragment(s)" not in issues:
                issues.append(
                    f"@{sid}: Marp rendered {slide['fragments']} reveals for {reveals} cues"
                )
    data["visual"] = {"slide_ids": ids, "view_box": rendered[0]["viewbox"]}


def local_fonts(markup, root, marp, warnings):
    """Use local Inter and the Marp installation's KaTeX fonts even on file://."""
    katex = Path(marp).resolve().parent / "node_modules/katex/dist/fonts"
    missing = set()

    def replace_font(match):
        name = match[1]
        if name.startswith("KaTeX_"):
            path = katex / name
        else:
            path = root / "fonts" / name
            if not path.is_file():
                path = root / "themes/fonts" / name
        if not path.is_file():
            missing.add("KaTeX" if name.startswith("KaTeX_") else "Inter")
            return match[0]
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"url('data:font/woff2;base64,{encoded}')"

    # Keep the local WOFF2 source only. Chromium probes Marp's remote fallback
    # URLs even when the first source is already available.
    markup = re.sub(
        r""",\s*url\(['"]https://cdn\.jsdelivr\.net/npm/katex@[\d.]+/dist/fonts/"""
        r"""KaTeX_[\w-]+\.(?:woff|ttf)['"]\)\s*format\([^)]+\)""",
        "",
        markup,
    )
    markup = re.sub(
        r"""url\(['"]?(?:https://cdn\.jsdelivr\.net/npm/katex@[\d.]+/dist/|\./)?fonts/"""
        r"""(KaTeX_[\w-]+\.woff2|InterVariable(?:-Italic)?\.woff2)['"]?\)""",
        replace_font,
        markup,
    )
    for name in sorted(missing):
        warnings.append(f"Local {name} fonts unavailable. Check font and equation layout.")
    return markup


def render(args, data):
    marp = shutil.which("marp")
    if not marp:
        raise ValueError("--marp requires a local Marp CLI (marp on PATH)")
    root = args.slides.resolve().parent
    ids = [slide.id for slide in parse_slides(args.slides.read_text())[0].slides]
    with TemporaryDirectory() as tmp:
        md, page = Path(tmp) / "deck.md", Path(tmp) / "deck.html"
        options = [
            "--slides",
            str(args.slides),
            "--script",
            str(args.script or root / "script.md"),
            "-o",
            str(md),
        ]
        if args.mixed_notes:
            options.append("--mixed-notes")
        # Timing already reports routing issues. Suppress duplicate compiler chatter.
        with contextlib.redirect_stderr(io.StringIO()):
            compile_deck(options)
        try:
            # Only Bespoke emits Marp's transition attributes and built-in keyframes.
            result = subprocess.run(
                [
                    marp,
                    "--no-stdin",
                    "--html",
                    "--template",
                    "bespoke",
                    "--no-bespoke.osc",
                    "--no-bespoke.progress",
                    str(md),
                    "-o",
                    str(page),
                ],
                cwd=root,
                check=False,
                text=True,
                capture_output=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Marp render timed out") from exc
        if result.returncode or not page.is_file():
            raise ValueError(f"Marp render failed: {result.stderr.strip()}")
        markup = page.read_text()

    markup = re.sub(r"<script\b[^>]*>.*?</script\s*>", "", markup, flags=re.IGNORECASE | re.DOTALL)
    # Keep the wrapper that scopes Marp's theme CSS, dropping the presenter notes after it.
    markup = re.sub(
        r'(</svg>\s*</div>)\s*<div class="bespoke-marp-note".*</body>',
        r"\1</body>",
        markup,
        flags=re.DOTALL,
    )
    check_visuals(data, ids, RenderedSlides(markup).slides, root)
    markup = local_fonts(markup, root, marp, data["warnings"])
    # Also sandbox the frame without allow-scripts. Keep paths relative to the source
    # deck so a figure-only edit is visible without copying the media or publishing it.
    head = f"""{media_policy(root)}
    <style>
    html,body,body>div {{overflow:hidden!important;margin:0;height:100%}}
    svg[data-marpit-svg] {{display:none!important}}
    svg[data-marpit-svg].bespoke-marp-active {{display:block!important;height:100%;width:100%}}
    [data-bespoke-marp-fragment="inactive"] {{visibility:hidden!important}}
    </style>"""
    return markup.replace("<head>", "<head>" + head, 1)


def media_policy(root):
    """Standalone HTML reads local files. The server supplies its own policy header."""
    base = root.as_uri() + "/"
    return f"""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file: data:; media-src file: data:; font-src data: file:; style-src 'unsafe-inline' file:; base-uri file:">
    <base href="{html.escape(base)}">"""
