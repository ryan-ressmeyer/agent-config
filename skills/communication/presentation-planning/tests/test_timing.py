# /// script
# requires-python = ">=3.11"
# ///
"""Exercise the deck-local command in disposable presentation directories."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "assets" / "tools" / "timing.py"


class TimingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.deck = Path(folder.name)
        self.write(
            "slides.md",
            "\n---\n".join(
                f"<!-- _id: {key} -->\n# {key}" for key in ("intro", "reveal", "end", "backup-q")
            ),
        )
        self.write(
            "script.md",
            """## @intro..reveal
The word (play) appears here. @(->) @(pause 3s) Now look at the top line.
## @end
TODO: Discuss the potential confound.
## @backup-q
An extended answer.
""",
        )

    def write(self, name, text):
        (self.deck / name).write_text(text)

    def command(self, *args, success=True):
        run = subprocess.run(
            [sys.executable, str(CLI), *args],
            check=False,
            cwd=self.deck,
            text=True,
            capture_output=True,
            timeout=10,
        )
        if success:
            self.assertEqual(run.returncode, 0, run.stderr)
        else:
            self.assertEqual(run.returncode, 2, run.stdout)
            self.assertNotIn("Traceback", run.stderr)
        return run

    def report(self, *args):
        return json.loads(self.command(*args, "--json").stdout)

    def test_no_rate_no_estimate_even_with_budget(self):
        data = self.report("@intro..reveal", "--budget-seconds", "9")
        self.assertEqual(data["words"], 11)
        self.assertEqual(data["known_wait_seconds"], 3)
        self.assertEqual(data["required_wpm"], 110)
        self.assertIsNone(data["estimate_seconds"])
        self.assertIsNone(data["wpm"])
        self.assertIsNone(self.report("@intro..reveal", "--budget-seconds", "3")["required_wpm"])

    def test_passage_once_including_literal_parenthetical(self):
        data = self.report("@intro..reveal", "--wpm", "120", "--budget-seconds", "8")
        self.assertEqual(data["estimate_seconds"], 8.5)
        self.assertEqual(data["delta_seconds"], 0.5)
        self.assertEqual(len(data["passages"]), 1)
        p = data["passages"][0]
        self.assertEqual(p["slide_ids"], ["intro", "reveal"])
        self.assertEqual([e["kind"] for e in p["events"]], ["speech", "advance", "pause", "speech"])
        self.assertIn("(play)", p["events"][0]["text"])
        self.assertEqual(p["source"]["line"], 1)
        self.assertEqual(p["events"][1]["action"], "next-slide")
        self.assertEqual(p["events"][0]["seconds"], 2.5)
        self.assertEqual(p["events"][-1]["slide_id"], "reveal")
        self.assertEqual(p["events"][-1]["seconds"], 3)

    def test_partial_coverage_has_subtotal_and_named_gap(self):
        data = self.report("--wpm", "120", "--budget-seconds", "80")
        self.assertEqual(data["words"], 11)
        self.assertEqual(data["slide_count"], 3)
        self.assertEqual(data["subtotal_seconds"], 8.5)
        self.assertIsNone(data["estimate_seconds"])
        self.assertIsNone(data["delta_seconds"])
        self.assertIsNone(data["required_wpm"])
        self.assertEqual(data["incomplete"], ["end"])
        text = self.command("--wpm", "120").stdout
        self.assertIn("@end", text)
        self.assertIn("unknown", text.lower())
        self.assertNotIn("backup-q", text)

    def test_rate_and_targets_for_sections_and_unprefixed_backups(self):
        self.write(
            "presentation.toml",
            """
[timing]
main = "@intro..reveal"
wpm = 60
budget_seconds = 20

[sections.opening]
slides = "@intro..reveal"
budget_seconds = 10
""",
        )
        data = self.report()
        self.assertEqual(data["slide_count"], 2)
        self.assertEqual(data["estimate_seconds"], 14)
        self.assertEqual(data["delta_seconds"], -6)
        self.assertEqual(data["sections"]["opening"]["delta_seconds"], 4)
        selected = self.report("--section", "opening", "--wpm", "120")
        self.assertEqual(selected["delta_seconds"], -1.5)
        self.assertEqual(selected["wpm_source"], "--wpm")
        self.assertIsNone(self.report("@intro..reveal")["budget_seconds"])

    def test_invalid_inputs_do_not_create_reports(self):
        for args in [
            ("@bogus",),
            ("@reveal..intro",),
            ("@intro",),
            ("--section", "nope"),
            ("--wpm", "nan"),
            ("--wpm", "-1"),
            ("--budget-seconds", "0"),
            ("--config", "missing.toml"),
            ("--script", "typo.md"),
        ]:
            with self.subTest(args=args):
                self.assertTrue(self.command(*args, success=False).stderr)
        self.write(
            "presentation.toml",
            '[sections.one]\nslides="@intro..reveal"\n[sections.two]\nslides="@intro..end"',
        )
        self.assertIn("overlap", self.command(success=False).stderr)

    def test_legacy_and_inline_fallback_only_by_request(self):
        self.write(
            "slides.md",
            """<!-- _id: top -->
# Top
---
<!-- _id: bottom -->
# Bottom
<!--
SPEAKER NOTES
Retained (especially here).
TIME: 03:00–12:00
-->
""",
        )
        self.write("script.md", "## @top\nSee this. (advance)")
        self.assertEqual(self.report()["incomplete"], ["bottom"])
        self.assertIn("--legacy-cues", " ".join(self.report()["warnings"]))
        data = self.report("--legacy-cues", "--mixed-notes")
        self.assertEqual(data["incomplete"], [])
        self.assertEqual(data["words"], 5)
        self.assertIsNone(data["estimate_seconds"])
        self.assertEqual(data["passages"][0]["events"][-1]["action"], "next-slide")

    def test_fragments_and_video_cues_do_not_change_slides(self):
        self.write(
            "slides.md",
            """# One
* step one
* step two
---
# Two
<video src="example.mp4" data-play-then-advance></video>
""",
        )
        self.write(
            "script.md", "## @one\nShow @(->) one @(->) two.\n## @two\nWatch. (advance) There."
        )
        data = self.report("--legacy-cues")
        self.assertEqual(data["playback_issues"], [])
        actions = [
            e["action"] for p in data["passages"] for e in p["events"] if e["kind"] == "advance"
        ]
        self.assertEqual(actions, ["fragment", "fragment", "play"])
        self.write("script.md", "## @one\nShow.\n## @two\nWatch.")
        data = self.report()
        self.assertEqual(len(data["playback_issues"]), 2)
        self.assertEqual(data["incomplete"], [])

    def test_pause_only_is_a_timed_passage_without_speaker_rate(self):
        self.write("script.md", "## @intro\n@(pause 1.75s)")
        data = self.report("@intro")
        self.assertEqual(data["estimate_seconds"], 1.75)
        self.assertEqual(data["words"], 0)

    def test_unknown_wait_prevents_total(self):
        self.write("slides.md", '# Movie\n<video src="absent.mp4" data-play-then-advance></video>')
        self.write("script.md", "## @movie\n@(play) Watch. @(wait for video)")
        data = self.report("--wpm", "60")
        self.assertIsNone(data["estimate_seconds"])
        self.assertEqual(data["incomplete"], ["movie"])
        self.assertIn("absent.mp4", str(data["passages"][0]["gaps"]))

    def test_possible_wait_outside_notes_is_for_review_only(self):
        self.write(
            "slides.md",
            """# Trace
<!--
FIGURE: Highlight both lines, then pause so the audience can compare them.
SOURCE: Example
-->
<!-- SPEAKER NOTES: Compare these two lines. -->
""",
        )
        self.write("script.md", "")
        data = self.report("--budget-seconds", "2")
        self.assertEqual(data["words"], 4)
        self.assertEqual(data["known_wait_seconds"], 0)
        self.assertIn("slides.md:3", " ".join(data["warnings"]))
        self.assertIn("possible wait", " ".join(data["warnings"]))

    def test_unknown_commands_are_diagnostics_instead_of_silent_time(self):
        self.write("script.md", "## @intro\nThis @(paus 8s) matters.")
        data = self.report("@intro", "--wpm", "60")
        self.assertEqual(data["words"], 2)
        self.assertIsNone(data["estimate_seconds"])
        text = self.command("@intro").stdout
        self.assertIn("1 slide  ·  1 passage  ·  2 words", text)
        self.assertIn("script.md:2", text)
        self.assertIn("@(paus 8s)", text)

    def test_loop_wait_and_unstarted_wait_have_no_inferred_duration(self):
        self.write(
            "slides.md", '# Movie\n<video src="clip.webm" loop data-play-then-advance></video>'
        )
        for cue, detail in (("@(play)", "loop"), ("", "active video")):
            self.write("script.md", f"## @movie\n{cue} @(wait for video)")
            data = self.report("--wpm", "120")
            self.assertIsNone(data["estimate_seconds"])
            self.assertIn(detail, str(data["passages"][0]["gaps"]))

    def test_deck_diagnostics_remain_local_to_the_requested_range(self):
        self.write("script.md", "## @intro\nLook.\n## @reveal\n@(unknown)")
        data = self.report("@intro", "--wpm", "60")
        self.assertEqual(data["estimate_seconds"], 1)
        self.assertFalse(data["warnings"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg/ffprobe")
    def test_overlapping_movie_speech_and_pause(self):
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=black:size=16x16:rate=10:duration=8",
                "-c:v",
                "mpeg4",
                str(self.deck / "movie.mp4"),
            ],
            check=True,
        )
        self.write("slides.md", '# Movie\n<video src="movie.mp4" data-play-then-advance></video>')
        self.write(
            "script.md",
            "## @movie\nBefore. @(play) Three words here. @(pause 1s) @(wait for video) After.",
        )
        data = self.report("--wpm", "60")
        self.assertEqual(data["known_wait_seconds"], 5)
        self.assertEqual(data["estimate_seconds"], 10)
        self.assertEqual(self.report("--wpm", "20")["estimate_seconds"], 16)
        self.assertIsNone(self.report()["estimate_seconds"])
        self.assertEqual(self.report()["known_wait_seconds"], 1)
        self.assertIn("remaining video", self.command().stdout)

    def test_unmarked_trailing_backups_and_disjoint_shared_blocks_need_review(self):
        self.write("slides.md", "# Start\n---\n# Middle\n---\n# End\n---\n# Backup Q\n---\n# Old")
        self.write("script.md", "## @start, @end\nJust @(->) once.\n## @middle\nMiddle.")
        data = self.report()
        self.assertIn("old", " ".join(data["warnings"]))
        self.assertIn("nonconsecutive", " ".join(data["playback_issues"]))
        selected = self.report("@start..end")
        self.assertEqual(selected["words"], 3)
        self.assertEqual(selected["warnings"], [])


if __name__ == "__main__":
    unittest.main()
