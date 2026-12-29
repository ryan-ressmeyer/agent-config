#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "kokoro==0.9.4", "misaki[en]==0.9.4", "torch==2.9.1", "transformers==4.57.6",
#   "spacy>=3.8,<3.9",
#   "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
# ]
# ///
"""Build or update a private Kokoro narration, retaining unchanged speech across edits."""

import argparse
import fcntl
import json
import os
import re
import sys
import tomllib
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "assets" / "tools"))
import marp_preview
import timing
from audio_cache import AudioCache
from kokoro_engine import REPO, REVISION, Kokoro
from measured import AUDIO_FILE, SCHEMA, digest, summarize_audio
from passages import SAMPLE_RATE, SAMPLE_WIDTH, expand, load_replacements, render

DEFAULT_CACHE = (
    Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    / "presentation-planning"
    / "kokoro"
)
FILES = (AUDIO_FILE, "timeline.json", "index.html")


def settings(args):
    cfg = args.config or args.slides.with_name("presentation.toml")
    conf = tomllib.loads(cfg.read_text()) if cfg.is_file() else {}
    speech = timing.settings(conf.get("speech", {}), "speech", ("voice", "speed", "pronunciation"))
    voice = args.voice if args.voice is not None else speech.get("voice", "am_michael")
    speed = args.speed if args.speed is not None else speech.get("speed", 1.0)
    if not isinstance(voice, str) or not re.fullmatch("a[fm]_[a-z]+", voice):
        raise ValueError("use a US English Kokoro voice such as am_michael")
    if type(speed) not in (int, float) or not 0.5 <= speed <= 2:
        raise ValueError("speed must be between 0.5 and 2")
    path = args.pronunciation
    if path is None and "pronunciation" in speech:
        path = cfg.parent / speech["pronunciation"]
    profile = {
        "model": REPO,
        "revision": REVISION,
        "voice": voice,
        "speed": float(speed),
        "language": "a",
        "device": args.device or "auto",
        "engine": "kokoro-0.9.4-misaki-0.9.4",
        "adapter": digest(HERE / "kokoro_engine.py"),
    }
    return profile, path


def generate(data, folder, args, engine_factory):
    slides = marp_preview.render(args, data) if args.marp else None
    profile, dictionary = settings(args)
    rules = load_replacements(dictionary)
    audio = {
        "profile": profile,
        "file": AUDIO_FILE,
        "sample_rate": SAMPLE_RATE,
        "pronunciation": {"path": str(dictionary.absolute()), "sha256": digest(dictionary)}
        if dictionary
        else None,
    }
    cache = AudioCache(args.cache_dir, profile)
    data.update(schema=SCHEMA, title=args.title, cache={"hits": 0, "misses": 0})
    engine = None

    def synthesize(text):
        nonlocal engine
        voice = profile["voice"]
        if engine is None:
            engine = engine_factory([voice], args.device, profile["speed"])
        return engine(voice, text)

    def fetch(text):
        key, pcm, hit = cache.fetch(text, None if args.cache_only else synthesize)
        data["cache"]["hits" if hit else "misses"] += 1
        keys.append((key, hit))
        return pcm

    with wave.open(str(folder / AUDIO_FILE), "wb") as track:
        track.setparams((1, SAMPLE_WIDTH, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for row in data["passages"]:
            if row["gaps"]:
                row.update(start_frame=None, end_frame=None, audio_seconds=None)
                continue
            for event in row["events"]:
                if event["kind"] == "speech":
                    event["expanded"] = expand(event["text"], rules)
            keys = []
            pcm, events = render(row, fetch)
            offset = track.tell()
            track.writeframesraw(pcm)
            speech = iter(keys)
            for event in events:
                event["start_frame"] += offset
                event["end_frame"] += offset
                event["audio_seconds"] = (event["end_frame"] - event["start_frame"]) / SAMPLE_RATE
                if event["kind"] == "speech":
                    event["cache_key"], event["cached"] = next(speech)
            row.update(
                start_frame=offset,
                end_frame=track.tell(),
                events=events,
                audio_seconds=(track.tell() - offset) / SAMPLE_RATE,
            )
        if not track.tell():
            raise ValueError("no complete narration or timed pauses to preview")
    audio["sha256"] = digest(folder / AUDIO_FILE)
    summarize_audio(data, audio)
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
    (folder / "timeline.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    template = (HERE / "preview.html").read_text()
    assets = {
        "REPORT": payload.replace("<", r"\u003c"),
        "DECK": json.dumps(slides, ensure_ascii=False).replace("<", r"\u003c"),
        "PLAYBACK": (HERE / "playback.js").read_text() if slides else "",
    }
    page = re.sub(r"{{(REPORT|DECK|PLAYBACK)}}", lambda m: assets[m[1]], template)
    (folder / "index.html").write_text(page)


def validate_output(out):
    if not out.is_symlink() and (not out.exists() or (out.is_dir() and not any(out.iterdir()))):
        return
    if (
        not out.is_symlink()
        and out.is_dir()
        and all((out / name).is_file() and not (out / name).is_symlink() for name in FILES)
    ):
        saved = json.loads((out / "timeline.json").read_text())
        if isinstance(saved, dict) and saved.get("schema") == SCHEMA:
            return
    raise ValueError(f"choose a new output directory or an existing Kokoro preview: {out}")


def publish(folder, out, checksum):
    """Serialize updates. Roll back files already replaced if any later replacement fails."""
    for name in FILES:
        (folder / name).chmod(0o600)
    lock = os.open(out.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        validate_output(out)
        if not out.exists() or not any(out.iterdir()):
            folder.rename(out)
            return
        names = list(FILES)
        if digest(out / AUDIO_FILE) == checksum:
            names.remove(AUDIO_FILE)
        backups = []
        try:
            for name in names:
                target = out / name
                backup = folder / ("previous-" + name)
                os.link(target, backup)
                backups.append((backup, target))
                (folder / name).replace(target)
        except BaseException:
            for backup, target in reversed(backups):
                os.replace(backup, target)
            raise
    finally:
        os.close(lock)


def build(args, engine_factory):
    out = args.output
    validate_output(out)
    data = timing.report(args)
    if data["incomplete"] and not args.partial:
        gaps = [gap for row in data["passages"] for gap in row["gaps"]]
        raise ValueError(
            "incomplete selection. Choose complete passages or use --partial.\n" + "\n".join(gaps)
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    # Publish only after every passage, the timeline and the player have been written.
    with TemporaryDirectory(dir=out.parent) as staging:
        folder = Path(staging)
        generate(data, folder, args, engine_factory)
        publish(folder, out, data["audio"]["sha256"])
    return data


def main(argv=None, engine_factory=Kokoro):
    cli = argparse.ArgumentParser(description=__doc__)
    timing.add_arguments(cli)
    cli.add_argument(
        "--output", type=Path, required=True, help="private directory for this preview"
    )
    cli.add_argument("--title", default="Narration preview", help="heading in the local player")
    cli.add_argument(
        "--marp",
        action="store_true",
        help="synchronize slides and videos with narration using local Marp CLI",
    )
    cli.add_argument("--voice", help="US English Kokoro voice, default am_michael")
    cli.add_argument("--speed", type=float, help="Kokoro speed, default 1")
    cli.add_argument("--device", choices=("cpu", "cuda"), help="default CUDA if available")
    cli.add_argument("--pronunciation", type=Path, help="optional [replacements] TOML")
    cli.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    cli.add_argument(
        "--cache-only", action="store_true", help="fail on a cache miss without loading Kokoro"
    )
    cli.add_argument(
        "--partial",
        action="store_true",
        help="skip whole unfinished passages and leave the total unknown",
    )
    args = cli.parse_args(argv)
    try:
        data = build(args, engine_factory)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, allow_nan=False))
        else:
            timing.display(data)
            print(
                f"Reused {data['cache']['hits']} speech clips, generated {data['cache']['misses']}"
            )
            print(args.output.resolve() / "index.html")
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        OverflowError,
        RuntimeError,
        wave.Error,
    ) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
