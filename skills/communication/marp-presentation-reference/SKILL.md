---
name: marp-presentation-reference
description: Use when drafting or reviewing Marp slide titles, visible text or spoken scripts, or when a task needs guidance on Ryan's Marp format, slides.md, script.md, slide identifiers, speaker-note routing, figures, videos, progressive reveals, themes, builds, rendering or timing.
---

# Marp Presentation Reference

Ryan's presentation format compiles slide content and spoken notes into a Marp deck. Use this reference when drafting, editing, or rendering a presentation. Suggest `/presentation-planning` when the user wants to develop the talk's framing and storyline collaboratively.

For wording, read [titles and visible text](marp-conventions.md#the-title) and [spoken prose](marp-conventions.md#writing-spoken-prose). The [Marp conventions](marp-conventions.md) also cover slide and figure layout, progressive reveals, video controls, themes and render troubleshooting.

## Authoring files

- `slides.md` holds slide content, Marp directives, stable slide IDs, and visual references.
- New decks have a `script.md` from the first draft. Write spoken prose in `## @<selector>` blocks. `TODO:` placeholders identify passages that still need words.
- Draft individual passages, visuals, or reveals in any order. A visual can be a description, a supplied asset, or a figure rendered from supplied data using the relevant source and renderer. Open questions and asset gaps can stay visible in the draft.
- Make changes in the authoring files, then rebuild the generated deck.

## Slide IDs and selectors

A slide's first heading supplies its default ID. Repeated automatic IDs receive numeric suffixes in document order. Use a unique explicit ID such as `<!-- _id: explicit-slug -->` for new slides so script links survive title or order changes.

```markdown
## @slide-id

Spoken prose for this slide.
```

Use `## @first..last` for one continuous passage across an inclusive range in slide order. A single block may also use comma-separated selectors such as `## @intro, @first..last`. Each selected slide receives the same block as its presenter notes. Use `<!-- @ ... -->` for author-only comments, with a space after the `@`. Plain HTML comments inside a script block are copied into the surrounding presenter-note comment and can break it.

Use `@(->)` for a reveal, `@(play)` to start a controlled video, `@(pause 8s)` for eight seconds of silence and `@(wait for video)` to wait for the remainder of a finite clip. Ordinary parentheticals, including `(play)`, are spoken. The compiler preserves cues in presenter notes. Timing interprets them without controlling live playback.

## Inline notes and compilation

- With a missing `script.md` or zero parsed selector blocks, `compile.py` passes through `slides.md` as read. Existing inline speaker notes and HTML comments stay in the compiled Markdown.
- A single valid script block switches the entire compiled deck to routed notes. The compiler preserves recognized single-line Marp directives, consumes `_id` metadata, and strips other slide comments. Author-only comments are removed silently. Other stripped comments generate a warning if they have at least three words. Uncovered slides receive empty notes and a warning even when they still have inline notes in the source.
- For incremental migration, the updated compiler accepts `uv run tools/compile.py --mixed-notes -o review.md`. Complete script blocks take precedence. Uncovered slides keep their existing inline notes. If an unfinished block conflicts with inline notes, the compiler keeps the inline notes and reports the conflict. Inspect the whole affected range. Use `./build.sh --mixed-notes` and `uv run tools/timing.py --mixed-notes` together. Older copied tools may lack these options. Check their help first and keep local edits inline until the deck's build supports the mode. Once all notes have migrated, verify the default build before dropping the flag.
- On a legacy deck that still uses inline notes, draft one passage as verbatim prose in its slide comment and keep the other inline notes. For an intentional migration, copy the notes to selector blocks, check coverage against every slide and its prior notes, and inspect the compiled output before removing the original comments.

After changing slide order, IDs, or ranges, preview the formatter output. It validates selectors, shows the blocks in slide order, and inserts `TODO:` blocks for gaps.

```bash
uv run tools/script_format.py --dry-run
```

Check which slides each range now spans and confirm that every intended passage is still covered. Unknown IDs, backward ranges, and overlapping selections are errors. Running the formatter without `--dry-run` rewrites `script.md`, including dropping the preamble and author-only comments. `--init` builds a fresh TODO scaffold from slide IDs and refuses a nonempty script. `--init --force` can replace existing script prose. Use a separate output path when testing the compiler, which writes to its given `--output` path.

## Build system

A presentation directory normally contains:

- `build.sh` to compile and render PDF and HTML.
- `tools/compile.py` to combine slides and routed notes.
- `tools/slide_summary.py` for a concise slide index with IDs, titles, and image or video hints.
- `tools/script_format.py` to validate and reorder script selectors.
- `.marprc.yml` and `themes/` for Flexoki themes and bundled Inter fonts.
- `marp-video-controls.js` for controlled video playback.

```bash
./build.sh
./build.sh -o alternate-name
```

Render through the project driver so Marp receives the compiled Markdown with routed notes. The driver writes Markdown, PDF, and HTML with the selected basename, replacing existing files at those paths. Use a separate basename for an exploratory render. To inspect a large source deck, start with `uv run tools/slide_summary.py slides.md`.

## Reviewing the talk

Run `uv run tools/timing.py` from the deck directory. An optional selector such as `@first..last` narrows the scope, and `--json` exposes spoken events and diagnostics. On older decks run `uv run "$HOME/.agents/skills/presentation-planning/assets/tools/timing.py"` in place of the local command. Use `--legacy-cues` for historic bare directions. For reporting details and optional section budgets see the [timing guide](../presentation-planning/references/timing.md).

Regenerate an asset after changing its renderer. After slide, script or asset edits, build and inspect the affected output. Check presenter notes in the compiled Markdown or HTML when script coverage changes.

Never infer runtime or recommend cuts from slide count. Count each spoken passage once across its reveals, even if the compiler repeats its notes. Use the speaker's known rate to estimate speech time and add only pauses and video time that extend delivery. With no rate, give word counts and known waits. Keep budgets, estimates and measured rehearsal times distinct. Identify gaps and leave the full duration unknown while passages are missing.

Preserve the original explanation, evidence and controls when adapting a passage. Present substantive cuts or moves to backup with the expected saving, if known, and the cost to the argument. Leave the choice to the speaker unless already delegated.

## Resource ownership

New-deck templates, themes, and build tools live in the `presentation-planning` workflow's `assets/` directory. A deck carries its own copies, so use its local tools when editing and rendering it.
