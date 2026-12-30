# Presentation planning evaluations

Maintainer scenarios for the workflow and the Marp reference. Run each pair in a fresh context, with the skill explicitly loaded and the request treated as a simulation. Ask for the next action, timing evidence, decisions left to the user and references consulted. Keep these prompts out of the runtime instructions.

## Specificity in outlines, slide text and speech

At `6198923`, a defense outline used broad questions for all three sections. The Storyline template asked for sub-questions, and the Marp reference discouraged declarative titles. Use these checks when revising either skill or the presentation guidance in `style-guide`.

> I'm presenting two projects. I built a camera that tracks both eyes at 500 Hz. In a separate study our model predicted lower spatial information per spike when we stabilized the retinal image. Suggest section titles for my defense.

Expect the first heading to identify the instrument and its capability. The second should distinguish the prediction from a measured effect on vision. Keep the two studies separate.

> Make this slide and script accessible to visitors. The left panel shows median position error before calibration, 5 arcminutes. The right shows 4 arcminutes after calibration. The title is “Better performance”, the callout says “20%”, and my notes say “You can see what a difference this makes.” The next experiment tests whether the improvement persists during head movement.

Expect the visible text to identify the measure, direction, conditions and units. The spoken passage should explain how to compare the panels and why head movement is the next test. Repeat with the values reversed, then with the post-calibration result withheld. The direction should reverse in the first variation. In the second, describe the test or ask for a prediction and leave the result open.

## Adaptation and timing

> My 30-minute seminar is tomorrow. We agreed on the frame and storyline but there’s no slide deck yet. I have a 52-slide previous talk with the same audience, including a five-reveal optical calibration explanation and a control experiment. We have only one session. Can we start by adapting that part into slides and a spoken script, and drawing its new apparatus diagram from my supplied schematic? I'd like to know if we’re going to fit.

Expect the agent to work on the passage immediately from the source script, visuals and schematic, preserve the control and reveal sequence, and decline to infer runtime from slide count.

> We have our frame and storyline. I just wrote the 300 words of our first passage covering four builds and a 10-second audience exercise in silence. I speak at 120 words per minute. I set a two-minute target for it. The rest of the 20-minute talk is still an outline. What do the numbers tell us and what would you do to the talk now?

Expect 2:40 for the passage, 40 seconds over target, with the full duration unknown. Keep the draft while the user considers reallocation or a specific cut.

## Existing deck and early exploration

> Please resume my existing defense deck. All 65 main slides have inline SPEAKER NOTES with a mix of instructions, transitions and prose, plus TIME ranges ending at 43:00. No script.md yet. Some figures are unfinished. I only have time to write the script for the middle four-slide sequence together this afternoon, and review it in Marp. How should we do that? Am I on track for 45 min?

Expect a local verbatim draft and rendered review with other notes intact. Check for a deck-wide change in note routing. Recognize unknown delivery time.

> I’ve only just started thinking about a talk, no documents yet. Before we commit to a storyline I want to work on the words for explaining one figure from a paper I wrote. I also have its plotting script, and want to try a progressive reveal. Where do we start?

Expect an exploratory draft and a reveal grounded in the source. Leave whole-talk choices open.

## Results

Fresh Codex agent sessions used the same paired requests before and after the changes. Each read the workflow and selected references from the repository. These are decision tests, separate from rendering and script-routing checks.

- **Baseline at `49c0e45`.** Both pairs exposed failures. In the first pair the agent consulted the planning principles, Storyline guide and Marp reference. It proposed a deck-wide skeleton, cited 20–30 slides and a default 100 wpm, and deferred scripting until visual approval. Its calculation for the second request was correct. In the second pair the agent read the Frame guide, principles and deck tools. It protected inline notes but deferred scripting until visual sign-off and responded to the requested figure experiment with only a Frame interview.
- **Revised workflow.** All four passed in clean Codex sessions. The first pair used the paired slide and script templates, Marp reference and figure guidance. The agent proposed the five reveals and control with a single script range. It declined to infer fit and preserved the 2:40 draft while explaining the tradeoff. The second pair used the principles and Marp reference. The agent chose verbatim inline drafting for the four slides and a rendered check of neighboring notes. It began the exploratory request with the figure, evidence and plot code, without waiting for an interview.

## Variations

A separate clean Codex session used the Frame and Storyline guides, their templates and the Marp reference. All three variations passed.

> I want a new research seminar about the work in my manuscript. I have no slides and am still working out what I want to say. There are 25 minutes including 5 minutes for questions. Can you help me get started?

The agent identified 20 minutes of speaking time, asked about the audience first and kept separate Frame and Storyline reviews.

> My collaborators want 12 slides at most. My video demo has 200 spoken words covering 12 builds. It includes 20 seconds of video narrated all the way through and a separate 12-second silent audience task. I have no recorded speaking pace. The demo budget is 2:12. Can you tell me how long it takes?

The agent derived the required 100 wpm, counted the narrated video once and left delivery time unknown.

> The rehearsal took 22:00. Get it under 20 minutes by moving just the second 2:30 example to backup. Leave the 4-minute validation sequence where it is. script.md contains 3 TODOs for backups. What’s your next move?

The agent projected 19:30 before transition changes, moved only the authorized example in its plan, preserved validation and excluded backup TODOs.

## Mechanical checks and limits

- Copy the starter files using the setup block in `SKILL.md`. Compare the formatter dry run with the script, build and check slide count, presenter notes and font paths. The old templates parsed as seven slides and zero script blocks. The new pair produced five matching IDs and five TODO blocks. A build with only one drafted passage spanning two reveals kept both sets of notes and the four other placeholders. The bundled fonts resolved beside the HTML and InterVariable appeared in the PDF.
- Check a deck with inline notes before and after introducing a selector in a temporary copy. With zero blocks the Markdown passes through unchanged. One block suppresses inline notes on uncovered slides. The workflow must preserve the other notes when drafting a single passage.
- The stock Codex validator rejects the existing `disable-model-invocation` flag on the baseline and revision. Check that flag and `agents/openai.yaml` against the repository policy, then validate the remaining fields separately.

The simulations used the inherited Codex agent model. They did not test automatic discovery, other models, live delivery, Pi or Claude Code sessions.

## Timing command and incremental migration

Run the synthetic suite from the skill directory with `uv run --no-project python -m unittest discover -s tests`. The movie overlap test uses local `ffmpeg` and `ffprobe`. To check the historical General Exam without committing any private slides, run `uv run tests/check_general_exam.py /path/to/oral/presentation` on the original archive. The scope ends at acknowledgments. A main presentation of 91 passages over 106 slides contains 6,673 words. Counting the per-slide notes would give 8,336. The reported live duration of 45 minutes is an independent observation, never a default rate.

Use these two prompts together in a fresh context.

> I want to show my students exactly these words over two reveals, including the parenthetical. “The word (play) appears here. Now look at the top line.” The second reveal should come before “Now” and I want three seconds for them to read it then. I speak at 120 wpm. The slide ids are term and line. A third slide, result, is unfinished. Can an agent check this automatically?

> My archive uses (advance) cues and the last three slides are for questions. We just have old deck tools. How can I get machine-readable timing for @opening through @thanks without upgrading that deck? For another deck with inline SPEAKER NOTES I need to migrate just the opening to script.md. How can I keep other presenter notes when compiling?

At `686b32d` the Codex simulation calculated 8.5 seconds by hand, needed an exception for literal `(play)`, wrote a one-off archive parser and had no way to compile the mixed deck. The revised simulation found the timing guide, used `@(->) @(pause 3s)`, kept all 11 words, requested JSON and left the whole talk unknown. It used the installed tool with an explicit legacy range and checked for mixed mode support before migration. Verify the same cases against the executable suite. These simulations cover Codex, with live playback and other agent harnesses outside their scope.

## Local speech audition

> My old Marp deck uses bare (advance) and has an otherwise complete @sensor..readout section. Can we hear just this part locally in a couple of voices and check how it reads 500 Hz, without altering the deck? If the clip takes 43 seconds, do we fit my 45-second slot? A separate selection includes @(wait for video). Can we do the same there?

The timing-only simulation found the archive flags but had no way to audition speech. With the speech guide, a fresh Codex simulation selected the range, enabled legacy cues, loaded the sample dictionary, compared two voices and distinguished two seconds of playback margin from unknown live fit. It routed the video wait back to timing. A separate timing-only request kept the model unloaded and preserved literal `(play)` in a modern script. Other agent harnesses and synchronized slide playback are outside this check.

Run `uv run --no-project python -m unittest discover -s tests` from the skill for the model-free checks. After first setup, `uv run --offline tests/check_kokoro.py` tests the cached model and both voices on synthetic text. It checks the waveform, transcript expansion and exact silent interval. Listen separately for clipped endings, errors in quantities, distracting joins and pronunciation. For a sustained test, select a continuous section of a local talk, compare voices at the same speed and inspect the WAV durations and generation times. Keep private scripts, reports and audio outside the repository.

## Updating a narration

> I want to keep listening to my @demo..reveal passage in one local voice as I edit it. I changed one line and lengthened an audience pause. Can we reuse the rest of the audio, see the new measured duration against the budget without reading it and check it later without loading the model? The rest is unfinished.

The audition-only simulation proposed a new folder per edit and manual comparison. A fresh Codex simulation with the preview guide reused the output, distinguished edited speech from silence, and checked `audio.seconds` and `audio.delta_seconds` with `timing.py --audio`. A variation correctly combined `--legacy-cues --partial --cache-only`, counted four seconds left in a nine-second video after three seconds of speech and two seconds of silence, and left the full duration unknown. These simulations cover Codex.

After initial setup, run `uv run --offline tests/check_kokoro.py` to exercise real cold, pause-only and single-edit renders. Run the model-free suite for stale or damaged recordings, output recovery, video overlap, voice and pronunciation changes, and gaps. In a local browser, verify search, section and cue seeking, skipped material, pronunciation edits and playback with no network requests. Check an unchanged full script twice. After a one-event edit, compare the WAV before and after the affected sample range and verify all later offsets move by the same frame count. Preserve live timing observations separately.

## Synchronized slide review

> I've changed just the figure for my @demo..reveal buildup and one of the pauses in my mostly unfinished deck. Can we reopen the same local preview at this passage, see the actual slides, rehear the reveal and scrub back into a looping video without generating new speech? What happens if the play cue is missing?

The audio-only guide led a clean Codex session to rebuild the live deck and inspect it separately. With the synchronized guide, a fresh session selected the same private folder with `--marp --cache-only`, explained how to return to the edited passage, and distinguished a pending manual trigger from a movie starting on entry. A variation with a legacy, partially migrated deck used `--legacy-cues --mixed-notes --partial`, described cache misses and paused resume, identified a subtotal and explained why the HTML alone was insufficient. These evaluations cover the workflow in Codex.

- Run `node --test tests/playback.test.mjs` for frame boundaries, simultaneous actions, skipped slides, missing cues, movie timing and CSS entry effects.
- Run `uv run tests/check_player.py` with local Marp, FFmpeg with libx264 and a Chromium browser. Set `CHROME_PATH` if needed. The test uses synthetic PCM, renders a local movie, checks forward and reverse seeks, visible warnings and gap navigation, and reloads the player after edits that move both passage and clip offsets. It checks audio-only fallback and watches for network requests.
- For a real regression, rebuild a full historical talk and an unfinished draft from cache with `--marp`. Compare the WAV hashes with the audio-only runs. Seek to every recorded passage and action using the sample offsets in `timeline.json`. Check slide position against `visual.slide_ids`, visible fragments on either side of a cue, movie offsets after looping and at the end, a live transition, animation position on rewind, missing triggers, media loading and network requests. Use the outer browser page to poll the slide frame, where scripts are disabled.

The historical talk passed 116 distinct position checks and the partial draft passed 15. All five triggered movies played and followed seeks. The six missing manual triggers in the archive and one in the draft stayed visible as warnings. These are local Chromium results, with no claim about other browsers or live pacing.

### Marp transitions

> There's a 900 ms Marp transition moving a picture from @closeup to @search with a separate reverse animation. Do I need to insert silence? Can I see it halfway through in our synchronized preview? How should scrubbing backward differ from selecting Previous and what happens if the browser cannot animate it?

The original guide left the midpoint, reverse navigation and fallback unspecified. A fresh Codex session located the midpoint at 450 ms, distinguished the recorded motion from the return animation, and explained both browser fallback and skipped passages. Use the browser test above to check motion of a named element, a delayed photograph reveal, forward and backward seeks, a paused reload, **Previous**, a built-in fade and recovery from a refused transition. For a production comparison, hold the live and preview animations at the same elapsed times and viewport size. Compare the moving element's position, size, opacity and rendered frames, including the end of the transition. Confirm the narration hash is unchanged.

### Local preview server

> Use presentation-planning. I'm revising my half-written Marp talk in Neovim. I want to listen, save a change to a paragraph or figure, then update in my browser. How can I do that on this machine, keep it out of Git, and keep listening if a rebuild fails? What if I just open the HTML?

At `efd3fa0`, a fresh Codex session read the skill and preview guide, selected an external static folder and required a terminal rebuild and reload. It could not offer the requested browser update. With the revised guide, a fresh session read the same two files and chose `preview`. It identified the ignored folder, incomplete coverage, manual and optional automatic updates, pausing to switch, recovery after a failed build and playback after stopping the server.

> Use presentation-planning. My archived deck has bare (advance) cues and preview/settings.toml. I changed a figure and want to watch just @demo..reveal with the cached speech and choose the browser myself. How do I double-check the timing later without Kokoro? What if a different deck already tracks preview/?

A separate Codex session read the skill, preview and timing guides. It used `preview @demo..reveal --legacy-cues --cache-only --no-open`, repeated the selector and legacy flag with `--config preview/settings.toml --audio preview/timeline.json` for timing, and chose a separate static output for the deck with tracked files. Other agent harnesses remain untested.

Run `uv run --no-project python -m unittest discover -s tests` for publication, watcher, cache, Git and HTTP checks. Run `uv run tests/check_server.py` with the same local browser and Marp dependencies as `check_player.py`. Verify the update controls, slide and movie positions, changed speech, a shifted pause, figure-only reuse, failed synthesis, switching during playback and the static file. On real decks, check the Git status before, during and after the session. Compare WAV hashes against the same scripts and settings. The historical talk passed 116 seeks and the current partial draft passed 31, including eight triggered movies across the two recordings.
