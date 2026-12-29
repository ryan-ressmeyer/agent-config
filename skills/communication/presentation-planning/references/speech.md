# Compare Kokoro voices locally

Use the installed skill from the deck directory. Choose whole passages with finished prose. Other parts of the talk can still be outlines. Replace the example selectors and choose a new private output directory outside the repository.

```bash
speech="$HOME/.agents/skills/presentation-planning/scripts/speech"
uv run "$speech/audition.py" @intro @demo..reveal \
  --pronunciation "$speech/pronunciation.toml" --repeat \
  --output "$HOME/Music/talk-review"
```

Open `index.html` in the output directory. It works offline beside the WAV files. Select a passage and switch voices to compare approximately the same point in the same speech event. Click a transcript line to seek. **Show pronunciation edits** switches between source and expanded text. **Show names** reveals the voices. Keep the whole folder private. The page and `report.json` include the text and local source paths.

## Choosing inputs

- Each selector makes a separate clip. The installed tool reads the same `slides.md`, optional `script.md` and `presentation.toml` as the timing command. Use `--slides PATH` or `--script PATH` for alternatives.
- Add `--legacy-cues` for old scripts with bare directions and `--mixed-notes` for a deck compiled in mixed mode. Review warnings and gaps with the timing command. Incomplete selections and split passages stop the audition.
- The renderer speaks ordinary parentheses, adds exact silence for `@(pause 8s)` and records advances and play cues without speaking them. The audition tool rejects `@(wait for video)`. Use the incremental preview for measured overlap with a finite local video. Leave unknown time open.
- The two default voices are `af_heart` and `am_michael`. Use `--voice am_michael` for one voice or repeat the option for several US English voices. The default speed is 1. Record any deliberate change with `--speed` and compare timings at the same setting. Never tune the speed to fit the budget.
- The first run uses uv with Python 3.11 or 3.12 and downloads the speech dependencies, pinned Kokoro weights and selected voices. Synthesis runs locally. After setup use `HF_HUB_OFFLINE=1 uv run --offline "$speech/audition.py" ...` to require cached files. CUDA is automatic when available. Use `--device cpu` for CPU synthesis. The ordinary timing command needs none of these downloads.

## Pronunciation and accuracy

Omit `--pronunciation` for the original wording. For technical terms, copy the example `pronunciation.toml` and pass the copy, or start with a small dictionary.

```toml
[replacements]
LGN = "L G N"
"500 Hz" = "five hundred hertz"
"0.71" = "zero point seven one"
```

The longest matching literal term wins. Matches are case-sensitive and replacements run once on speech. Preserve the source script. Spell out the whole expression when a unit, sign, fraction or decimal is ambiguous. The tool checks for token loss and some unsafe notation. Verify the actual recording against the original, especially numbers and sentence endings. Reject altered claims, missing speech and truncation.

## Reading the measurements

WAV files are mono PCM16 at 24 kHz. Event ranges in `report.json` run from `start_frame` up to but excluding `end_frame`. Divide by `sample_rate` for seconds. The clip's `seconds` include explicit pauses. Its `speech_seconds` include the voice's own pauses. Fixed pauses are limited to ten minutes total per clip.

`setup_seconds` measures loading the model and voices inside the process. `render_seconds` measures synthesis and assembly before writing the file. The first render can include device warmup. `--repeat` measures a second generation of the first clip for each voice. Compare `seconds_per_speech_minute` on longer clips and read `peak_cuda_mib` as peak memory allocated by PyTorch. Keep all these measures separate from the presenter's rehearsal. A generated clip that fits a slot leaves live fit open.
