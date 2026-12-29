#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Measure spoken passages in a Marp deck, optionally estimating time at a known pace."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parser import SELECTOR_RE, Selector
from performance import parse_performance, visual_wait_warnings
from timeline import Visuals, time_passage


def positive(value, label):
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be a finite positive number")
    return value


def select(slides, selector):
    match = SELECTOR_RE.fullmatch(selector) if isinstance(selector, str) else None
    if not match:
        raise ValueError(f"expected @id or @first..last, got {selector!r}")
    return set(Selector(*match.groups()).expand(slides))


def within(items, ids):
    for item in items:
        covered = set(item["slide_ids"])
        if covered <= ids:
            yield item
        elif covered & ids:
            loc = item["source"]
            raise ValueError(
                f"selection splits a shared passage at {loc['path']}:{loc['line']}. "
                f"Include all of {', '.join(item['slide_ids'])} or split the script block."
            )


def summarize(rows, budget):
    words = sum(row["word_count"] for row in rows)
    waits = sum(row["known_wait_seconds"] for row in rows)
    missing = [sid for row in rows if row["gaps"] for sid in row["slide_ids"]]
    issues = [msg for row in rows for msg in row["playback_issues"]]
    timed = [p["estimate_seconds"] for p in rows if p["estimate_seconds"] is not None]
    subtotal = sum(timed) if timed else None
    estimate = subtotal if len(timed) == len(rows) else None
    required = delta = None
    if budget is not None:
        if estimate is not None:
            delta = estimate - budget
        # Changing pace changes how much movie remains. Never treat that wait as fixed.
        if (
            not missing
            and words
            and budget > waits
            and not any(e["kind"] == "wait-for-video" for p in rows for e in p["events"])
        ):
            required = 60 * words / (budget - waits)
    return {
        "words": words,
        "known_wait_seconds": waits,
        "budget_seconds": budget,
        "subtotal_seconds": subtotal,
        "estimate_seconds": estimate,
        "required_wpm": required,
        "delta_seconds": delta,
        "incomplete": missing,
        "slide_ids": [sid for row in rows for sid in row["slide_ids"]],
        "slide_count": sum(len(p["slide_ids"]) for p in rows),
        "passage_count": len(rows),
        "playback_issues": issues,
    }


def settings(table, name, allowed):
    if not isinstance(table, dict):
        raise TypeError(f"[{name}] must be a table")
    extra = table.keys() - set(allowed)
    if extra:
        raise ValueError(f"unknown key in [{name}]: {', '.join(sorted(extra))}")
    return table


def report(args):
    root = args.slides.parent
    script = args.script or root / "script.md"
    cfg = args.config or root / "presentation.toml"
    config = tomllib.loads(cfg.read_text()) if args.config or cfg.exists() else {}
    timing = settings(config.get("timing", {}), "timing", ("wpm", "budget_seconds", "main"))
    wpm = positive(timing.get("wpm"), "timing.wpm")
    source = str(cfg) if wpm else None
    if args.wpm is not None:
        wpm, source = positive(args.wpm, "--wpm"), "--wpm"
    budget = positive(timing.get("budget_seconds"), "timing.budget_seconds")
    performance = parse_performance(
        args.slides.read_text(),
        script.read_text() if args.script or script.exists() else "",
        legacy_cues=args.legacy_cues,
        mixed_notes=args.mixed_notes,
        slides_source=str(args.slides),
        script_source=str(script),
    )
    deck = performance.slides
    main_ids = (
        select(deck, timing["main"])
        if "main" in timing
        else {sid for sid in performance.slide_ids if not sid.startswith("backup-")}
    )
    sections = config.get("sections", {})
    if not isinstance(sections, dict):
        raise TypeError("expected [sections.NAME] with slides and optional budget_seconds")
    ranges = {}
    seen = set()
    for name, section in sections.items():
        settings(section, f"sections.{name}", ("slides", "budget_seconds"))
        ids = select(deck, section.get("slides"))
        if not ids <= main_ids:
            raise ValueError(f"section {name} includes slides outside the main talk")
        if ids & seen:
            raise ValueError(f"section {name} overlaps another section at {sorted(ids & seen)}")
        ranges[name] = ids, positive(section.get("budget_seconds"), f"{name}.budget_seconds")
        seen.update(ids)

    if args.section:
        if args.section not in ranges:
            raise ValueError(f"unknown section {args.section!r} in {cfg}")
        selected, budget = ranges[args.section]
    elif args.selector:
        selected, budget = select(deck, args.selector), None
    else:
        selected = main_ids
    if args.budget_seconds is not None:
        budget = positive(args.budget_seconds, "--budget-seconds")
    if not selected:
        raise ValueError("no main slides found. Check the deck or specify a selector.")
    visuals = {s.id: Visuals(s) for s in deck.slides if s.id in selected}
    by_id = deck.by_id()
    rows = []
    for passage in performance.passages:
        if not selected.intersection(passage.slide_ids):
            continue
        if not selected.issuperset(passage.slide_ids):
            raise ValueError(
                f"selection splits a shared passage at {passage.source.path}:"
                f"{passage.source.line}. Include all of {', '.join(passage.slide_ids)}."
            )
        row = time_passage(passage, visuals, root, wpm)
        positions = [by_id[sid].index for sid in passage.slide_ids]
        if positions[-1] - positions[0] + 1 != len(positions):
            row["playback_issues"].append(
                f"@{passage.slide_ids[0]}: nonconsecutive selectors need a playback order check"
            )
        rows.append(row)

    result = summarize(rows, budget)
    result.update(
        scope=args.section or args.selector or "main",
        wpm=wpm,
        wpm_source=source,
        legacy_cues=args.legacy_cues,
        mixed_notes=args.mixed_notes,
        passages=rows,
        warnings=list(performance.warnings),
        sections={},
    )
    for slide in deck.slides:
        if slide.id in selected:
            result["warnings"].extend(visual_wait_warnings(slide, str(args.slides)))
    if not args.legacy_cues and any(
        re.search(r"\((?:advance|→|pause [\d.]+s|wait for video)\)", e["text"])
        for p in rows
        for e in p["events"]
        if e["kind"] == "speech"
    ):
        result["warnings"].append(
            "Bare parentheses are speech. Use --legacy-cues if this deck uses old delivery cues."
        )
    if not args.section and not args.selector:
        if "main" not in timing:
            order = performance.slide_ids
            start = next(
                (i for i, sid in enumerate(order) if sid.startswith("backup-")), len(order)
            )
            later = [sid for sid in order[start:] if sid in main_ids]
            if later:
                result["warnings"].append(
                    "Included slides after a backup: "
                    + ", ".join(later)
                    + ". Set timing.main or pass an explicit main range to exclude them."
                )
        for name, (ids, target) in ranges.items():
            result["sections"][name] = summarize(list(within(rows, ids)), target)
    if any(
        e["kind"] == "wait-for-video" and "video_seconds" in e and e["seconds"] is None
        for row in rows
        for e in row["events"]
    ):
        result["warnings"].append("The remaining video wait depends on the unknown speaking rate.")
    return result


def duration(seconds):
    if seconds is None:
        return "unknown"
    minutes, ticks = divmod(math.floor(seconds * 100 + 0.5), 6000)
    rest = ticks / 100
    return f"{int(minutes)}:{rest:05.2f}".rstrip("0").rstrip(".")


def display(data):
    def quantity(n, noun):
        return f"{n} {noun}" + ("" if n == 1 else "s")

    print(
        "  ·  ".join(
            (
                data["scope"],
                quantity(data["slide_count"], "slide"),
                quantity(data["passage_count"], "passage"),
                quantity(data["words"], "word"),
            )
        )
    )
    if data["wpm"]:
        print(f"Pace {data['wpm']:g} wpm ({data['wpm_source']})")
    else:
        print("Pace unknown. Supply --wpm only for a known speaking rate.")
    print(f"Known additional waits {duration(data['known_wait_seconds'])}")
    print(f"Script estimate {duration(data['estimate_seconds'])}")
    if "audio" in data:
        audio = data["audio"]
        print(
            f"Kokoro audio {duration(audio['seconds'])} ({audio['profile']['voice']}, {audio['profile']['speed']:g}×)"
        )
        if audio["seconds"] is None:
            print(
                f"Recorded passages only {duration(audio['subtotal_seconds'])} ({audio['words']} words)"
            )
        if audio["delta_seconds"] is not None:
            print(f"Audio minus budget {audio['delta_seconds']:+.2f}s")
    if data["incomplete"]:
        print(f"Missing or incomplete  {quantity(len(data['incomplete']), 'slide')}")
        if data["subtotal_seconds"] is not None:
            print(f"Complete passages only {duration(data['subtotal_seconds'])}")
    if data["budget_seconds"] is not None:
        print(f"Budget {duration(data['budget_seconds'])}")
        if data["delta_seconds"] is not None:
            print(f"Estimate minus budget {data['delta_seconds']:+.2f}s")
        if data["required_wpm"] is not None:
            print(f"Required pace {data['required_wpm']:.1f} wpm")
        elif data["words"] and data["budget_seconds"] <= data["known_wait_seconds"]:
            print("Known waits consume the budget.")
    for name, section in data["sections"].items():
        delta = section["delta_seconds"]
        difference = f"  {delta:+.2f}s" if delta is not None else ""
        print(
            f"  {name}  {section['words']} words  estimate {duration(section['estimate_seconds'])}"
            f"  budget {duration(section['budget_seconds'])}{difference}"
        )
        if "audio" in section:
            print(f"    Kokoro audio {duration(section['audio']['seconds'])}")
    for p in data["passages"]:
        if p["gaps"]:
            print(f"Gap @{p['slide_ids'][0]}  " + "\n    ".join(p["gaps"]))
    for issue in data["playback_issues"]:
        print(f"Playback  {issue}")
    for warning in data["warnings"]:
        print(f"Warning  {warning}")


def add_arguments(ap):
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("selector", nargs="?", help="@id or @first..last, inclusive")
    scope.add_argument("--section", help="named section in presentation.toml")
    ap.add_argument("--slides", type=Path, default=Path("slides.md"))
    ap.add_argument("--script", type=Path, help="default: script.md beside slides")
    ap.add_argument("--config", type=Path, help="default: presentation.toml beside slides")
    ap.add_argument("--wpm", type=float, help="supplied or calibrated speaking rate")
    ap.add_argument("--budget-seconds", type=float, help="target for this selection")
    ap.add_argument(
        "--legacy-cues", action="store_true", help="interpret historic bare cue parentheses"
    )
    ap.add_argument("--mixed-notes", action="store_true", help="match compile.py --mixed-notes")
    ap.add_argument("--json", action="store_true", help="include source locations and events")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    add_arguments(ap)
    ap.add_argument(
        "--audio", type=Path, help="verify a Kokoro preview timeline.json against the current deck"
    )
    args = ap.parse_args(argv)
    try:
        data = report(args)
        if args.audio:
            from measured import read_preview

            read_preview(data, args.audio)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
        else:
            display(data)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
