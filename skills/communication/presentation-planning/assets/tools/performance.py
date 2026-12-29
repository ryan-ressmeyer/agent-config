# /// script
# requires-python = ">=3.11"
# ///
"""Extract spoken passages and delivery cues from Marp authoring sources."""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import isfinite
from typing import Literal

from parser import (
    Comment,
    ScriptBlock,
    ScriptDoc,
    Slide,
    SlidesDoc,
    parse_script,
    parse_slides,
    route_blocks,
)

EventKind = Literal["speech", "advance", "play", "pause", "wait-for-video"]
PassageStatus = Literal["complete", "incomplete", "missing"]

_CUES: dict[str, EventKind] = {
    "->": "advance",
    "advance": "advance",
    "→": "advance",
    "play": "play",
    "wait for video": "wait-for-video",
}
_PAUSE = r"pause ((?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))s"
_STAGE_ACTION = r"(?:(?:take (?:a )?)?deep breath|(?:sip|drink) (?:some )?water|breathe)"
_LEGACY_REVIEW = (
    r"(?:"
    + _STAGE_ACTION
    + r"(?:\s*[,;]\s*(?:then )?"
    + _STAGE_ACTION
    + r")*|pause(?: briefly)?|stage direction:[^)]+)"
)
_EXPLICIT_START = re.compile(r"@[^\S\n]*\(")
_ALL_CUE_STARTS = re.compile(
    _EXPLICIT_START.pattern
    + r"|\((?:advance|→|play|"
    + _PAUSE
    + r"|wait for video|(?i:"
    + _LEGACY_REVIEW
    + r"))\)"
)
_CUE_HELP = "Use @(advance), @(->), @(→), @(play), @(pause 8s), or @(wait for video)."

_SECTION = re.compile(r"^(SPEAKER NOTES|TRANSITION IN|TRANSITION OUT)(?:\s*:\s*(.*)|\s*)$")
_METADATA = re.compile(
    r"^(?:TIME|SOURCE|FIGURE(?: NOTE)?|BUILD|LAYOUT|NOTES?|AUTHOR(?: NOTES?)?)\s*:",
    re.IGNORECASE,
)
_DIRECTION = re.compile(r"^(?:STAGE\s+)?(?:DIRECTIONS?|CUES?)\s*:\s*", re.IGNORECASE)
_OUTLINE = re.compile(r"^(?:[-+*•]|[0-9]+[.)])\s+")
_WAIT = re.compile(
    r"\b(?:pause|wait|in silence|silently|give (?:everyone|the audience) .+? "
    r"(?:seconds?|minutes?|moments?)|let .*?(?:pass|play|finish))\b",
    re.IGNORECASE,
)
_TODO = re.compile(r"^TODO(?:\s*:|\s|$)", re.IGNORECASE)
_INLINE_TODO = re.compile(r"\[\s*TODO\b[^\]]*\]|\{\{\s*TODO\b[^}]*\}\}", re.IGNORECASE)
_COMMENTS = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)
_MARKDOWN_LINK = re.compile(r"(!?)\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)")
_EMPHASIS = (
    re.compile(r"(\*{1,3})(?=\S)(.+?)(?<=\S)\1"),
    re.compile(r"(?<!\w)(_{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)"),
)


@dataclass(frozen=True)
class SourceLocation:
    path: str
    line: int

    def __str__(self) -> str:
        return f"{self.path}:{self.line}"


@dataclass(frozen=True)
class Event:
    kind: EventKind
    text: str
    seconds: float | None
    source: SourceLocation


@dataclass(frozen=True)
class Passage:
    slide_ids: tuple[str, ...]
    source: SourceLocation
    events: tuple[Event, ...]
    word_count: int
    status: PassageStatus
    gaps: tuple[str, ...]


@dataclass(frozen=True)
class Performance:
    slides: SlidesDoc
    slide_ids: tuple[str, ...]
    passages: tuple[Passage, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _Issue:
    kind: str
    message: str


@dataclass(frozen=True)
class _Notes:
    events: tuple[Event, ...] = ()
    issues: tuple[_Issue, ...] = ()

    @property
    def todo_only(self) -> bool:
        return (
            not self.events
            and bool(self.issues)
            and all(issue.kind == "todo" for issue in self.issues)
        )


@dataclass(frozen=True)
class NoteRoutes:
    blocks: dict[str, ScriptBlock]
    inline: dict[str, tuple[Comment, ...]]
    draft_gaps: dict[str, str]
    warnings: tuple[str, ...]


def count_words(text: str) -> int:
    """Count whitespace-separated speech tokens with at least one alphanumeric."""
    return sum(any(character.isalnum() for character in token) for token in text.split())


def visual_wait_warnings(slide: Slide, path: str) -> list[str]:
    """A visual note may describe a pause in the data or a hold by the speaker."""
    warnings = []
    for comment in slide.comments:
        for offset, line in enumerate(comment.raw.splitlines()):
            if re.match(r"^\s*(?:@\s+)?(?:FIGURE|BUILD):", line) and _WAIT.search(line):
                source = SourceLocation(path, slide.start_line + comment.line_offset + offset)
                warnings.append(
                    f"{source} (@{slide.id}): possible wait in visual guidance. "
                    "Only explicit pauses and video waits contribute to timing."
                )
    return warnings


def _plain_line(text: str) -> str:
    text = _MARKDOWN_LINK.sub(lambda match: "" if match[1] else match[2], text)
    for emphasis in _EMPHASIS:
        text = emphasis.sub(r"\2", text)
    return text.strip()


def _cue_end(text: str, opener: int) -> int:
    depth = 0
    for index in range(opener, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if not depth:
                return index + 1
    return len(text)


def _line_events(text: str, source: SourceLocation, *, spoken: bool, legacy_cues: bool) -> _Notes:
    events: list[Event] = []
    issues: list[_Issue] = []
    last_end = 0
    starts = _ALL_CUE_STARTS if legacy_cues else _EXPLICIT_START

    def add_speech(fragment: str) -> None:
        if spoken and count_words(fragment):
            events.append(Event("speech", fragment.strip(), None, source))

    while match := starts.search(text, last_end):
        add_speech(text[last_end : match.start()])
        explicit = match[0].startswith("@")
        opener = match.start() + match[0].index("(")
        end = _cue_end(text, opener) if explicit else match.end()
        raw = text[match.start() : end]
        cue = text[opener + 1 : end - 1]
        last_end = end
        if explicit and (not raw.startswith("@(") or not raw.endswith(")")):
            issues.append(_Issue("cue", f"{source}: malformed cue {raw!r}. {_CUE_HELP}"))
            continue
        if not explicit and re.fullmatch(_LEGACY_REVIEW, cue, re.IGNORECASE):
            issues.append(_Issue("cue", f"{source}: review the timing of legacy cue {raw!r}."))
            continue
        if cue in _CUES:
            events.append(Event(_CUES[cue], raw, None, source))
            continue
        pause = re.fullmatch(_PAUSE, cue)
        if pause and isfinite(seconds := float(pause[1])):
            events.append(Event("pause", raw, seconds, source))
        else:
            issues.append(_Issue("cue", f"{source}: unrecognized cue {raw!r}. {_CUE_HELP}"))

    add_speech(text[last_end:])
    return _Notes(tuple(events), tuple(issues))


def _extract(
    chunks: list[tuple[str, SourceLocation]], *, legacy_cues: bool, inline: bool = False
) -> _Notes:
    events: dict[str, list[Event]] = {
        "TRANSITION IN": [],
        "SPEAKER NOTES": [],
        "TRANSITION OUT": [],
    }
    issues: list[_Issue] = []
    for text, location in chunks:
        # Keep the newlines so a stripped comment cannot shift a diagnostic.
        text = _COMMENTS.sub(lambda match: "\n" * match[0].count("\n") or " ", text)
        section = "SPEAKER NOTES"
        paragraph = "prose"
        fence: str | None = None
        found_speaker_label = not inline
        for offset, raw in enumerate(text.splitlines()):
            source = SourceLocation(location.path, location.line + offset)
            line = _plain_line(raw)
            marker = re.match(r"^`{3,}|^~{3,}", line)
            if fence:
                if marker and marker[0].startswith(fence):
                    fence = None
                continue
            if marker:
                fence = marker[0]
                continue
            if not line:
                paragraph = "prose"
                continue
            label = _SECTION.fullmatch(line)
            if label:
                found_speaker_label = True
                section = label[1]
                paragraph = "prose"
                line = label[2] or ""
            if not found_speaker_label:
                continue
            if _METADATA.match(line):
                paragraph = "metadata"
                continue
            if _TODO.match(line):
                issues.append(_Issue("todo", f"{source}: unfinished TODO paragraph."))
                paragraph = "metadata"
                continue
            if re.match(r"^#{1,6}\s", line):
                continue
            direction = _DIRECTION.match(line)
            bullet = _OUTLINE.match(line)
            if direction:
                paragraph = "direction"
                line = line[direction.end() :]
            elif bullet:
                paragraph = "outline"
                line = line[bullet.end() :]
                issues.append(
                    _Issue(
                        "outline",
                        f"{source}: outline bullet needs spoken wording or a direction label.",
                    )
                )
            elif paragraph == "metadata":
                continue

            if _INLINE_TODO.search(line):
                issues.append(_Issue("todo", f"{source}: unfinished inline TODO."))
                line = _INLINE_TODO.sub(" ", line)
            if tail := re.search(r"\bTODO\s*:", line):
                issues.append(_Issue("todo", f"{source}: unfinished inline TODO."))
                line = line[: tail.start()]
            extracted = _line_events(
                line, source, spoken=paragraph == "prose", legacy_cues=legacy_cues
            )
            events[section].extend(extracted.events)
            issues.extend(extracted.issues)
            if (
                paragraph in ("direction", "outline")
                and _WAIT.search(line)
                and not any(event.kind in ("pause", "wait-for-video") for event in extracted.events)
            ):
                issues.append(
                    _Issue(
                        "wait",
                        f"{source}: ambiguous wait. Add an explicit pause or video wait cue.",
                    )
                )

    ordered = tuple(event for section in events.values() for event in section)
    if ordered and not issues and all(e.kind in ("play", "advance") for e in ordered):
        issues.append(
            _Issue("wait", f"{ordered[0].source}: add speech or specify a silent interval.")
        )
    return _Notes(ordered, tuple(issues))


def _script_notes(block: ScriptBlock, path: str, legacy_cues: bool) -> _Notes:
    text = block.raw_body if block.raw_body is not None else block.body
    return _extract([(text, SourceLocation(path, block.header_line + 1))], legacy_cues=legacy_cues)


def _inline_comments(slide: Slide) -> tuple[Comment, ...]:
    return tuple(
        comment
        for comment in slide.comments
        if comment.kind == "other"
        and any(_SECTION.fullmatch(_plain_line(line)) for line in comment.raw.splitlines())
    )


def note_routes(
    slides: SlidesDoc,
    script: ScriptDoc,
    *,
    mixed_notes: bool,
    script_source: str = "script.md",
) -> NoteRoutes:
    """Use the same source policy for timing and opt-in mixed compilation."""
    inline = {slide.id: _inline_comments(slide) for slide in slides.slides}
    inline = {slide_id: comments for slide_id, comments in inline.items() if comments}
    if not script.blocks:
        return NoteRoutes({}, inline, {}, ())

    blocks, _ = route_blocks(slides, script)
    if not mixed_notes:
        warnings = tuple(
            f"slide {slide_id!r}: inline notes suppressed by routed script.md; "
            "compile and time with --mixed-notes to enable fallback"
            for slide_id in inline
        )
        return NoteRoutes(blocks, {}, {}, warnings)

    # Preserve possible Marp notes during migration even when their wording is
    # too ambiguous for automatic speech extraction.
    commented = {s.id for s in slides.slides if any(c.kind == "other" for c in s.comments)}
    conflicting_blocks = {
        blocks[slide_id].header_line: blocks[slide_id]
        for slide_id in commented
        if slide_id in blocks
    }
    draft_states = {
        line: _script_notes(block, script_source, legacy_cues=False)
        for line, block in conflicting_blocks.items()
    }
    active_blocks: dict[str, ScriptBlock] = {}
    draft_gaps: dict[str, str] = {}
    mixed_warnings: list[str] = []
    for slide in slides.slides:
        block = blocks.get(slide.id)
        if block is None:
            continue
        draft = draft_states.get(block.header_line)
        if draft is None or (draft.events and not draft.issues):
            active_blocks[slide.id] = block
            if slide.id in inline:
                mixed_warnings.append(
                    f"slide {slide.id!r}: note conflict; using the complete script block"
                )
            continue
        source = SourceLocation(script_source, block.header_line)
        if draft.todo_only and slide.id in inline:
            mixed_warnings.append(
                f"slide {slide.id!r}: kept inline notes over a TODO scaffold at {source}"
            )
        else:
            detail = (
                "kept inline comments" if slide.id in commented else "no inline notes available"
            )
            message = f"{source}: unfinished script conflicts with mixed notes for slide {slide.id!r}; {detail}"
            draft_gaps[slide.id] = message
            mixed_warnings.append(message)

    return NoteRoutes(active_blocks, inline, draft_gaps, tuple(mixed_warnings))


def _passage(
    slide_ids: tuple[str, ...], source: SourceLocation, notes: _Notes, extra_gap: str | None = None
) -> Passage:
    gaps = tuple(issue.message for issue in notes.issues)
    if extra_gap:
        gaps += (extra_gap,)
    words = sum(count_words(event.text) for event in notes.events if event.kind == "speech")
    if gaps:
        status: PassageStatus = "incomplete"
    elif notes.events:
        status = "complete"
    else:
        status = "missing"
        gaps = (f"{source}: no spoken passage or delivery cues.",)
    return Passage(slide_ids, source, notes.events, words, status, gaps)


def parse_performance(
    slides_text: str,
    script_text: str = "",
    *,
    legacy_cues: bool = False,
    mixed_notes: bool = False,
    slides_source: str = "slides.md",
    script_source: str = "script.md",
) -> Performance:
    """Return original passages once in deck order, including unresolved slides."""
    slides, slide_warnings = parse_slides(slides_text)
    script, script_warnings = parse_script(script_text)
    routes = note_routes(slides, script, mixed_notes=mixed_notes, script_source=script_source)
    block_ids: dict[int, list[str]] = {}
    for slide in slides.slides:
        block = routes.blocks.get(slide.id)
        if block is not None:
            block_ids.setdefault(block.header_line, []).append(slide.id)

    passages: list[Passage] = []
    for slide in slides.slides:
        block = routes.blocks.get(slide.id)
        if block is not None:
            ids = block_ids[block.header_line]
            if slide.id == ids[0]:
                source = SourceLocation(script_source, block.header_line)
                notes = _script_notes(block, script_source, legacy_cues)
                passages.append(_passage(tuple(ids), source, notes))
            continue
        chunks = [
            (comment.raw, SourceLocation(slides_source, slide.start_line + comment.line_offset))
            for comment in routes.inline.get(slide.id, ())
        ]
        source = chunks[0][1] if chunks else SourceLocation(slides_source, slide.start_line)
        notes = _extract(chunks, legacy_cues=legacy_cues, inline=True)
        passages.append(_passage((slide.id,), source, notes, routes.draft_gaps.get(slide.id)))
    return Performance(
        slides,
        tuple(slide.id for slide in slides.slides),
        tuple(passages),
        (*slide_warnings, *script_warnings, *routes.warnings),
    )
