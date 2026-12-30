# /// script
# requires-python = ">=3.11"
# dependencies = ["selenium>=4.38,<5"]
# ///
"""Opt-in loopback check with Firefox or Zen. Set FIREFOX_PATH and SE_GECKODRIVER as needed."""

import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from check_player import write_deck
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from test_server import running, wait


def exercise(root, browser):
    write_deck(root)

    def engine(*args):
        return lambda voice, text: bytes(48000)

    def until(script, message):
        WebDriverWait(browser, 12).until(lambda page: page.execute_script(script), message)

    with running(root, engine) as url:
        state = wait(url)
        assert not state["error"], state
        browser.get(url)
        until(
            """
            const doc = document.querySelector('iframe')?.contentDocument;
            return document.querySelector('audio')?.readyState >= 1 &&
                doc?.querySelector('.bespoke-marp-active section')?.id === '1' &&
                doc.querySelector('img[alt=fig]')?.complete;
            """,
            "No active slide or figure in the preview frame",
        )
        width = browser.execute_script("""
            return document.querySelector('iframe').contentDocument
                .querySelector('img[alt=fig]').naturalWidth;
        """)
        assert width == 50, f"figure.svg has natural width {width}, expected 50"
        browser.execute_script("document.querySelector('audio').currentTime = 8.25")
        until(
            """
            const doc = document.querySelector('iframe').contentDocument;
            const video = doc.querySelector('.bespoke-marp-active video');
            return video?.readyState >= 2 && !video.seeking && video.paused &&
                Math.abs(video.currentTime - 1.25) < .07;
            """,
            "Movie did not seek to 1.25 s on the active slide",
        )
        print("Gecko OK. Active slide, figure and movie seeking.")


if __name__ == "__main__":
    options = webdriver.FirefoxOptions()
    options.add_argument("-headless")
    if binary := os.environ.get("FIREFOX_PATH"):
        options.binary_location = binary
    driver = os.environ.get("SE_GECKODRIVER") or shutil.which("geckodriver")
    if not driver:
        raise SystemExit("Put geckodriver on PATH or set SE_GECKODRIVER.")
    with TemporaryDirectory(prefix="gecko check ") as tmp:
        service = webdriver.FirefoxService(driver, env=dict(os.environ, HOME=tmp, TMPDIR=tmp))
        with webdriver.Firefox(service=service, options=options) as browser:
            root = Path(tmp) / "deck"
            root.mkdir()
            exercise(root, browser)
