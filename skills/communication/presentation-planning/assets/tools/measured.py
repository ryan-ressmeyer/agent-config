# /// script
# requires-python = ">=3.11"
# ///
"""Attach measured speech to the timing report without importing an audio engine."""

import hashlib
import json
import wave
from pathlib import Path

SCHEMA = "kokoro-preview-v1"
AUDIO_FILE = "narration.wav"


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _summary(rows, budget, rate):
    totals = {"speech": 0, "pause": 0, "wait-for-video": 0}
    complete = True
    for row in rows:
        if row["start_frame"] is None:
            complete = False
            continue
        for event in row["events"]:
            if event["kind"] in totals:
                totals[event["kind"]] += event["end_frame"] - event["start_frame"]
    subtotal = sum(totals.values()) / rate
    return {
        "words": sum(r["word_count"] for r in rows if r["start_frame"] is not None),
        "seconds": subtotal if complete else None,
        "subtotal_seconds": subtotal,
        "speech_seconds": totals["speech"] / rate,
        "pause_seconds": totals["pause"] / rate,
        "video_wait_seconds": totals["wait-for-video"] / rate,
        "delta_seconds": subtotal - budget if complete and budget is not None else None,
    }


def summarize_audio(data, audio):
    """Recompute all totals in sample frames, independently of script estimates and budgets."""
    rate = audio["sample_rate"]
    rows = data["passages"]
    data["audio"] = audio | _summary(rows, data["budget_seconds"], rate)
    for section in data["sections"].values():
        selected = [r for r in rows if r["slide_ids"][0] in section["slide_ids"]]
        section["audio"] = _summary(selected, section["budget_seconds"], rate)


def _signature(row):
    # Ignore layout, line numbers and pace estimates. Keep the actual words and cue semantics.
    return (
        tuple(row["slide_ids"]),
        row["status"],
        [
            (e["slide_id"], e["kind"], e["text"], e.get("action"), e.get("video_seconds"))
            for e in row["events"]
        ],
    )


def _verify_file(path, audio, rows):
    if audio["file"] != AUDIO_FILE or audio["sample_rate"] != 24000:
        raise ValueError("unsupported preview audio format")
    wav = path.with_name(AUDIO_FILE)
    if digest(wav) != audio["sha256"]:
        raise ValueError("preview WAV has changed, rerun preview.py")
    cursor = 0
    for row in rows:
        if row["gaps"]:
            if row["start_frame"] is not None or row["end_frame"] is not None:
                raise ValueError("invalid preview gap")
            continue
        if row["start_frame"] != cursor:
            raise ValueError("noncontiguous passage in timeline")
        for event in row["events"]:
            count = event["end_frame"] - cursor
            kind = event["kind"]
            if (
                event["start_frame"] != cursor
                or type(count) is not int
                or count < 0
                or event["audio_seconds"] != count / audio["sample_rate"]
                or (kind == "speech" and count == 0)
                or (kind in ("play", "advance") and count != 0)
                or (kind == "pause" and count != round(event["seconds"] * audio["sample_rate"]))
            ):
                raise ValueError("invalid event timing in preview")
            cursor = event["end_frame"]
        if (
            row["end_frame"] != cursor
            or row["audio_seconds"] != (cursor - row["start_frame"]) / audio["sample_rate"]
        ):
            raise ValueError("invalid passage end in timeline")
    try:
        with wave.open(str(wav), "rb") as file:
            if file.getparams()[:4] != (1, 2, audio["sample_rate"], cursor):
                raise ValueError("preview WAV does not match the timeline")
    except (wave.Error, EOFError) as exc:
        raise ValueError("invalid preview WAV") from exc


def read_preview(data: dict, path: Path):
    """Validate a saved render, then read the requested contiguous range within it."""
    saved = json.loads(path.read_text())
    if not isinstance(saved, dict) or saved.get("schema") != SCHEMA:
        raise ValueError("expected a Kokoro preview timeline.json")
    try:
        _attach(data, path, saved)
    except (TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ValueError("invalid preview timeline, rerun preview.py") from exc


def _attach(data, path, saved):
    audio, passages = saved["audio"], saved["passages"]
    _verify_file(path, audio, passages)
    rules = audio.get("pronunciation")
    if rules and (
        not Path(rules["path"]).is_file() or digest(Path(rules["path"])) != rules["sha256"]
    ):
        raise ValueError("stale pronunciation dictionary, rerun preview.py")
    rows = data["passages"]
    start = next(
        (i for i, r in enumerate(passages) if r["slide_ids"][0] == rows[0]["slide_ids"][0]), None
    )
    if start is None or start + len(rows) > len(passages):
        raise ValueError("audio does not cover the requested range")
    for row, old in zip(rows, passages[start:]):
        if _signature(row) != _signature(old):
            raise ValueError(f"stale audio near @{row['slide_ids'][0]}, rerun preview.py")
        for key in ("start_frame", "end_frame", "audio_seconds"):
            row[key] = old[key]
        if not row["gaps"]:
            for event, recorded in zip(row["events"], old["events"], strict=True):
                for key in ("start_frame", "end_frame", "audio_seconds", "expanded", "cache_key"):
                    if key in recorded:
                        event[key] = recorded[key]
    summarize_audio(data, audio)
