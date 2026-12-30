# Developing the Storyline

Use `storyline.md` to track the argument and where listeners learn each prerequisite. A short outline makes the order easy to review. Keep links to source passages, figures and scripts so drafting a section starts from the evidence behind the outline.

- [ABT core statement](#the-abt-core-statement)
- [Narrative arc](#the-arc) and [data dives](#the-data-dives)
- [Prerequisites](#stepping-stones--earning-the-prerequisites)
- [Order check](#order-check-anti-chronology)
- [Budgets and possible cuts](#budgets-and-possible-cuts)

## The ABT core statement

Before the arc, settle the one sentence the whole talk is making. Use Randy Olson's ABT pattern (via Crivellaro). **ABT is a structure of three roles, not a fill-in-the-blank with three fixed words.** The roles are what matters:

> **[Setup-what]** [shared context the audience already accepts] — **AND / SO** — **[Setup-why]** [why that context is important / what's at stake] — **BUT** [the conflict / gap / problem that makes this interesting] — **THEREFORE** [what the speaker did or concluded]

The Setup is two sub-clauses joined by an **explicit, audible conjunction** — never just a comma, never elision. The conjunction is what tells the audience "we are now moving from *what we're talking about* to *why it matters*," and that move is the load-bearing job of the Setup. Two conjunctions are admissible:

- **AND** — when the *why it matters* is an additional fact alongside the *what* (parallel relationship). This is the default.
- **SO** — when the *why it matters* is a consequence of the *what* (causal relationship). Use when SO reads more naturally than AND; do not weaken to a comma or a new sentence.

The Pivot should almost always be a literal **BUT** (or HOWEVER) — the audience needs an audible turn for the conflict to register. The Resolution should almost always be a literal **THEREFORE** (or SO, in its causal sense). Connectors are the audience's handrails through the sentence; do not file them off.

Example (from Crivellaro), canonical form:
> Bird egg shapes vary widely, AND this is thought to be driven by life-history adaptation, BUT we lack a global synthesis of how egg shape actually evolves, THEREFORE we analyzed 49,175 eggs across 1,400 species and found that flight capability is the primary driver of egg shape variation.

Same statement with a SO in the Setup, which can read more naturally when the "why it matters" clause is a *consequence* of the "what" rather than a parallel fact about it:
> Bird egg shapes vary widely, SO understanding what drives that variation tells us how life history shapes morphology, BUT we lack a global synthesis, THEREFORE we analyzed 49,175 eggs across 1,400 species and found that flight capability is the primary driver.

The Pivot is where the attention is. If removing the BUT leaves a sensible sentence ("Bird egg shapes vary widely, and this is driven by adaptation; we analyzed eggs"), the talk has no conflict and will not hold the audience.

A well-formed ABT should:
- Be easy to say aloud as a single thought.
- Have exactly one Pivot (one BUT / one turn).
- Have a Setup that does *both* jobs: establish shared context *and* make the stakes legible. A Setup that only states the *what* without the *why it matters* is the most common ABT failure — the audience accepts the context but doesn't yet care about it, so the Pivot lands on no one.
- Restate the Frame's core message — but with the shared context, the stakes, and the conflict made explicit.

---

## The arc

Organize the evidence around the problem the speaker tackled and what the work established. The following beats can take very different amounts of time.

| Beat | What it accomplishes |
|------|----------------------|
| Hook | Give the audience a problem they can recognize or experience. |
| Conflict | Show what the existing explanation or method cannot yet do. |
| Research aim | Say what the speaker set out to build, measure or test. |
| Resolution | Let the audience follow the evidence for each contribution. |
| Meaning | Return to the opening problem and explain what the work changes. |

### Introducing the speaker's work

In a defense or job talk, make the move from prior work to the speaker's own work audible. State the aim in the first person using concepts the audience already understands. For example, “I wanted to measure where each neuron was sampling the image as the animal moved its eyes.” A specific research question can serve the same purpose. Use a separate slide if the audience needs time to consider it.

### Section headings

Read the headings in order. Someone scanning the outline should be able to describe the contributions. For engineering work, connect the method to the capability it enabled. For empirical work, state the relationship observed. Identify a prediction as such.

A research question can guide the choice of evidence. Put it on screen when asking it helps the audience make a prediction or understand a decision. “Does transmission still drop if we change the picture while the animal holds its gaze steady?” sets up a comparison. “How does vision work?” leaves the experiment unspecified. When the outcome is open, name the test or the alternatives.

### The data dives

A data dive develops the evidence for one claim. Use one or several passages depending on what the audience needs to see. A simple result might need one comparison. A claim about a measurement method might need an apparatus diagram, a worked example, a control, a population result and a limitation.

- Establish why this measurement or comparison was needed.
- Identify the actual source material. When adapting a talk, find the earlier script, figures and sequence of reveals together. When adapting a manuscript, locate the corresponding methods, captions and controls.
- Reconstruct the explanation. How was the observation made? What is held constant? How does the listener read the axes? Which comparison changes the interpretation? Keep the parts needed to answer those questions.
- State the result in a sentence the listener could repeat. This sentence summarizes the reasoning the audience has just seen. It cannot replace the walkthrough.
- Name the observation, unresolved alternative or new capability that motivates the next step.

Organize dives by what they establish. Split a dive when the next result answers a new question. A series of reveals or several checks of the same interpretation can belong together. In a long argument, add a point where listeners can rejoin.

### Between-dive recovery

At each transition between dives, the audience will have zoned out at least partially. Design a brief return to the big picture. Options (use the principle; don't fetishize the device):

- A single sentence that names where you are in the argument.
- A reused schematic, if the talk is long and has clearly separable sections.
- A return to the driving question on screen.

**Do not** insert a recurring "home slide" mechanically in a short or single-thread talk — it will feel templated. Judge by whether a zoned-out listener at this transition would actually need it.

---

## Stepping stones — earning the prerequisites

From the Frame's Build list, every concept must be introduced as **forward motion** in the narrative, not as a static Background slide.

### Pattern to avoid

> Slide 3: "Background: The visual hierarchy" — a schematic of LGN → V1 → V2 → MT, with bullet points about each area.

This is a foreign object. The audience does not yet know why they should care. The information will not stick.

### Pattern to use

Introduce the visual hierarchy *at the moment the talk needs it*, in the service of the question:

> “Signals travel from the retina through the LGN to visual cortex. If an LGN neuron fires less often, it could be receiving fewer spikes from the retina, or relaying a smaller fraction of them. We need to measure both sides of that connection.”

Now the audience has the hierarchy they need, framed as a claim the speaker is about to interrogate. The concept is earned.

### Writing the stepping-stone plan

For each concept on the Build list, specify:

- **Where** in the arc it gets earned (which beat, which dive).
- **How** it is framed as forward motion (what claim is being set up by introducing it).
- **Verbal form** — the sentence the speaker says when the concept enters.

If you cannot write a forward-motion framing for a prerequisite, it is a sign either (a) the concept isn't actually needed, (b) the core message is too ambitious for the audience, or (c) the narrative order needs to change to put a different concept first.

---

## Order check: anti-chronology

The lab-notebook order ("we did X, then Y failed, so we pivoted to Z, which gave us these results") is the default narrative shape an LLM or an inexperienced speaker will produce. It is the single most common failure mode in scientific talks.

### Checklist

- Can the audience recognize the problem from the opening example, demonstration or question?
- How soon can the audience see the first piece of evidence? Check the timing when the passage is drafted.
- Are the data dives ordered by **logical dependency** (each builds on the previous claim), or by **chronological order** (the order they were produced in the lab)?
- Does the talk end with **the implication of the core message**, or with "Future Directions"?

If any answer is wrong, the order needs rework. Kenny's framing: a speech is a film trailer, not a précis — it reveals the subject matter and mood, not the plot in order.

---

## Budgets and possible cuts

Record only budgets that help the user compare priorities. Keep the source of each number visible. Mark any limits the user set, any estimates based on actual words, and any measured rehearsal times separately. An unfinished section can still have a target.

If a section runs long, identify what must remain for its conclusion to be justified. For instance, a second example might be optional, while the control that rules out a competing explanation is essential. List the shorter alternative and its cost for review. Keep the complete version available until the choice is settled.

## Signals the Storyline is not done

- ABT has more than one BUT, or no BUT.
- Any prerequisite from the Frame's Build list has no home in the stepping-stones table.
- A conclusion appears without the comparison or control needed to justify it.
- Dives are ordered chronologically.
- The Meaning beat is "Future Directions" with no restatement of the core message.
- In a first-person research talk the audience cannot distinguish what the speaker contributed from what was already known.
- The section headings could be exchanged between projects without anyone noticing.

Bring unresolved choices to the user. Try a passage or a figure to clarify them when useful.
