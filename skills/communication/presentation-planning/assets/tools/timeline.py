# /// script
# requires-python = ">=3.11"
# ///
"""Resolve presenter actions against slide content and time a single passage."""

from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from parser import COMMENT_RE, Slide
from performance import Passage, count_words


@dataclass
class Movie:
    src: str
    manual: bool
    loop: bool


class Visuals(HTMLParser):
    """Inspect the local Marp conventions without building HTML or running JS."""

    def __init__(self, slide: Slide):
        super().__init__()
        self.movies: list[Movie] = []
        body = COMMENT_RE.sub("", "\n".join(slide.body_lines))
        self.feed(body)
        self.close()
        # Marp's incremental unordered and ordered lists.
        self.fragments = len(re.findall(r"^[ \t]*(?:\*|\d+\))[ \t]+\S", body, re.MULTILINE))

    def handle_starttag(self, tag, attrs):
        if tag == "video":
            attrs = dict(attrs)
            if "data-play-then-advance" in attrs or "data-play-from-start" in attrs:
                self.movies.append(
                    Movie(
                        attrs.get("src") or "", "data-play-then-advance" in attrs, "loop" in attrs
                    )
                )


def movie_seconds(movie: Movie, root: Path) -> float:
    """Probe only an explicit local wait. A loop has no natural end."""
    if movie.loop:
        raise ValueError("looping movie needs an explicit @(pause ...s)")
    url = urlsplit(movie.src)
    if url.scheme or url.netloc or not url.path:
        raise ValueError("need a local video src")
    path = root / unquote(url.path)
    if not path.is_file():
        raise ValueError("video file missing")
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(path.resolve()),
            ],
            check=True,
            text=True,
            capture_output=True,
            timeout=10,
        )
        duration = float(json.loads(result.stdout)["format"]["duration"])
        if math.isfinite(duration) and duration > 0:
            return duration
    except FileNotFoundError as exc:
        raise ValueError("ffprobe unavailable") from exc
    except (subprocess.SubprocessError, ValueError, KeyError, TypeError, OSError):
        pass
    raise ValueError("ffprobe could not determine duration")


def time_passage(
    passage: Passage, visuals: dict[str, Visuals], root: Path, wpm: float | None
) -> dict:
    """Count only silence additional to speech. Preserve unresolved playback separately."""
    row = asdict(passage)
    events, gaps = row["events"], list(passage.gaps)
    ids = passage.slide_ids
    issues = []
    waits = 0.0
    index = 0
    fragment = 0
    since_play = 0.0
    unknown_overlap = False
    current = visuals[ids[0]]
    movie = next((v for v in current.movies if not v.manual), None)

    def finish_slide():
        if fragment < current.fragments:
            issues.append(f"@{ids[index]}: {current.fragments - fragment} uncued fragment(s)")
        if any(v.manual for v in current.movies) and not (movie and movie.manual):
            issues.append(f"@{ids[index]}: missing @(play)")

    for n, event in enumerate(events):
        event["slide_id"] = ids[index]
        kind = event["kind"]
        if kind == "speech":
            words = count_words(event["text"])
            if wpm:
                event["seconds"] = 60 * words / wpm
                since_play += event["seconds"]
            elif words:
                unknown_overlap = True
        elif kind == "pause":
            waits += event["seconds"]
            since_play += event["seconds"]
        elif kind == "wait-for-video":
            try:
                if movie is None or len(current.movies) != 1:
                    raise ValueError("wait needs one active video")
                duration = movie_seconds(movie, root)
                event["video_seconds"] = duration
                if not unknown_overlap:
                    extra = max(0, duration - since_play)
                    event["seconds"] = extra
                    waits += extra
                    since_play += extra
            except ValueError as exc:
                gaps.append(f"@{ids[index]} ({movie.src if movie else 'video'}): {exc}")
        elif kind in ("play", "advance"):
            pending = [v for v in current.movies if v.manual and v is not movie]
            if pending or kind == "play":
                event["action"] = "play"
                if len(pending) != 1 or len(current.movies) != 1:
                    issues.append(f"@{ids[index]}: expected one pending video at {event['text']}")
                else:
                    movie = pending[0]
                    since_play, unknown_overlap = 0.0, False
            elif fragment < current.fragments:
                event["action"] = "fragment"
                fragment += 1
            else:
                # A final advance leaving a passage is valid in older decks.
                event["action"] = "next-slide"
                if index + 1 < len(ids):
                    finish_slide()
                    index += 1
                    current = visuals[ids[index]]
                    fragment = 0
                    movie = next((v for v in current.movies if not v.manual), None)
                    since_play, unknown_overlap = 0.0, False
                elif any(e["kind"] != "speech" or count_words(e["text"]) for e in events[n + 1 :]):
                    issues.append(f"@{ids[index]}: advance leaves the passage before its end")
    finish_slide()
    if index + 1 < len(ids):
        issues.append(
            f"@{ids[index]}: missing advances to " + ", ".join("@" + s for s in ids[index + 1 :])
        )
    if gaps and row["status"] == "complete":
        row["status"] = "incomplete"
    seconds = None
    if not gaps and (wpm or not passage.word_count):
        seconds = waits + (60 * passage.word_count / wpm if passage.word_count else 0)
    row.update(
        gaps=gaps, playback_issues=issues, known_wait_seconds=waits, estimate_seconds=seconds
    )
    return row
