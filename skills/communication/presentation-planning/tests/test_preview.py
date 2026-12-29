# /// script
# requires-python = ">=3.11"
# ///
"""End-to-end incremental narration using small deterministic PCM clips."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import wave
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
SPEECH = SKILL / "scripts" / "speech"
sys.path.insert(0, str(SPEECH))
sys.path.insert(0, str(SKILL / "assets" / "tools"))
import preview
import timing


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.out = root / "review"
        self.cache = root / "cache"
        self.slides = root / "slides.md"
        self.script = root / "script.md"
        self.config = root / "presentation.toml"
        self.rules = root / "pronunciation.toml"
        self.slides.write_text("# Start\n---\n# Line\n---\n# End\n---\n# Backup Q\n")
        self.source = (
            "## @start..line\nThe word (play). @(->) @(pause 2s) See V1.\n"
            "## @end\nThank you.\n## @backup-q\nExcluded.\n"
        )
        self.script.write_text(self.source)
        self.rules.write_text('[replacements]\nV1="V one"\n')
        self.config.write_text(
            "[timing]\nwpm=120\nbudget_seconds=6\n"
            '[sections.opening]\nslides="@start..line"\nbudget_seconds=3\n'
            '[speech]\npronunciation="pronunciation.toml"\n'
        )
        self.args = [
            "--slides",
            str(self.slides),
            "--output",
            str(self.out),
            "--cache-dir",
            str(self.cache),
            "--json",
        ]
        self.calls = []
        self.loads = []

    def engine(self, voices, device, speed):
        self.loads.append((voices, device, speed))

        def speak(voice, text):
            self.calls.append(text)
            if text == "Bad.":
                raise ValueError("bad audio")
            frames = 36000 if text == "Longer." else 24000
            return b"\x13\x00" * frames

        return speak

    def invoke(self, *args, fail=None, check=False):
        stdout, stderr = io.StringIO(), io.StringIO()

        def call():
            if check:
                timing.main(
                    [
                        "--slides",
                        str(self.slides),
                        "--audio",
                        str(self.out / "timeline.json"),
                        "--json",
                        *args,
                    ]
                )
            else:
                preview.main([*self.args, *args], engine_factory=self.engine)

        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            if fail:
                with self.assertRaises(SystemExit) as exc:
                    call()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(fail, stderr.getvalue())
                return
            try:
                call()
            except SystemExit:
                self.fail(stderr.getvalue())
        result = json.loads(stdout.getvalue())
        if not check:
            self.assertEqual(result, json.loads((self.out / "timeline.json").read_text()))
        return result

    def test_wav_events_passages_sections_and_estimate_stay_distinct(self):
        data = self.invoke()
        self.assertEqual(self.calls, ["The word (play).", "See V one.", "Thank you."])
        self.assertEqual(data["estimate_seconds"], 5.5)
        self.assertEqual(data["audio"]["seconds"], 5)
        self.assertEqual(data["audio"]["speech_seconds"], 3)
        self.assertEqual(data["audio"]["pause_seconds"], 2)
        self.assertEqual(data["audio"]["delta_seconds"], -1)
        self.assertEqual(data["audio"]["profile"]["voice"], "am_michael")
        self.assertEqual(data["sections"]["opening"]["audio"]["seconds"], 4)
        self.assertEqual(data["sections"]["opening"]["audio"]["delta_seconds"], 1)
        a, b = data["passages"]
        self.assertEqual((a["start_frame"], a["end_frame"], b["end_frame"]), (0, 96000, 120000))
        self.assertEqual([e["start_frame"] for e in a["events"]], [0, 24000, 24000, 72000])
        self.assertEqual(a["events"][3]["text"], "See V1.")
        self.assertEqual(a["events"][3]["expanded"], "See V one.")
        self.assertEqual(a["events"][3]["slide_id"], "line")
        with wave.open(str(self.out / "narration.wav")) as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 24000, 120000))
            wav.setpos(24000)
            self.assertEqual(wav.readframes(48000), bytes(96000))
        self.assertIn("narration.wav", (self.out / "index.html").read_text())

    def test_cache_hits_and_pause_or_figure_edits_never_load_the_model(self):
        self.invoke()
        self.slides.write_text(self.slides.read_text().replace("# End", "# End\nNew diagram"))
        self.script.write_text(self.source.replace("2s", "3s"))
        result = self.invoke("--cache-only")
        self.assertEqual(result["audio"]["seconds"], 6)
        self.assertEqual(result["cache"], {"hits": 3, "misses": 0})
        self.assertEqual(result["passages"][1]["start_frame"], 120000)
        self.assertEqual(self.invoke("@end")["cache"], {"hits": 1, "misses": 0})
        self.assertEqual(self.invoke("--section", "opening")["audio"]["seconds"], 5)
        self.assertEqual(len(self.loads), 1)

    def test_regenerate_only_changed_utterance_or_used_pronunciation(self):
        self.invoke()
        self.calls.clear()
        self.script.write_text(self.source.replace("The word (play).", "Longer."))
        changed = self.invoke()
        self.assertEqual(changed["cache"], {"hits": 2, "misses": 1})
        self.assertEqual(self.calls, ["Longer."])
        self.assertEqual(changed["passages"][1]["start_frame"], 108000)
        self.rules.write_text('[replacements]\nV1="V one"\nUnused="otherwise"\n')
        self.assertEqual(self.invoke()["cache"]["hits"], 3)
        self.rules.write_text('[replacements]\nV1="Vee one"\n')
        self.assertEqual(self.invoke()["cache"]["misses"], 1)
        self.assertEqual(self.calls, ["Longer.", "See Vee one."])
        for settings in [("--speed", "1.1"), ("--voice", "af_heart")]:
            self.assertEqual(self.invoke(*settings)["cache"]["misses"], 3)

    def test_model_free_timing_rechecks_source_and_wav_but_accepts_new_budget(self):
        self.invoke()
        reviewed = self.invoke("--budget-seconds", "5", "--wpm", "90", check=True)
        self.assertEqual(reviewed["audio"]["delta_seconds"], 0)
        self.assertNotEqual(reviewed["estimate_seconds"], 5.5)
        self.assertEqual(self.invoke("--section", "opening", check=True)["audio"]["seconds"], 4)
        self.script.write_text(self.source.replace("2s", "1s"))
        self.invoke(fail="stale", check=True)
        self.script.write_text(self.source.replace("Thank you.", "Correction."))
        self.invoke(fail="stale", check=True)
        self.script.write_text(self.source)
        wav = self.out / "narration.wav"
        with wav.open("r+b") as f:
            f.seek(-2, 2)
            f.write(bytes(2))
        self.invoke(fail="WAV", check=True)
        self.assertEqual(len(self.loads), 1)

    def test_gap_is_never_a_zero_duration_passage(self):
        self.script.write_text(self.source.replace("Thank you.", "TODO: finish"))
        self.invoke(fail="incomplete")
        self.assertFalse(self.out.exists())
        self.assertEqual(self.loads, [])
        data = self.invoke("--partial")
        self.assertEqual(data["incomplete"], ["end"])
        self.assertIsNone(data["audio"]["seconds"])
        self.assertIsNone(data["audio"]["delta_seconds"])
        self.assertEqual(data["audio"]["subtotal_seconds"], 4)
        self.assertIsNone(data["passages"][-1]["start_frame"])
        self.assertEqual(data["sections"]["opening"]["audio"]["seconds"], 4)
        self.assertIsNone(self.invoke(check=True)["audio"]["seconds"])

    def test_video_wait_overlaps_real_speech_and_pause_regardless_of_estimate(self):
        self.slides.write_text('# Start\n<video data-play-then-advance src="a.mp4"></video>')
        self.script.write_text(
            "## @start\nIntro. @(play) Talk. @(pause 1s) @(wait for video) Done."
        )
        self.config.unlink()
        with patch("timeline.movie_seconds", return_value=5):
            for flags in [[], ["--wpm", "9"]]:
                report = self.invoke(*flags)
                self.assertEqual(report["audio"]["video_wait_seconds"], 3)
                self.assertEqual(report["audio"]["seconds"], 7)
                self.assertEqual(report["passages"][0]["events"][-1]["start_frame"], 144000)
        self.invoke(fail="video file missing")

    def test_previous_preview_survives_cache_miss_failure_or_foreign_directory(self):
        self.out.mkdir()
        other = self.out / "personal"
        other.write_text("keep")
        self.invoke(fail="output")
        self.assertEqual(other.read_text(), "keep")
        self.out = self.out.parent / "safe"
        self.args[self.args.index("--output") + 1] = str(self.out)
        self.invoke()
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.script.write_text(self.source.replace("Thank you.", "Bad."))
        self.invoke("--cache-only", fail="cache miss")
        self.assertEqual(len(self.loads), 1)
        self.invoke(fail="bad audio")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_unfinished_transitions_do_not_inflate_the_recorded_word_count(self):
        self.script.write_text(
            self.source.replace("Thank you.", "One transition.\n\nTODO: fill in.")
        )
        data = self.invoke("--partial")
        self.assertEqual(data["words"], 7)
        self.assertEqual(data["audio"]["words"], 5)
        self.assertEqual(self.invoke(check=True)["audio"]["words"], 5)
        self.assertNotIn("One transition.", self.calls)

    def test_preview_updates_only_managed_files_and_keeps_an_unchanged_wave(self):
        self.out.mkdir()
        self.invoke()
        wav = self.out / "narration.wav"
        self.assertEqual(wav.stat().st_mode & 0o077, 0)
        other = self.out / "notes.md"
        other.write_text("My notes.")
        original = wav.stat().st_ino
        self.invoke("--cache-only", "--budget-seconds", "7")
        self.assertEqual(wav.stat().st_ino, original)
        self.assertEqual(other.read_text(), "My notes.")
        with wav.open("wb") as f:
            f.write(b"broken")
        self.invoke("--cache-only")
        self.assertEqual(self.invoke(check=True)["audio"]["seconds"], 5)

    def test_interrupted_replacement_restores_previous_bundle(self):
        self.invoke()
        original = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.script.write_text(self.source.replace("2s", "1s"))
        replace = Path.replace

        def fail(path, target):
            if path.name == "timeline.json":
                raise OSError("publish failed")
            return replace(path, target)

        with patch.object(Path, "replace", fail):
            self.invoke(fail="publish failed")
        self.assertTrue({p.name: p.read_bytes() for p in self.out.iterdir()} == original)

    def test_changes_to_dictionary_require_refresh_and_cache_still_reuses_unaffected_text(self):
        self.invoke()
        self.rules.write_text('[replacements]\nV1="Vee one"\n')
        self.invoke(check=True, fail="stale")
        self.assertEqual(self.invoke()["cache"], {"hits": 2, "misses": 1})
        self.assertEqual(self.invoke(check=True)["audio"]["seconds"], 5)

    def test_explicit_partial_audio_is_only_valid_for_gaps_it_actually_covered(self):
        self.invoke("@start..line")
        self.invoke(check=True, fail="cover")
        self.assertEqual(self.invoke("@start..line", check=True)["audio"]["seconds"], 4)
        for flags in [("--voice", "../other"), ("--speed", "nan"), ("--speed", "0")]:
            with self.subTest(flags=flags):
                self.invoke(*flags, fail="error")
        self.assertEqual(len(self.loads), 1)

    def test_profile_metadata_and_engine_dependencies_agree_with_the_audition(self):
        def dependencies(name):
            return (SPEECH / name).read_text().split("# ///")[1]

        self.assertEqual(dependencies("audition.py"), dependencies("preview.py"))
        data = self.invoke("--voice", "af_heart", "--speed", "1.05")
        profile = data["audio"]["profile"]
        self.assertEqual(profile["speed"], 1.05)
        self.assertEqual(profile["voice"], "af_heart")
        self.assertTrue(profile["revision"])

    def test_label_and_script_are_text_in_the_local_review(self):
        title = "Speaker </script><b> draft"
        data = self.invoke("--title", title)
        self.assertEqual(data["title"], title)
        page = (self.out / "index.html").read_text()
        self.assertNotIn(title, page)
        self.assertIn(r"Speaker \u003c/script>", page)

    def test_reject_changed_lengths_and_missing_audio_fields(self):
        data = self.invoke()
        data["passages"][0]["events"][0]["audio_seconds"] = 123.0
        timeline = self.out / "timeline.json"
        timeline.write_text(json.dumps(data))
        self.invoke(check=True, fail="invalid")
        timeline.write_text(json.dumps({"schema": data["schema"], "audio": {}, "passages": []}))
        self.invoke(check=True, fail="invalid")

    def test_reader_and_player_round_half_centiseconds_consistently(self):
        self.assertEqual(timing.duration(628.525), "10:28.53")
        self.assertEqual(timing.duration(59.995), "1:00")

    def test_marp_is_optional_and_a_failed_render_preserves_the_previous_bundle(self):
        with patch("shutil.which", return_value=None):
            self.assertNotIn("visual", self.invoke())
            saved = {p.name: p.read_bytes() for p in self.out.iterdir()}
            self.invoke("--marp", "--cache-only", fail="Marp CLI")
        self.assertEqual(saved, {p.name: p.read_bytes() for p in self.out.iterdir()})
        self.assertEqual(len(self.loads), 1)

    @unittest.skipUnless(shutil.which("marp"), "needs Marp CLI")
    def test_marp_keeps_native_transitions_without_presenter_content(self):
        self.slides.write_text(
            """<style>
@keyframes marp-incoming-transition-branch { from { opacity: 0 } }
h1 { view-transition-name: title }
</style>

<!-- _transition: branch 900ms -->
# Start
<script>parent.unwanted = true</script>
---
<!-- _transition: fade 1.2s -->
# Line
---
# End
---
# Backup Q
"""
        )
        self.invoke("--marp")
        page = (self.out / "index.html").read_text()
        markup = json.loads(page.split('id="deck">', 1)[1].split("</script>", 1)[0])
        sections = []

        class Sections(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "section":
                    sections.append(dict(attrs))

        Sections().feed(markup)
        start, line, end, backup = sections
        branch = {"name": "branch", "duration": "900ms"}
        self.assertEqual(json.loads(start.get("data-transition", "null")), branch)
        self.assertEqual(json.loads(line["data-transition-back"]), branch)
        fade = {"name": "fade", "duration": "1.2s", "builtinFallback": True}
        self.assertEqual(json.loads(line["data-transition"]), fade)
        self.assertEqual(json.loads(end["data-transition-back"]), fade)
        self.assertNotIn("data-transition", end)
        self.assertNotIn("data-transition-back", backup)
        self.assertIn("@keyframes marp-incoming-transition-branch", markup)
        self.assertIn("@keyframes marp-incoming-transition-__builtin__fade", markup)
        self.assertIn("::view-transition-group", markup)
        self.assertRegex(markup, r"view-transition-name:\s*title")
        self.assertNotIn("<script", markup)
        self.assertNotIn('class="bespoke-marp-osc"', markup)
        self.assertNotIn('class="bespoke-marp-note"', markup)
        self.assertNotIn("Thank you.", markup)
        self.assertIn("default-src 'none'", markup)

    def test_marp_refuses_to_shift_cues_if_the_slide_count_disagrees(self):
        command = self.out.parent / "marp"
        command.write_text(
            '#!/bin/sh\nwhile [ "$1" != "-o" ] && [ "$#" -gt 0 ]; do shift; done\n'
            """echo '<html><head></head><body><svg data-marpit-svg=""></svg></body></html>' > "$2"\n"""
        )
        command.chmod(0o700)
        with patch("shutil.which", return_value=str(command)):
            self.invoke("--marp", fail="1 rendered slides for 4")
        self.assertFalse(self.out.exists())
        self.assertEqual(self.loads, [])
