# /// script
# requires-python = ">=3.11"
# ///
"""Prepare selected passages and assemble their audition audio."""

import re
import sys
import tomllib
from argparse import Namespace
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "assets" / "tools"))
from timing import report

SAMPLE_RATE = 24_000
SAMPLE_WIDTH = 2
_MAX_SILENCE_SECONDS = 600
_EXPLICIT_CUE = re.compile(r"@\s*\(")


def _validate_replacements(replacements: dict[str, str]) -> None:
    if not isinstance(replacements, dict):
        raise TypeError("[replacements] must be a table")
    for term, spoken in replacements.items():
        if not isinstance(term, str) or not term or term != term.strip():
            raise ValueError(f"replacement term {term!r} must be nonempty with no outer whitespace")
        if not isinstance(spoken, str) or not any(char.isalnum() for char in spoken):
            raise ValueError(f"replacement for {term!r} must be a nonblank speech string")
        if _EXPLICIT_CUE.search(spoken):
            raise ValueError(f"replacement for {term!r} contains a cue")


def load_replacements(path: Path | None) -> dict[str, str]:
    """Load an optional TOML pronunciation dictionary."""
    if path is None:
        return {}
    with path.open("rb") as file:
        settings = tomllib.load(file)
    if extra := settings.keys() - {"replacements"}:
        raise ValueError(f"{path}: unknown pronunciation settings {', '.join(sorted(extra))}")
    replacements = settings.get("replacements", {})
    _validate_replacements(replacements)
    return replacements


def expand(text: str, replacements: dict[str, str]) -> str:
    """Replace literal whole terms in one case-sensitive pass."""
    _validate_replacements(replacements)
    if replacements:
        alternatives = []
        for term in sorted(replacements, key=len, reverse=True):
            # Keep signs, decimal points and grouped digits attached to their numbers.
            before = r"(?<![.\w+−-])(?<!\d,)" if term[0].isdigit() else r"(?<!\w)"
            after = r"(?!\w|[.,]\d)" if term[-1].isdigit() else r"(?!\w)"
            alternatives.append(before + re.escape(term) + after)
        text = re.sub("|".join(alternatives), lambda match: replacements[match[0]], text)
    if _EXPLICIT_CUE.search(text):
        raise ValueError("expanded speech contains a cue")
    return text


def prepare(
    slides: Path,
    selector: str,
    replacements: dict[str, str],
    *,
    legacy_cues: bool = False,
    mixed_notes: bool = False,
    script: Path | None = None,
) -> dict:
    """Select complete passages and expand only their speech events."""
    if not isinstance(selector, str) or not selector:
        raise ValueError("an explicit selector (@id or @first..last) is required")
    data = report(
        Namespace(
            slides=slides,
            selector=selector,
            script=script,
            legacy_cues=legacy_cues,
            mixed_notes=mixed_notes,
            section=None,
            config=None,
            wpm=None,
            budget_seconds=None,
        )
    )
    events = [event for passage in data["passages"] for event in passage["events"]]
    for event in events:
        if event["kind"] == "wait-for-video":
            source = event["source"]
            raise ValueError(
                f"{source['path']}:{source['line']}: "
                f"video wait cue {event['text']} is unsupported for audio auditions"
            )
    if data["incomplete"]:
        details = [gap for passage in data["passages"] for gap in passage["gaps"]]
        raise ValueError(f"incomplete selection {selector}: " + "\n".join(details))
    if not data["words"]:
        raise ValueError(f"selection {selector} contains no speech")
    for event in events:
        if event["kind"] != "pause":
            event.pop("seconds", None)
        if event["kind"] == "speech":
            event["expanded"] = expand(event["text"], replacements)
    return {
        "selector": selector,
        "words": data["words"],
        "warnings": data["warnings"] + data["playback_issues"],
        "events": events,
    }


def _pause_frames(events: list[dict]) -> dict[int, int]:
    pauses = {}
    total = 0
    for index, event in enumerate(events):
        if event["kind"] != "pause":
            continue
        seconds = event.get("seconds")
        if type(seconds) not in (int, float) or not 0 <= seconds <= _MAX_SILENCE_SECONDS:
            raise ValueError(f"pause duration must be between 0 and {_MAX_SILENCE_SECONDS}s")
        frames = round(seconds * SAMPLE_RATE)
        total += frames
        if total > _MAX_SILENCE_SECONDS * SAMPLE_RATE:
            raise ValueError(f"total silence exceeds {_MAX_SILENCE_SECONDS}s")
        pauses[index] = frames
    return pauses


def render(prepared: dict, synthesize: Callable[[str], bytes]) -> tuple[bytes, list[dict]]:
    """Join mono PCM16LE at 24 kHz and record half-open event frame ranges."""
    events = deepcopy(prepared["events"])
    pauses = _pause_frames(events)
    chunks = []
    frame = 0
    active_slide = None
    video_start = 0
    for index, event in enumerate(events):
        kind = event["kind"]
        if event.get("slide_id") != active_slide or event.get("action") == "play":
            active_slide = event.get("slide_id")
            video_start = frame
        if kind == "speech":
            try:
                pcm = synthesize(event["expanded"])
            except ValueError as exc:
                source = event["source"]
                location = f"{source['path']}:{source['line']} @{event['slide_id']}"
                raise ValueError(f"{location}: {exc}") from exc
            if not isinstance(pcm, bytes) or not pcm or len(pcm) % SAMPLE_WIDTH:
                raise ValueError("synthesis must return nonempty 16-bit PCM frames")
        elif kind == "pause":
            pcm = bytes(pauses[index] * SAMPLE_WIDTH)
        elif kind == "wait-for-video" and "video_seconds" in event:
            # Phase 1 resolved the active movie. Recompute overlap from actual speech samples.
            remaining = max(0, video_start + round(event["video_seconds"] * SAMPLE_RATE) - frame)
            if remaining > SAMPLE_RATE * _MAX_SILENCE_SECONDS:
                raise ValueError("remaining video silence exceeds the ten-minute limit")
            pcm = bytes(remaining * SAMPLE_WIDTH)
        elif kind in ("advance", "play"):
            pcm = b""
        else:
            raise ValueError(f"unsupported audio event {kind!r}")
        event["start_frame"] = frame
        frame += len(pcm) // SAMPLE_WIDTH
        event["end_frame"] = frame
        chunks.append(pcm)
    return b"".join(chunks), events
