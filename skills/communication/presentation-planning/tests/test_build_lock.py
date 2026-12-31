# /// script
# requires-python = ">=3.11"
# ///
"""Exercise the template, or a deck's MARP_BUILD_SCRIPT, without invoking Marp."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/build.sh.template"
DRIVER = Path(os.environ.get("MARP_BUILD_SCRIPT", TEMPLATE))

# Observe a real directory lock from a new open file description at each stage.
STAGE = """#!/usr/bin/env bash
set -eu
step=compile
if [[ ${0##*/} == npx ]]; then
    output=${!#}
    step=${output##*.}
fi
if flock -n . true; then echo "unlocked $step" >> log; fi
echo "$JOB $step" >> log
if [[ $JOB == fail && $step == pdf ]]; then exit 37; fi
if [[ $JOB == first && $step == html ]]; then
    touch ready
    for _ in {1..500}; do
        if [[ -e finish ]]; then exit 0; fi
        sleep .02
    done
    exit 41
fi
"""


class BuildLockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for tool in ("uv", "npx"):
            path = self.root / tool
            path.write_text(STAGE)
            path.chmod(0o755)
        self.deck = self.copy("one talk")

    def copy(self, name):
        deck = self.root / name
        deck.mkdir()
        shutil.copyfile(DRIVER, deck / "build.sh")
        return deck

    def start(self, deck, name):
        p = subprocess.Popen(
            ["bash", str(deck / "build.sh"), "-o", name],
            cwd=self.root,
            env=dict(os.environ, JOB=name, PATH=f"{self.root}:{os.environ['PATH']}"),
        )
        self.addCleanup(self.finish, p)
        return p

    @staticmethod
    def finish(p):
        if p.poll() is None:
            p.kill()
        p.wait(timeout=5)

    def test_single_deck_waits_through_html_while_another_deck_builds(self):
        first = self.start(self.deck, "first")
        self.addCleanup((self.deck / "finish").touch)
        until = time.monotonic() + 5
        while not (self.deck / "ready").exists():
            self.assertIsNone(first.poll())
            self.assertLess(time.monotonic(), until)
            time.sleep(0.02)
        second = self.start(self.deck, "second")
        self.assertEqual(self.start(self.copy("other"), "third").wait(timeout=4), 0)
        with self.assertRaises(subprocess.TimeoutExpired):
            second.wait(timeout=0.25)
        (self.deck / "finish").touch()
        self.assertEqual(first.wait(timeout=5), 0)
        self.assertEqual(second.wait(timeout=5), 0)
        self.assertEqual(
            (self.deck / "log").read_text().splitlines(),
            [
                f"{job} {stage}"
                for job in ("first", "second")
                for stage in ("compile", "pdf", "html")
            ],
        )

    def test_failure_releases_the_lock_and_propagates_the_exit_status(self):
        self.assertEqual(self.start(self.deck, "fail").wait(timeout=5), 37)
        self.assertEqual(self.start(self.deck, "retry").wait(timeout=5), 0)
        self.assertEqual(
            (self.deck / "log").read_text().splitlines(),
            [
                "fail compile",
                "fail pdf",
                "retry compile",
                "retry pdf",
                "retry html",
            ],
        )


if __name__ == "__main__":
    unittest.main()
