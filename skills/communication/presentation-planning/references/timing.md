# Timing a Marp presentation

Run from the directory containing `slides.md`. The command reads source files and writes its report to stdout. It needs no audio model or rendered slides.

```bash
uv run tools/timing.py
uv run tools/timing.py @intro..result --json
uv run tools/timing.py @demonstration --budget-seconds 15
uv run tools/timing.py --section introduction --wpm 120
```

Use the last example only if the speaker supplied or calibrated that rate. Use a pace that excludes separately timed waits. A whole-talk average may already include them.

For an existing deck without the command, point to the installed tools from the deck directory. Substitute the actual opening and closing IDs. This example includes acknowledgments and skips all later slides, including older backups without a `backup-` prefix.

```bash
tools="$HOME/.agents/skills/presentation-planning/assets/tools"
uv run "$tools/timing.py" @title..acknowledgments --legacy-cues --json
```

## What counts as speech

In `script.md`, each original selector block contributes its words once, regardless of how many slides display it. The selection and section boundaries must include whole passages. Split a block in the source if you need independent estimates for its parts.

In an inline deck, use a comment labeled `SPEAKER NOTES`. Labeled `TRANSITION IN:` and `TRANSITION OUT:` sentences surround the main prose in delivery order. Keep `TIME:`, `SOURCE:` and figure metadata separate from speech. The tool counts whitespace-separated tokens containing a letter or number. A numeral or acronym counts as one token even when spoken as several words.

- Parentheticals are speech. Write `@(->)` at an advance, `@(play)` at a movie trigger, `@(pause 8s)` for fixed silence and `@(wait for video)` for the remainder of a finite movie. `@(→)` and `@(advance)` are equivalent to `@(->)`.
- Use `--legacy-cues` only when the script uses bare `(advance)`, `(→)`, `(play)`, `(pause 8s)` or `(wait for video)` as directions. Inspect any flagged legacy stage directions. Keep literal `(play)` and the command `@(play)` distinct in new scripts.
- Put author comments in `<!-- @ ... -->` in a script. Use `DIRECTION:` in its own paragraph for unspoken presenter guidance. Express timed holds with cues. Never nest comments inside inline notes.
- Use `TODO:` in its own paragraph, separated from speech by a blank line. Outline bullets, TODOs, invalid commands and ambiguous waits produce gaps. The report preserves the extractable words. Read the source to resolve each gap.
- For gradual migration with the updated compiler, use `--mixed-notes` on both the timing command and the build. Review every conflict. A complete script block supersedes labeled inline speech. A TODO scaffold lets existing speech stand. A conflicting partial draft leaves the original notes in place and flags an unresolved passage. A normal build with even one script block still switches the whole deck to routed notes.

## Budgets and sections

By default the main talk excludes `backup-` IDs. Use an explicit selector or set `main` for other conventions. An optional `presentation.toml` beside the slides can define the main range, targets in seconds and non-overlapping sections. The IDs below are examples.

```toml
[timing]
main = "@title..acknowledgments"
budget_seconds = 2700

[sections.introduction]
slides = "@title..question"
budget_seconds = 540

[sections.results]
slides = "@first-evidence..summary"
budget_seconds = 1500
```

Unassigned main slides still count in the whole talk. Set `timing.wpm` only for an established speaking pace. `--wpm` and `--budget-seconds` override the corresponding settings for one run. An explicit selector has its own budget only if supplied. Use `--slides`, `--script` or `--config` for alternative paths. An omitted script defaults to the neighboring `script.md` if present.

## Interpreting the report

- `words` and `known_wait_seconds` include the extractable material. `subtotal_seconds` includes only fully timed passages. `estimate_seconds` stays unknown when coverage is incomplete or any speech lacks a pace. A positive `delta_seconds` indicates an overrun on the stated basis.
- With a target and complete text, `required_wpm` describes the pace needed to fit after fixed waits. It stays unknown if the waits consume the budget or the amount of video remaining changes with the pace.
- For `@(wait for video)` the tool uses `ffprobe` on a local clip and counts only time left after overlapping speech and pauses. Missing media, no active video, missing `ffprobe` or a loop without an end give a gap. For loops, specify the actual silent observation time with `@(pause 2s)`.
- `playback_issues` identify potential cue mismatches independently of speech coverage. The tool checks common Marp list markers, advances and controlled movie tags in the source. Inspect the rendered deck for custom behavior. A movie trigger alone adds no silence.
- Review possible waits flagged in `FIGURE:` or `BUILD:` comments. A pause may describe the data or the speaker's delivery. Only explicit waits enter the calculation. If the speaker should hold, add a timed cue to the spoken passage before judging fit.
- `--json` includes section summaries, ordered passages, source locations, events, diagnostics and the rate source. Missing quantities are `null`. A successful report can contain gaps. Check `incomplete`, `warnings` and `playback_issues` before relying on it. Invalid selections and configuration errors exit with status 2.

## Checking a saved narration

The script estimate describes the text at a stated rate. A local Kokoro preview records a separate measured duration. Add `--audio /path/to/preview/timeline.json` to the installed timing command to compare them without loading the voice. Keep the same deck, script, config and cue flags. Use the rendered scope or a contiguous set of complete passages inside it.

The reader checks the WAV, frame ranges, recorded dictionary and selected words and cues. A stale or missing recording needs a fresh preview. Recheck the recorded voice and speed against the intended settings. An updated budget or words-per-minute estimate alone needs no new speech. In JSON, `audio.seconds` is unknown across gaps, `audio.subtotal_seconds` counts only recorded passages and `audio.delta_seconds` compares complete synthetic audio with the current budget. Keep timed rehearsals separate.
