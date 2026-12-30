---
name: presentation-planning
description: Use when the user explicitly invokes /presentation-planning to plan, develop, adapt, time, or revise a scientific talk or a passage of one.
disable-model-invocation: true
---

# Presentation planning

**Draft generously, measure continuously, and cut deliberately.** The audience needs to follow the reasoning in real time. Preserve the explanation that makes the result convincing, even when the first draft runs long.

Work in **passages**. A passage is one explanation the audience follows, whether it uses one slide, a series of reveals, or a whole demonstration. Speech, figures, slide structure and timing can change together at any point. A passage can be ready for review while the rest of the talk is still an outline.

## 1. Pick up the user's question

- For a new talk, establish the occasion, date, title, presentation directory and available speaking time as needed. Offer `./presentation/` if there is no project convention. Start with the Frame for open-ended planning.
- For a specific passage, figure, script or timing question, go directly to the relevant work in steps 3–6. Even before Frame or Storyline review, the user can try an explanation, generate a figure, or test a sequence. Keep exploratory choices provisional. A one-off technique question needs only a direct answer.
- For an existing talk, check `frame.md`, `storyline.md`, `slides.md`, `script.md` and `rehearsal-notes.md` where present. Read the relevant decisions and sources. Load `marp-presentation-reference` for deck or script work and run `uv run tools/slide_summary.py slides.md` from the deck directory before reading a large deck when available. Inspect the passage and the transitions on either side. Identify what's drafted, missing or inconsistent for that passage. A script file can contain a single draft surrounded by placeholders.

**Complete when** you know the requested scope, the available source material and which decisions remain open. Ask only for missing information that affects the next decision.

## 2. Agree on the talk as a whole when needed

Frame and Storyline are separate review points for planning a whole talk. Reuse decisions the user has already made. If exploring a passage changes the argument, revisit the affected decision with the user. Continue independent work while it is open.

- **Frame.** Read [the Frame guide](references/frame-guide.md). Use [the Frame template](assets/frame.md.template) for a new `frame.md`. Capture the audience, goal, core message in the speaker's words, prerequisite knowledge and time constraints. Have the user confirm the Frame before settling the Storyline.
- **Storyline.** Read [the Storyline guide](references/storyline-guide.md). Use [the Storyline template](assets/storyline.md.template) for a new `storyline.md`. Establish the AND / BUT / THEREFORE argument, hook, conflict, research aim, evidence, meaning and where each prerequisite is introduced. In a talk about the speaker's work, default to section headings that state what they built, measured or found. Identify the source passages to draw on, the explanations to protect and any agreed material for questions. Review this with the user before committing to the full arc.
- Consult [the presentation principles](references/principles.md) when reviewing narrative clarity, audience attention or visual emphasis. Record agreed section budgets as targets only. Leave unresolved timing open.

**Complete when** the user has reviewed and confirmed the applicable whole-talk decisions in `frame.md` and `storyline.md`. A local experiment can proceed without either document.

## 3. Develop the passage

Start with whichever piece helps the user most. Repeat this step and the timing check as often as useful.

- **Adapting a talk.** Read the earlier script or notes alongside the actual figures, builds and transitions. Start with the full relevant explanation and reveal sequence. Preserve the speaker's phrasing where it works. Adjust context and bridges for this audience, and check claims and numbers against current sources. A storyline bullet or a slide title cannot substitute for that reading.
- **Working from a manuscript or data.** Read the relevant source, figure, caption and controls. Let the audience see what was measured, how to read the comparison, what rules out the alternative and what can be concluded. Keep a useful source pointer with the passage. Flag missing evidence. For literature lookups use `ansa-reference`.
- **Developing visuals and speech.** Write the words, draw or regenerate a sourced figure, split a reveal, or rearrange slides in any order. Use `figure-generation` for scientific figure work. Use a descriptive placeholder when evidence or an asset is missing. Never invent a result. Read the passage against the visible sequence and check that each explanation arrives when the audience can see what it refers to.
- **Checking the wording.** Apply `style-guide` to the visible text and the script, including transitions. If a takeaway would still fit the opposite result, state what changed and in which direction. If a transition could introduce any experiment, name the observation or limitation that motivated this one. Check scientific claims against `scientific-claims-reference`. Mark missing evidence needed for a claim with `TODO:`.

Use `marp-presentation-reference` for the format, selector routing, visual conventions and build behavior. Use the starter files below only for a new deck. Give slides stable IDs. In a new deck, `script.md` is available immediately. Write any ready prose there and mark unfinished passages with `TODO:`. For speech before there is a slide, draft the words directly and add a minimal slide with a matching ID when routing them.

**Existing inline notes need special care.** For a local edit, draft verbatim in the existing `SPEAKER NOTES` comment. A single routed block switches the default compiler to script notes across the deck. For a deliberate incremental migration, follow the Marp reference and use `--mixed-notes` consistently for compilation, builds and timing. Check support before adding a partial script to an older deck.

**Complete when** the requested draft exists, the reasoning can be traced to its sources, and remaining gaps are explicit. For each drafted result, a listener can say what changed, relative to what, and how the speaker knows. A figure, a script or a trial reveal can each be reviewed on its own.

## 4. Check time after each meaningful change

Keep the **budget**, **script estimate**, **duration of any supplied audio** and **timed rehearsal** distinct. Report the basis of every duration. Slide counts, assigned `TIME:` ranges and section budgets cannot establish runtime. Never fit an estimate to the target.

From the deck directory run `uv run tools/timing.py` for the main talk or pass `@first..last` for one passage. Use `--json` to inspect the exact words and cues. For older decks without the command, run `uv run "$HOME/.agents/skills/presentation-planning/assets/tools/timing.py"` there. Supply `--legacy-cues` only for old scripts with bare directions such as `(advance)`. New scripts use `@(->)`, `@(play)`, `@(pause 8s)` and `@(wait for video)`. Read [timing options and output](references/timing.md) for sections, budgets, mixed notes, legacy cues or unexpected results.

1. Inspect the extracted speech and gaps. Include spoken transitions. Count a shared script block once across its reveals, even if presenter notes repeat on each slide. Exclude labels, instructions, cues, TODOs and Q&A backups. Identify outline-only passages and unclear mixtures of prose and notes as gaps. Before slides exist, count just the drafted speech with `wc -w`.
2. Account for non-overlapping waits, such as an audience task or the silent portion of a movie. Count simultaneous speech and video once. Exclude pauses already reflected in a measured pace. Flag unknown waits.
3. With a speaker-supplied or calibrated rate, give its source and estimate seconds as `60 × spoken words / words per minute + additional silent seconds`. Without a rate, report the count and known waits. If the budget exceeds the known waits, you can report the required pace as `60 × words / (budget seconds − silent seconds)`. Flag a budget consumed entirely by waits.
4. Report the passage estimate against its target when available. For the whole talk, identify coverage and missing sections. Give a subtotal for covered material and leave the total unknown while gaps remain. A gap never contributes zero seconds. Recompute after edits instead of hand-writing cumulative timestamps.

For narration or synchronized slide review, read [the local preview guide](references/preview.md). From the deck directory, run `preview` (or `"$HOME/.agents/skills/presentation-planning/scripts/speech/preview"`). Save edits, then choose **Update preview** in the browser. The server puts the recording in the Git-ignored `preview/` folder. Check the visible sequence against the words, movie cues, skipped passages and measured audio. For later timing checks, use `--audio preview/timeline.json` with the same selection, config and cue flags. Keep ordinary timing checks model-free. The guide also covers static and audio-only previews. Use [the audition guide](references/speech.md) for voice comparisons.

A 15-second demonstration with 23 spoken words and 8 seconds of audience silence leaves 7 seconds for speech. It would require about 197 wpm. That number describes the budget. It says nothing about how fast the speaker will talk.

**Complete when** the user can see what was counted, which assumptions were used, what changed, and what still prevents a duration claim.

## 5. Decide on cuts with the user when needed

An overrun is a decision point. Keep the generous draft intact while weighing reallocation, a shorter version of a passage, or moving a complete example to backup. For each serious option, name the passage, the time it would save on the same timing basis if known, and what the audience would lose. Check that the remaining argument still earns its prerequisites and supports its claims.

Wait for the user's choice before removing, compressing or demoting substantive material unless the user already delegated that decision. Respect the scope of that delegation. After a cut, repair transitions and references, then recheck timing. Give backups stable `backup-` IDs and keep them out of main-flow timing.

**Complete when** the draft is preserved pending a decision, or the approved changes have been made and checked.

## 6. Close the iteration

Regenerate changed assets with the project's renderer. For structural edits to a scripted deck, inspect `uv run tools/script_format.py --dry-run` and reconcile routing before applying any reformat. After edits to slides, script or embedded assets run `./build.sh` from the deck directory, adding `--mixed-notes` during incremental migration. Inspect the affected rendered pages and presenter notes, including neighboring builds. Resolve failures and unexpected warnings before reporting success.

Return the reviewable passage, timing evidence and the next open decision. When the user is ready to rehearse, suggest a timed run and use any observations in `rehearsal-notes.md` to guide the next edit. Rehearsal is optional.

**Complete when** the changed artifacts have been verified and any remaining limitations are clear.

## New Marp deck setup

Run once inside a new presentation directory. The example uses the installed skill's `assets/` directory. For an existing project, add only missing resources and preserve all existing sources, tools and build customizations.

```bash
resources="$HOME/.agents/skills/presentation-planning/assets"
mkdir -p assets tools
cp -R "$resources/themes" .
ln -s themes/fonts fonts
cp "$resources"/tools/*.py tools/
cp "$resources/marprc.yml.template" .marprc.yml
cp "$resources/build.sh.template" build.sh
cp "$resources/marp-video-controls.js" .
cp "$resources/slides.md.template" slides.md
cp "$resources/script.md.template" script.md
chmod +x build.sh
```

Set `OUTPUT_NAME` in `build.sh` to the talk's output basename. Replace the paired examples with the passage at hand, keeping slide IDs and script selectors aligned. Keep the supplied Flexoki themes and Inter fonts. The [theme inventory](assets/themes/README.md) lists the bundled files.

**Complete when** `uv run tools/slide_summary.py slides.md` shows the intended IDs, the selectors match, and the deck builds as described in step 6.
