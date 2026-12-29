# Presentation planning evaluations

Maintainer scenarios for the workflow and the Marp reference. Run each pair in a fresh context, with the skill explicitly loaded and the request treated as a simulation. Ask for the next action, timing evidence, decisions left to the user and references consulted. Keep these prompts out of the runtime instructions.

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
