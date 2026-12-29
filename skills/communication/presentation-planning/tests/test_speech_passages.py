# /// script
# requires-python = ">=3.11"
# ///
"""Exercise auditions with synthetic authoring sources and sample frames."""

import copy
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from speech.passages import expand, load_replacements, prepare, render


class ReplacementTests(unittest.TestCase):
    def test_literal_replacements_take_the_longest_whole_term_once(self):
        text = "AI system! (AI),\tai and AIs. 2; 12, 2.5, 1.2, .2 and 2."
        replacements = {
            "AI": "A I",
            "AI system": "AI machine",
            "2": "two",
            "1.2": "one point two",
        }
        self.assertEqual(
            expand(text, replacements),
            "AI machine! (A I),\tai and AIs. two; 12, 2.5, one point two, .2 and two.",
        )

    def test_numeric_keys_do_not_rewrite_part_of_a_signed_or_grouped_number(self):
        text = "1,500 Hz, −0.71, -0.71, +0.71, 500,000 and 0.71."
        rules = {
            "0.71": "zero point seven one",
            "500 Hz": "five hundred hertz",
            "500": "five hundred",
        }
        self.assertEqual(
            expand(text, rules),
            "1,500 Hz, −0.71, -0.71, +0.71, 500,000 and zero point seven one.",
        )
        rules["-0.71"] = "negative zero point seven one"
        self.assertEqual(expand("-0.71", rules), "negative zero point seven one")

    def test_dictionary_loads_string_literals(self):
        self.assertEqual(load_replacements(None), {})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pronunciation.toml"
            path.write_text("[replacements]\n'0.5' = 'zero point five'\nAI = 'A I'\n")
            self.assertEqual(load_replacements(path), {"0.5": "zero point five", "AI": "A I"})

    def test_dictionary_rejects_malformed_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pronunciation.toml"
            for toml in (
                "replacements = 7",
                "replacements.AI = ['A I']",
                "replacements.'' = 'A I'",
                "replacements.AI = '  '",
                "replacements.AI = '...'",
                "replacements.AI = '@(advance)'",
                "replacements.AI = '@ (foo)'",
                "[replacments]\nAI = 'A I'",
            ):
                with self.subTest(toml=toml):
                    path.write_text(toml)
                    with self.assertRaises((TypeError, ValueError)):
                        load_replacements(path)

    def test_expansion_rejects_cue_assembled_at_a_replacement_boundary(self):
        with self.assertRaisesRegex(ValueError, "cue"):
            expand("Marker(play) now.", {"Marker": "beep @"})


class PreparationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.slides = Path(directory.name) / "slides.md"
        self.script = self.slides.with_name("script.md")
        self.slides.write_text("# One\n---\n# Two\n---\n# Three\n")

    def test_range_prepares_shared_passage_once_with_original_events(self):
        self.script.write_text(
            "## @one..two\nAI (play) here. @(->) @(pause 0.125s) AI there. @(play)\n"
            "## @three\nTODO: Later.\n"
        )
        self.slides.with_name("presentation.toml").write_text("[timing]\nwpm = 60\n")
        data = prepare(self.slides, "@one..two", {"AI": "A I"})
        self.assertEqual(data.keys(), {"selector", "words", "warnings", "events"})
        self.assertEqual(data["selector"], "@one..two")
        self.assertEqual(data["words"], 5)
        events = data["events"]
        self.assertEqual(
            [event["kind"] for event in events],
            [
                "speech",
                "advance",
                "pause",
                "speech",
                "play",
            ],
        )
        self.assertEqual(
            [event["slide_id"] for event in events],
            [
                "one",
                "one",
                "two",
                "two",
                "two",
            ],
        )
        self.assertEqual(events[0]["source"], {"path": str(self.script), "line": 2})
        self.assertEqual(events[0]["text"], "AI (play) here.")
        self.assertEqual(events[0]["expanded"], "A I (play) here.")
        self.assertNotIn("seconds", events[0])
        self.assertEqual(events[2]["seconds"], 0.125)
        self.assertIn("expected one pending video", " ".join(data["warnings"]))

    def test_legacy_and_mixed_notes_use_timing_routes(self):
        self.slides.write_text("# One\n---\n# Two\n<!-- SPEAKER NOTES: Keep these. -->\n")
        alternate = self.slides.with_name("alternate.md")
        alternate.write_text("## @one\nRead this. (advance)\n")
        data = prepare(
            self.slides,
            "@one..two",
            {},
            legacy_cues=True,
            mixed_notes=True,
            script=alternate,
        )
        self.assertIn("events", data)
        self.assertEqual(
            [event["kind"] for event in data["events"]],
            [
                "speech",
                "advance",
                "speech",
            ],
        )
        self.assertEqual(data["events"][0]["source"]["path"], str(alternate))
        self.assertEqual(data["events"][-1]["source"]["path"], str(self.slides))

    def test_explicit_selector_required_and_shared_passage_cannot_split(self):
        self.script.write_text("## @one..two\nFirst. @(->) Second.\n")
        for selector, message in (("", "selector"), ("@one", "splits a shared passage")):
            with self.subTest(selector=selector), self.assertRaisesRegex(ValueError, message):
                prepare(self.slides, selector, {})

    def test_selection_rejects_gaps(self):
        self.script.write_text("## @one\nFinished.\n## @three\nChunk @(unknown).\n")
        for selector, message in (
            ("@one..two", "no spoken passage"),
            ("@three", "unrecognized cue"),
        ):
            with self.subTest(selector=selector), self.assertRaisesRegex(ValueError, message):
                prepare(self.slides, selector, {})

    def test_pronunciation_failure_identifies_the_source_line(self):
        self.script.write_text("## @one\nThe ratio is 1/100.\n")

        def reject(text):
            raise ValueError("Spell out fractions")

        with self.assertRaisesRegex(ValueError, r"script.md:2.*@one.*Spell out fractions"):
            render(prepare(self.slides, "@one", {}), reject)

    def test_selection_rejects_wait_for_video(self):
        self.script.write_text("## @one\nWords. @(wait for video)\n")
        with self.assertRaisesRegex(ValueError, "wait for video"):
            prepare(self.slides, "@one", {})

    def test_selection_with_only_valid_pauses_has_zero_speech(self):
        self.script.write_text("## @one\n@(pause 1s)\n")
        with self.assertRaisesRegex(ValueError, "no speech"):
            prepare(self.slides, "@one", {})


class RenderingTests(unittest.TestCase):
    def test_render_assembles_pcm_and_exclusive_frame_offsets(self):
        prepared = {
            "events": [
                {"kind": "speech", "expanded": "First.", "source": {"line": 1}},
                {"kind": "advance"},
                {"kind": "play"},
                {"kind": "pause", "seconds": 0.125},
                {"kind": "speech", "expanded": "Second.", "source": {"line": 2}},
            ]
        }
        original = copy.deepcopy(prepared)
        spoken = []

        def synthesize(text):
            spoken.append(text)
            return {"First.": b"\x01\x00\x02\x00", "Second.": b"\xff\xff"}[text]

        result = render(prepared, synthesize)
        self.assertIsInstance(result, tuple)
        pcm, events = result
        self.assertEqual(spoken, ["First.", "Second."])
        self.assertEqual(pcm, b"\x01\x00\x02\x00" + bytes(6000) + b"\xff\xff")
        self.assertEqual(
            [(event["start_frame"], event["end_frame"]) for event in events],
            [(0, 2), (2, 2), (2, 2), (2, 3002), (3002, 3003)],
        )
        self.assertEqual(prepared, original)
        events[0]["source"]["line"] = 10
        self.assertEqual(prepared, original)

    def test_render_rejects_invalid_pcm(self):
        prepared = {"events": [{"kind": "speech", "expanded": "Text."}]}
        for invalid in (b"", b"\x00", "not PCM"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "PCM"):
                render(prepared, lambda text, invalid=invalid: invalid)

    def test_render_rejects_pathological_total_pause_before_synthesis(self):
        def synthesize(text):
            self.fail("synthesis ran before validating the pauses")

        for seconds in (float("inf"), 1e300, 599.0):
            with self.subTest(seconds=seconds):
                prepared = {
                    "events": [
                        {"kind": "speech", "expanded": "Text."},
                        {"kind": "pause", "seconds": seconds},
                        {"kind": "pause", "seconds": 2},
                    ]
                }
                with self.assertRaisesRegex(ValueError, "silence|pause"):
                    render(prepared, synthesize)


if __name__ == "__main__":
    unittest.main()
