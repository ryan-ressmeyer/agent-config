# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.50,<2"]
# ///
"""Opt-in Marp/Chromium exercise of the server with deterministic 1 s clips."""

import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

from check_player import SCRIPT, write_deck
from playwright.sync_api import sync_playwright
from test_server import running, status


def exercise(root, page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on(
        "request",
        lambda req: (
            errors.append(req.url)
            if req.url.startswith("http") and not req.url.startswith("http://127.0.0.1:")
            else None
        ),
    )
    page.set_default_timeout(12000)
    _, script = write_deck(root)
    figure = root / "figure.svg"
    calls = []

    def engine(*args):
        def speak(voice, text):
            calls.append(text)
            if text == "Invalid.":
                raise ValueError("Check pronunciation.")
            return bytes(48000)

        return speak

    def ready(version):
        page.wait_for_function(
            """v=>document.querySelector('#live')?.dataset.version===String(v)
           && document.querySelector('audio')?.readyState>=1
           && document.querySelector('iframe')?.contentDocument?.querySelector('.bespoke-marp-active')
           && document.querySelector('#live-status')?.textContent==='Up to date'""",
            arg=version,
        )

    def seek(seconds):
        page.locator("audio").evaluate("(a,t)=>a.currentTime=t", seconds)
        page.wait_for_function("!document.querySelector('audio').seeking")

    def position():
        return page.locator("audio").evaluate("a=>a.currentTime")

    with running(root, engine) as url:
        page.goto(url)
        assert page.get_by_role("button", name="Update preview").count() == 1, (
            "no browser update control"
        )
        ready(1)
        auto = page.get_by_label("Auto-update")
        assert not auto.is_checked()
        assert page.evaluate("""() => {
            const doc = document.querySelector("iframe").contentDocument;
            return doc.styleSheets[0].cssRules[0].style.getPropertyPriority("overflow")==="important" &&
              doc.defaultView.getComputedStyle(doc.body).overflow === "hidden" &&
              [...doc.querySelectorAll("svg[data-marpit-svg]")].filter(s=>s.getBoundingClientRect().width).length===1;
        }"""), "player frame must show only the active slide without scrolling"
        assert not errors, errors
        frame = page.frame_locator("iframe")
        assert frame.locator("img[alt=fig]").evaluate("i=>i.naturalWidth") == 50
        seek(8.25)
        page.wait_for_function("""() => {
          const v = document.querySelector('iframe').contentDocument.querySelector('video');
          return !v.seeking && v.paused && Math.abs(v.currentTime - 1.25) < .07;
        }""")
        seek(1.4)
        page.wait_for_function("""() => document.querySelector('iframe').contentDocument.getAnimations()
            .some(a=>a.animationName==='marp-incoming-transition-focus' &&
                  Math.abs(a.currentTime-400)<2 && a.playState==='paused')""")
        seek(2.4)
        old = page.locator("audio").evaluate("a=>a.src")
        revised = SCRIPT.replace("Introduction.", "Opening. @(pause 2s)")
        calls.clear()
        script.write_text(revised)
        page.get_by_text("Changes detected", exact=True).wait_for()
        assert calls == []
        page.get_by_role("button", name="Update preview").click()
        ready(2)
        assert calls == ["Opening."], calls
        assert abs(position() - 4.4) < 0.03, position()
        assert page.locator("audio").evaluate("a=>a.paused")
        page.reload()
        ready(2)
        assert abs(position() - 4.4) < 0.03
        with urlopen(Request(old, headers={"Range": "bytes=20-25"})) as prior:
            assert prior.status == 206 and len(prior.read()) == 6
        auto.check()
        calls.clear()
        figure.write_text(figure.read_text().replace("50", "76"))
        ready(3)
        assert frame.locator("img[alt=fig]").evaluate("i=>i.naturalWidth") == 76
        assert calls == []
        assert auto.is_checked()
        script.write_text(revised.replace("Opening.", "Invalid."))
        page.get_by_text("Check pronunciation.", exact=False).wait_for()
        assert status(url)["version"] == 3
        seek(0.1)
        page.locator("audio").evaluate("a=>a.play()")
        script.write_text(revised.replace("2s", "3s"))
        page.get_by_text("Pause to switch", exact=False).wait_for()
        assert page.locator("audio").evaluate("a=>!a.paused")
        page.locator("audio").evaluate("a=>a.pause()")
        ready(4)
        assert calls == ["Invalid."], calls
        assert auto.is_checked()
        assert not errors, errors
        page.goto((root / "preview" / "index.html").as_uri())
        page.wait_for_function("document.querySelector('audio').readyState>=1")
        assert not page.locator("#live").count()
        assert frame.locator("img[alt=fig]").evaluate("i=>i.naturalWidth") == 76
        assert not errors, errors
        print(
            "Browser OK. Manual and auto updates, cache reuse, failures, pause to switch, bookmarks, movie seeking, transitions and static fallback."
        )


if __name__ == "__main__":
    binary = (
        os.environ.get("CHROME_PATH") or shutil.which("brave-browser") or shutil.which("chromium")
    )
    with TemporaryDirectory(prefix="server check ") as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=binary)
        try:
            exercise(Path(tmp), browser.new_page(reduced_motion="no-preference"))
        finally:
            browser.close()
