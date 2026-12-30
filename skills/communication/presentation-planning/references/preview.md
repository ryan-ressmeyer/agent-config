# Incremental Kokoro preview

Run these commands in the presentation directory with `slides.md`. Use a trusted deck, the local Marp CLI (`marp` on `PATH`) and a Chromium browser. The first synthesis downloads dependencies, model weights and the chosen voice. Kokoro runs locally. The preview uses the deck’s Marp configuration and the skill’s compiler. It leaves the production build alone.

## Update in the browser

```bash
preview
```

The command opens a private address on `127.0.0.1` and starts building. Leave the terminal open. Use `preview --no-open` to print the address without launching the browser. If the shortcut is missing, run `"$HOME/.agents/skills/presentation-planning/scripts/speech/preview"` directly. Run one server per deck.

- Save a script, slide or figure. When **Changes detected** appears, click **Update preview**. Check the transcript, playback notes and time after the page refreshes. **Auto-update** starts off. Enable it in the open tab to rebuild after you finish saving edits.
- Keep listening during a build. Once the new version is ready, pause to switch. The page reopens paused near the same words. If a build fails, keep using the previous preview, correct the reported error and retry. A save during a build stays pending. A first build needs at least one complete passage.
- Use `preview @demo..reveal` for a passage, or `preview --section Introduction` for a named section. Each successful build replaces the current selection. The default covers the main talk and skips unfinished passages, leaving the total unknown. Use `--cache-only` for edits that must reuse all speech.
- Stop with Ctrl+C. Open `preview/index.html` directly to listen without the server. This saved page has playback controls only. Restart `preview` and use the new address to update again.

The server creates a visible `preview/` directory with a `.gitignore` containing `*`. This keeps the HTML, WAV, timeline, local settings, temporary files and ignore file itself out of Git. Leave an unrelated or tracked folder of that name alone. Resolve the conflict with the owner or use a separate static output below. The browser can request referenced images, fonts and movies within the deck directory. Keep the deck and preview private. The page includes the entire slide layout, even for a selection.

The server reads `--config PATH` first, otherwise `preview/settings.toml` when present, otherwise `presentation.toml` beside the slides. Use one file for timing, speech and any server defaults. For a local setup, add this optional table to `preview/settings.toml` after first launch. Use `legacy_cues = true` only for older bare cue syntax. Set `partial = false` to require complete coverage. For incremental migration, set `mixed_notes = true` to match the build.

```toml
[preview]
title = "Research talk"
legacy_cues = false
partial = true
```

To recheck a legacy recording made with private settings, run `uv run "$HOME/.agents/skills/presentation-planning/assets/tools/timing.py" --config preview/settings.toml --legacy-cues --audio preview/timeline.json`. Match the selector and any mixed-notes flag. The timing command reads the timing and speech tables independently of the server’s `[preview]` options.

## Build a static preview separately

For audio alone, a separate copy or a scriptable one-off build, choose a private output directory outside the repository.

```bash
skill="$HOME/.agents/skills/presentation-planning"
out="$HOME/Music/talk-preview"
uv run "$skill/scripts/speech/preview.py" @demo..reveal --marp --output "$out"
```

Replace the example selector. For audio and transcript alone, omit `--marp`. Open `$out/index.html` in a local Chromium browser. Keep `narration.wav` and `timeline.json` beside it. Press Play, then compare each phrase with the figure, reveal or movie it describes. Listen for changed numbers, omissions, awkward joins and clipped endings. Toggle pronunciation edits to see the words Kokoro received.

For this static workflow, **repeat the same command** after an edit and reload the same page. Speech reuse is automatic. For figure and fixed-pause changes or a review that must use existing speech, keep the original settings and add `--cache-only`. A cache miss or failed Marp render stops the update and preserves the previous preview.

```bash
HF_HUB_OFFLINE=1 uv run --offline "$skill/scripts/speech/preview.py" @demo..reveal \
  --marp --cache-only --output "$out"
```

Rebuilding renders the current Markdown even on a full cache hit. The page reads images and movies from the original local deck. Moving the deck can break media links. Remote resources and presentation scripts are blocked in the slide frame. Use local assets and a trusted deck. The preview follows the skill's Marp conventions. Check custom interactive effects in the live build.

## Review controls and synchronization

- Search for a slide ID or phrase. Select a passage, transcript line, cue or section to jump. **Previous** and **Next** skip gaps. **Replay passage** starts at the current passage and continues through the recording. Select a gap to inspect its opening slide and missing material with narration paused.
- Scrub the audio bar in either direction. With focus outside the controls, Space toggles playback, Left and Right seek five seconds and Alt with Left or Right changes passage. The audio clock drives slides, fragment visibility, `data-anim-on-enter` effects and muted movies, including at a different playback rate.
- Marp transitions between consecutive recorded slides start at the slide change and overlap narration. Add a pause only for deliberate silence. In Chromium, pause or scrub in either direction to inspect the corresponding frame of the forward animation. Jumping to the immediately preceding slide with **Previous** plays its authored return transition when available. If the browser cannot animate the change, the player shows the destination slide and flags the affected passage.
- With local storage enabled, a reload at the same address or file resumes paused at the saved passage and offset in the matching speech clip. Restarting the server creates a fresh address. If that clip changed, the player tries its event position. A missing passage opens the first recorded one. Use separate folders for previews you want to retain.
- Shared scripts play once across builds. A passage opens on its first slide. `@(->)` triggers a pending manual movie first, then a Marp fragment, then the next slide in the passage. Use `@(play)` for an explicit manual trigger. A `data-play-from-start` movie starts on slide entry. A `data-play-then-advance` movie with no trigger stays on its opening frame and the player flags the passage. Never infer a missing cue from the duration.
- Review the notes under the player and the warning beside the affected passage. Check missing media, uncued reveals and advances against the actual slide sequence. Correct the script or slide, rebuild and listen again. If the number of rendered slides disagrees with the source IDs, resolve that mismatch before regenerating.

## Check timing without synthesis

To check the current draft against a saved recording without starting Kokoro, use the installed timing command. Supply a budget in seconds only when known.

```bash
uv run "$skill/assets/tools/timing.py" @demo..reveal --audio "$out/timeline.json" --json
```

Use the same sources, cue flags and selector, or select a smaller contiguous range within the saved audio. A changed script or cue, altered recording or changed dictionary can invalidate this check. Regenerate the preview before relying on it. A changed pace estimate or budget only changes the comparison. Never tune synthesis speed to hit a target.

## Scope and gaps

- Omit the selector to render the main talk. Use `@id`, `@first..last` or `--section NAME` for focused work. The timing configuration controls the main range, sections and budgets. Use `--slides`, `--script`, `--config`, `--budget-seconds` or `--title` for overrides.
- Pass `--legacy-cues` for old bare directions. Use `--mixed-notes` for a deck compiled that way. Ordinary parentheses remain speech by default. Shared scripts play once across reveals.
- Select whole passages. Gaps stop a static render by default. To hear finished passages in a static render, pass `--partial`. The server enables this by default. This skips each incomplete passage in full, including its transitions. The audio is a subtotal with no invented silence. The full time and budget difference remain unknown. An empty selection produces no recording.
- Advances and video starts use zero frames. `@(pause 8s)` inserts exactly eight seconds. `@(wait for video)` uses ffprobe on a finite local video and adds only what remains after speech and other holds. Missing media, ambiguous starts and open-ended loops leave gaps. Inspect playback warnings before drawing conclusions about the live talk.

## Settings and reuse

The default voice is `am_michael` at speed 1. CUDA is automatic when available. Use `--device cpu` for CPU synthesis. An optional section in `presentation.toml` keeps repeated previews consistent.

```toml
[speech]
voice = "am_michael"
speed = 1.0
pronunciation = "pronunciation.toml"
```

Paths in this section are relative to the config. Omit the pronunciation line for unmodified text. Override with `--voice`, `--speed` or `--pronunciation PATH`. The example `scripts/speech/pronunciation.toml` in the skill uses literal, case-sensitive replacements on speech. Review the wording before reuse.

A clip covers the words between cues or line breaks. Editing within a clip regenerates that clip. A fixed pause, figure, line number or budget change leaves identical speech reusable. A dictionary change affects only clips whose expanded text changes. Changing the model, voice, speed or device setting changes the synthesis profile.

Private WAVs are cached under `$XDG_CACHE_HOME/presentation-planning/kokoro` or `~/.cache/presentation-planning/kokoro`. Use `--cache-dir PATH` for isolation. Use a private directory without symlinks on the local POSIX filesystem. The cache is shared across selections. Keep it and the preview out of version control. Only cache misses load the model. `--cache-only` refuses a miss. Prefix the command with `HF_HUB_OFFLINE=1` and use `uv run --offline` when all dependencies must already be local.

## Timeline

For static builds, `--json` prints the same report as `timeline.json`. It retains the timing report's separate word counts, estimates and budget. Read `audio.seconds` for the whole selected recording and `audio.subtotal_seconds` for covered material. `audio.words` counts source words in the recording. Speech, fixed pauses and additional movie waits have separate totals. Each passage and event has an inclusive `start_frame` and exclusive `end_frame` in the WAV. Divide by `audio.sample_rate` for seconds. Skipped passages have no frame range. The file uses mono PCM16 at 24 kHz.

A synthetic duration is one measurement of the draft. Report the voice, speed, coverage and any unmeasured waits. Use a timed rehearsal to assess the presenter's delivery.
