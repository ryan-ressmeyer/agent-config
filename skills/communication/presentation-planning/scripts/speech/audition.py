#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "kokoro==0.9.4", "misaki[en]==0.9.4", "torch==2.9.1", "transformers==4.57.6",
#   "spacy>=3.8,<3.9",
#   "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
# ]
# ///
"""Audition selected script passages locally with Kokoro. Write a new private directory."""

import argparse
import json
import re
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kokoro_engine import REPO, REVISION, Kokoro
from passages import SAMPLE_RATE, SAMPLE_WIDTH, load_replacements, prepare, render

DEFAULT_VOICES = ["af_heart", "am_michael"]


def measure(clip, voice, engine):
    start = perf_counter()
    pcm, events = render(clip, lambda text: engine(voice, text))
    elapsed = perf_counter() - start
    speech = sum(e["end_frame"] - e["start_frame"] for e in events if e["kind"] == "speech")
    return pcm, {
        "voice": voice,
        "events": events,
        "seconds": len(pcm) / (SAMPLE_WIDTH * SAMPLE_RATE),
        "speech_seconds": speech / SAMPLE_RATE,
        "render_seconds": elapsed,
        "seconds_per_speech_minute": elapsed * 60 * SAMPLE_RATE / speech,
    }


def write_bundle(folder, clips, voices, engine, repeat):
    for i, clip in enumerate(clips):
        takes = []
        for j, voice in enumerate(voices):
            print(f"{i + 1}/{len(clips)}  {clip['selector']}  {voice}", flush=True)
            pcm, take = measure(clip, voice, engine)
            if repeat and i == 0:
                _, rerun = measure(clip, voice, engine)
                take.update(
                    repeat_seconds=rerun["seconds"], repeat_render_seconds=rerun["render_seconds"]
                )
            take["file"] = f"{i + 1:02d}-{j + 1}.wav"
            with wave.open(str(folder / take["file"]), "wb") as audio:
                audio.setparams((1, SAMPLE_WIDTH, SAMPLE_RATE, 0, "NONE", "not compressed"))
                audio.writeframes(pcm)
            takes.append(take)
            print(f"  {take['seconds']:.3f}s audio in {take['render_seconds']:.3f}s", flush=True)
        yield {k: v for k, v in clip.items() if k != "events"} | {"takes": takes}


def audition(
    clips,
    output,
    *,
    voices=DEFAULT_VOICES,
    device=None,
    speed=1.0,
    repeat=False,
    engine_factory=Kokoro,
):
    if output.exists():
        raise ValueError(f"Choose a new output directory. {output} already exists.")
    if not 0.5 <= speed <= 2:
        raise ValueError("speed must be between 0.5 and 2")
    if len(set(voices)) != len(voices) or not all(re.fullmatch("a[fm]_[a-z]+", v) for v in voices):
        raise ValueError("Use distinct US English voice names, e.g. af_heart or am_michael")
    start = perf_counter()
    engine = engine_factory(voices, device, speed)
    report = {
        "model": REPO,
        "revision": REVISION,
        "speed": speed,
        "device": engine.device,
        "sample_rate": SAMPLE_RATE,
        "setup_seconds": perf_counter() - start,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        report["clips"] = list(write_bundle(folder, clips, voices, engine, repeat))
        report["peak_cuda_mib"] = engine.peak_mib()
        (folder / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        template = Path(__file__).with_name("listen.html").read_text()
        data = json.dumps(report, ensure_ascii=False).replace("<", r"\u003c")
        (folder / "index.html").write_text(template.replace("{{REPORT}}", data))
        folder.rename(output)
    print(output.resolve() / "index.html")
    return report


def main(argv=None, engine_factory=Kokoro):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selectors", nargs="+", help="one clip per @id or @first..last")
    parser.add_argument("--slides", type=Path, default=Path("slides.md"))
    parser.add_argument("--script", type=Path, help="default: script.md beside slides")
    parser.add_argument("--legacy-cues", action="store_true", help="historic bare cues only")
    parser.add_argument("--mixed-notes", action="store_true")
    parser.add_argument("--pronunciation", type=Path, help="optional [replacements] TOML file")
    parser.add_argument(
        "--output", type=Path, required=True, help="new directory for audio and review"
    )
    parser.add_argument(
        "--voice", action="append", help="repeat for comparison (default: af_heart, am_michael)"
    )
    parser.add_argument("--speed", type=float, default=1.0, help="Kokoro speed, default 1")
    parser.add_argument("--device", choices=["cuda", "cpu"], help="default: CUDA when available")
    parser.add_argument(
        "--repeat", action="store_true", help="time a second render of the first clip"
    )
    args = parser.parse_args(argv)
    try:
        replacements = load_replacements(args.pronunciation)
        clips = [
            prepare(
                args.slides,
                selector,
                replacements,
                legacy_cues=args.legacy_cues,
                mixed_notes=args.mixed_notes,
                script=args.script,
            )
            for selector in args.selectors
        ]
        for clip in clips:
            for warning in clip["warnings"]:
                print(f"Warning: {warning}", file=sys.stderr)
        audition(
            clips,
            args.output,
            voices=args.voice or DEFAULT_VOICES,
            device=args.device,
            speed=args.speed,
            repeat=args.repeat,
            engine_factory=engine_factory,
        )
    except (OSError, TypeError, ValueError, KeyError, OverflowError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
