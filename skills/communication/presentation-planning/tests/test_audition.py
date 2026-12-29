# /// script
# requires-python = ">=3.11"
# ///
"""Use tiny PCM takes to test the local audition bundle without a model."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path

SPEECH = Path(__file__).resolve().parents[1] / "scripts" / "speech"
sys.path.insert(0, str(SPEECH))
from audition import main
from passages import expand, load_replacements


class FakeVoice:
    def __init__(self, voices, device, speed):
        self.device = "cpu"
        self.voices = voices

    def __call__(self, voice, text):
        if text.startswith("Break"):
            raise ValueError("missing final sentence")
        return b"\x01\x00" * (12000 if voice == "af_heart" else 6000)

    def peak_mib(self):
        return None


class AuditionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.slides = self.root / "slides.md"
        self.slides.write_text("<!-- _id: start -->\n# Slide\n---\n<!-- _id: next -->\n# End")
        self.script = self.root / "script.md"
        self.script.write_text(
            "## @start\nV1 (play). @(pause 1s) More.\n## @next\nLiteral </script><b> text."
        )
        self.out = self.root / "audition"
        self.args = [
            "--slides",
            str(self.slides),
            "--output",
            str(self.out),
            "--pronunciation",
            str(SPEECH / "pronunciation.toml"),
        ]

    def run_cli(self, *args, factory=FakeVoice):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            main([*self.args, *args], engine_factory=factory)

    def test_bundle_has_real_frame_counts_cues_and_repeated_measurement(self):
        self.run_cli("@start", "@next", "--repeat")
        report = json.loads((self.out / "report.json").read_text())
        self.assertEqual(len(report["clips"]), 2)
        first, second = report["clips"]
        self.assertEqual(first["selector"], "@start")
        self.assertEqual([t["voice"] for t in first["takes"]], ["af_heart", "am_michael"])
        for take, secs in zip(first["takes"], [2.0, 1.5]):
            self.assertEqual(take["seconds"], secs)
            self.assertEqual(take["speech_seconds"], secs - 1)
            self.assertEqual(take["repeat_seconds"], secs)
            self.assertGreater(take["render_seconds"], 0)
            self.assertAlmostEqual(
                take["seconds_per_speech_minute"], take["render_seconds"] * 60 / (secs - 1)
            )
            self.assertEqual(take["events"][0]["text"], "V1 (play).")
            self.assertEqual(take["events"][0]["expanded"], "V one (play).")
            with wave.open(str(self.out / take["file"])) as audio:
                self.assertEqual(audio.getparams()[:4], (1, 2, 24000, int(secs * 24000)))
        self.assertNotIn("repeat_seconds", second["takes"][0])
        page = (self.out / "index.html").read_text()
        self.assertIn(first["takes"][0]["file"], page)
        self.assertNotIn("</script><b>", page)
        self.assertIn("<audio", page)
        self.assertNotIn("https://", page)

    def test_prepare_all_before_loading_weights_or_writing_output(self):
        def unexpected(*args):
            self.fail("loaded model for an invalid request")

        for args in [
            ("@start", "@missing"),
            ("@start", "--speed", "nan"),
            ("@start", "--voice", "../wrong"),
            ("@start", "--voice", "af_a", "--voice", "af_a"),
        ]:
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                self.run_cli(*args, factory=unexpected)
            self.assertEqual(exc.exception.code, 2)
            self.assertFalse(self.out.exists())

    def test_failed_render_is_not_published_and_existing_results_are_safe(self):
        self.script.write_text("## @start\nSpeak.\n## @next\nBreak.")
        with self.assertRaises(SystemExit):
            self.run_cli("@start", "@next")
        self.assertFalse(self.out.exists())
        self.run_cli("@start", "--voice", "am_michael")
        original = (self.out / "report.json").read_bytes()
        with self.assertRaises(SystemExit):
            self.run_cli("@start")
        self.assertEqual((self.out / "report.json").read_bytes(), original)

    def test_sample_dictionary_covers_science_without_changing_other_numbers(self):
        mapping = load_replacements(SPEECH / "pronunciation.toml")
        self.assertEqual(
            expand("LGN, V1, DPI, RGC at 500 Hz. 0.71, 0.710.", mapping),
            "L G N, V one, D P I, R G C at five hundred hertz. zero point seven one, 0.710.",
        )
