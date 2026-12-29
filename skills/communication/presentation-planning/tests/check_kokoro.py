# /// script
# requires-python = ">=3.11"
# ///
"""Opt-in real Kokoro smoke test. Use cached dependencies and voices, without a private deck."""

import json
import os
import subprocess
import tempfile
import wave
from pathlib import Path

SPEECH = Path(__file__).resolve().parents[1] / "scripts" / "speech"


def check_incremental(deck):
    def preview(*args):
        subprocess.run(
            [
                "uv",
                "run",
                "--offline",
                str(SPEECH / "preview.py"),
                "@demo..reveal",
                "--output",
                "preview",
                "--cache-dir",
                "cache",
                "--pronunciation",
                str(SPEECH / "pronunciation.toml"),
                *args,
            ],
            cwd=deck,
            check=True,
            env={**os.environ, "HF_HUB_OFFLINE": "1"},
        )
        return json.loads((deck / "preview" / "timeline.json").read_text())

    first = preview()
    assert first["cache"] == {"hits": 0, "misses": 2}
    script = deck / "script.md"
    script.write_text(script.read_text().replace("pause 1s", "pause 2s"))
    paused = preview("--cache-only")
    assert paused["cache"] == {"hits": 2, "misses": 0}
    assert paused["audio"]["seconds"] == first["audio"]["seconds"] + 1
    script.write_text(script.read_text().replace("The value", "The new value"))
    edited = preview()
    assert edited["cache"] == {"hits": 1, "misses": 1}
    assert (
        edited["passages"][0]["events"][0]["cache_key"]
        == first["passages"][0]["events"][0]["cache_key"]
    )
    print("Incremental preview passed with cold, pause-only and single-edit renders.")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        deck = Path(tmp)
        (deck / "slides.md").write_text("# Demo\n---\n# Reveal\n---\n# Unfinished\n")
        (deck / "script.md").write_text(
            "## @demo..reveal\nWe sample at 500 Hz. @(->) @(pause 1s) The value is 0.71.\n"
        )
        subprocess.run(
            [
                "uv",
                "run",
                "--offline",
                str(SPEECH / "audition.py"),
                "@demo..reveal",
                "--pronunciation",
                str(SPEECH / "pronunciation.toml"),
                "--repeat",
                "--output",
                "out",
            ],
            cwd=deck,
            check=True,
            env={**os.environ, "HF_HUB_OFFLINE": "1"},
        )
        output = deck / "out"
        report = json.loads((output / "report.json").read_text())
        takes = report["clips"][0]["takes"]
        assert [t["voice"] for t in takes] == ["af_heart", "am_michael"]
        for take in takes:
            a, advance, pause, b = take["events"]
            assert a["expanded"] == "We sample at five hundred hertz."
            assert b["expanded"] == "The value is zero point seven one."
            assert advance["start_frame"] == advance["end_frame"] == pause["start_frame"]
            assert pause["end_frame"] - pause["start_frame"] == 24_000
            assert take["repeat_seconds"] > 1
            with wave.open(str(output / take["file"])) as wav:
                frames = wav.getnframes()
                assert wav.getparams()[:3] == (1, 2, 24_000)
                assert frames == b["end_frame"] == round(take["seconds"] * 24_000)
                assert any(wav.readframes(a["end_frame"]))
                assert wav.readframes(24_000) == bytes(48_000)
                assert any(wav.readframes(frames))
        check_incremental(deck)
        print("Kokoro passed on", report["device"], "with two voices and a one-second pause.")


if __name__ == "__main__":
    main()
