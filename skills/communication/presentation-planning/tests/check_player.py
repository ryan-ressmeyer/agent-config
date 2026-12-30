# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.50,<2"]
# ///
"""Opt-in local Marp/Chromium test with synthetic PCM, a tiny movie and no model."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "speech"))
import preview

SLIDES = """---
marp: true
math: katex
style: |
  .detail { view-transition-name: detail; height: 35px; background: red; }
  @keyframes marp-incoming-transition-focus {
    from, 60% { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes marp-incoming-transition-backward-focus {
    from { opacity: 0; }
    10%, to { opacity: 1; }
  }
---

# Before

<!-- _transition: focus 900ms -->

<div class="detail" style="width: 400px"></div>

$y=x^2$

---

# Demo

<!-- _transition: fade 400ms -->

<div class="detail" style="width: 200px; margin-left: 500px"></div>

* First reveal
* Second reveal

---

# Movie

<video data-play-then-advance muted loop src="movie.mp4"></video>
<script>parent.unwanted = true</script>

---

# After

![fig](figure.svg)

---

# Draft

---

# Uncued

<video data-play-then-advance muted src="movie.mp4"></video>
"""
SCRIPT = """## @before
Introduction.
## @demo..movie
Listen (carefully). @(->) One. @(->) Two. @(->) Now. @(play) @(pause 4s)
## @after
Conclusion.
## @draft
TODO: add a conclusion
## @uncued
No trigger.
"""


def write_deck(root):
    slides = root / "slides.md"
    script = root / "script.md"
    slides.write_text(SLIDES)
    script.write_text(SCRIPT)
    (root / "figure.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="50" height="20"></svg>'
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=s=80x60:d=2:r=25",
            "-c:v",
            "libx264",
            str(root / "movie.mp4"),
        ],
        check=True,
    )
    return slides, script


def exercise(root, page):
    slides, script = write_deck(root)
    out = root / "private"
    target = out / "index.html"

    def render(*options, marp=True):
        def engine(*args):
            return lambda voice, text: bytes(48000)

        with contextlib.redirect_stdout(io.StringIO()) as output:
            preview.main(
                [
                    "--slides",
                    str(slides),
                    "--cache-dir",
                    str(root / "cache"),
                    "--output",
                    str(out),
                    "--json",
                    *(["--marp"] if marp else []),
                    "--partial",
                    *options,
                ],
                engine_factory=engine,
            )
        return json.loads(output.getvalue())

    def ready():
        page.wait_for_function("""() => document.querySelector('audio').readyState >= 1 &&
           document.querySelector('iframe').contentDocument?.querySelector('.bespoke-marp-active')""")

    def seek(t):
        page.evaluate("t => document.querySelector('audio').currentTime = t", t)
        page.wait_for_function("!document.querySelector('audio').seeking")

    def at(slide, count=0):
        page.wait_for_function(
            """([slide,count]) => {
          const doc = document.querySelector('iframe').contentDocument;
          const active = doc.querySelector('.bespoke-marp-active');
          return active?.querySelector('section')?.id === String(slide) &&
            [...doc.querySelectorAll('svg[data-marpit-svg]')].filter(s => s.getBoundingClientRect().width).length === 1 &&
            [...active.querySelectorAll('[data-marpit-fragment]')].filter(f =>
              doc.defaultView.getComputedStyle(f).visibility === 'visible').length === count;
        }""",
            arg=[slide, count],
        )

    def transition_at(ms):
        # A slide swap or a generic fade cannot satisfy the shared-element motion.
        page.wait_for_function(
            """ms => {
              const doc = document.querySelector("iframe").contentDocument;
              const animations = doc.getAnimations();
              const fade = animations.find(a => a.animationName === "marp-incoming-transition-focus");
              const move = animations.find(a => a.effect.pseudoElement === "::view-transition-group(detail)");
              return [fade, move].every(a => a && a.effect.getTiming().duration === 900 &&
                Math.abs(a.currentTime - ms) < 2 && a.playState === "paused");
            }""",
            arg=ms,
            timeout=2500,
        )
        return page.evaluate("""() => {
          const doc = document.querySelector("iframe").contentDocument;
          const css = part => doc.defaultView.getComputedStyle(doc.documentElement, part);
          return [parseFloat(css("::view-transition-group(detail)").width),
                  Number(css("::view-transition-new(root)").opacity)];
        }""")

    def no_transition():
        page.wait_for_function("""() => !document.querySelector('iframe').contentDocument
           .getAnimations().some(a=>a.effect.pseudoElement?.startsWith('::view-transition'))""")

    def position():
        return page.locator("audio").evaluate("a => a.currentTime")

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    page.set_default_timeout(6500)
    data = render()
    assert data["audio"]["seconds"] is None
    assert data["visual"]["slide_ids"] == ["before", "demo", "movie", "after", "draft", "uncued"]
    assert {f.name for f in out.iterdir()} == set(preview.FILES)
    page.goto(target.as_uri())
    ready()
    at(1)
    assert not page.evaluate("window.unwanted")
    assert not errors, errors[:2]
    assert "@uncued: missing @(play)" in page.locator("#issues").text_content()
    page.locator("#filter").fill("@movie")
    assert page.locator("#passages button:visible").count() == 1
    page.locator("#filter").clear()
    page.locator("#issues summary").click()
    page.locator("#issues button").click()
    at(6)
    assert not page.locator("#issues").evaluate("node => node.open")
    page.locator("#passages button").first.click()
    at(1)
    page.locator("#next").click()
    at(2)
    seek(1.25)
    early_width, opacity = transition_at(250)
    assert opacity == 0
    seek(1.72)
    late_width, opacity = transition_at(720)
    assert late_width < early_width and abs(opacity - 0.5) < 0.02, (
        late_width,
        early_width,
        opacity,
    )
    seek(2.4)
    at(2, 1)
    no_transition()
    # Scrub back from the *same* slide into the motion and reload halfway.
    seek(1.25)
    assert transition_at(250) == [early_width, 0]
    page.reload()
    ready()
    assert transition_at(250) == [early_width, 0]
    seek(0.85)
    at(1)
    no_transition()
    page.locator("audio").evaluate("a=>{a.playbackRate=1.5;return a.play()}")
    page.wait_for_function("document.querySelector('audio').currentTime > 1.32")
    paused = page.locator("audio").evaluate("a=>{a.pause();return a.currentTime;}")
    transition_at((paused - 1) * 1000)
    page.wait_for_timeout(150)
    transition_at((paused - 1) * 1000)
    page.locator("audio").evaluate("a=>{a.playbackRate=1;return a.play()}")
    page.wait_for_function("document.querySelector('audio').currentTime > 2.1")
    page.locator("audio").evaluate("a=>a.pause()")
    no_transition()
    at(2, 1)
    seek(4.2)
    at(3)
    page.wait_for_function("""() => document.querySelector('iframe').contentDocument.getAnimations()
        .some(a=>a.animationName==='marp-incoming-transition-__builtin__fade' &&
            a.effect.getTiming().duration === 400 && Math.abs(a.currentTime-200) < 1)""")
    seek(1.95)
    at(2)
    page.locator("#previous").click()
    page.wait_for_function(
        """() => document.querySelector('iframe').contentDocument.getAnimations()
        .some(a=>a.animationName==='marp-incoming-transition-backward-focus' &&
            a.effect.getTiming().duration === 900 && a.playState==='running')""",
        timeout=1800,
    )
    no_transition()
    at(1)
    assert position() == 0
    seek(1.35)
    seek(4.5)
    at(3)
    no_transition()
    seek(3.5)
    at(2, 2)
    seek(2.5)
    at(2, 1)
    seek(4.5)
    at(3)
    frame = page.frame_locator("iframe")
    movie = frame.locator("section[id='3'] video")
    assert movie.evaluate("v => v.paused && v.currentTime === 0")
    seek(8.25)
    page.wait_for_function("""() => {
      const v = document.querySelector('iframe').contentDocument.querySelector('video');
      return !v.seeking && v.paused && Math.abs(v.currentTime - 1.25) < .07;
    }""")
    page.locator("audio").evaluate("a => a.play()")
    page.wait_for_function(
        "!document.querySelector('iframe').contentDocument.querySelector('video').paused"
    )
    page.locator("audio").evaluate("a => a.pause()")
    assert movie.evaluate("v => v.paused")
    page.locator("#next").click()
    at(4)
    assert frame.locator("img[alt=fig]").evaluate("i => i.naturalWidth === 50")
    page.locator("#passages button").nth(3).click()
    at(5)
    assert (
        "TODO" in page.locator("#transcript").inner_text()
        or "Skipped" in page.locator("#transcript").inner_text()
    )
    seek(10.5)
    at(6)
    assert page.get_by_text("@uncued: missing @(play)", exact=True).last.is_visible()
    assert frame.locator("section[id='6'] video").evaluate("v => v.paused && v.currentTime === 0")
    page.locator("#previous").click()
    at(4)
    page.locator("#replay").click()
    assert page.locator("audio").evaluate("a => !a.paused && a.currentTime < 9.9")
    page.locator("audio").evaluate("a => a.pause()")
    seek(9.4)
    at(4)
    # A denied native transition must not leave the previous screenshot in place.
    assert "transition unavailable" not in page.locator("#issues").text_content()
    page.evaluate("""() => {
        const doc = document.querySelector('iframe').contentDocument;
        window.savedTransition = doc.startViewTransition;
        doc.startViewTransition = () => { throw new Error("denied in this browser"); };
    }""")
    seek(1.21)
    at(2)
    no_transition()
    assert "@before: transition unavailable" in page.locator("#issues").text_content()
    seek(2.4)
    page.evaluate(
        "() => { document.querySelector('iframe').contentDocument.startViewTransition = window.savedTransition; }"
    )
    seek(1.25)
    transition_at(250)
    seek(9.4)
    at(4)
    script.write_text(SCRIPT.replace("4s", "5s"))
    slides.write_text(SLIDES.replace("![fig]", "Changed figure\n\n![fig]"))
    rebuilt = render("--cache-only")
    assert rebuilt["cache"]["misses"] == 0
    page.reload()
    ready()
    at(4)
    assert abs(position() - 10.4) < 0.02 and page.locator("audio").evaluate("a => a.paused")
    assert "Changed figure" in frame.locator("section[id='4']").inner_text()
    subset = render("@demo..movie", "--cache-only")
    assert subset["slide_ids"] == ["demo", "movie"]
    page.reload()
    ready()
    at(2)
    seek(1.5)
    at(2, 1)
    # Inserting a cue before this clip changes both its index and timestamp.
    script.write_text(script.read_text().replace("One.", "@(pause 2s) One."))
    render("@demo..movie", "--cache-only")
    page.reload()
    ready()
    at(2, 1)
    assert abs(position() - 3.5) < 0.02
    audio_only = render("@demo..movie", "--cache-only", marp=False)
    assert "visual" not in audio_only
    page.reload()
    page.wait_for_function("document.querySelector('audio').readyState >= 1")
    assert page.locator("#stage").is_hidden()
    page.locator("#transcript button").first.click()
    assert abs(position()) < 0.02
    assert not errors, errors
    print(
        "Marp/Chromium OK: timed and reverse transitions, fallback, reveals, movies, seeks, gaps and resume."
    )


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    binary = (
        os.environ.get("CHROME_PATH") or shutil.which("brave-browser") or shutil.which("chromium")
    )
    with TemporaryDirectory(prefix="preview test ") as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=binary)
        try:
            exercise(Path(tmp), browser.new_page(reduced_motion="no-preference"))
        finally:
            browser.close()
