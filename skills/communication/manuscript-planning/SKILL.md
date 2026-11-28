---
name: manuscript-planning
description: Use when the user explicitly invokes /manuscript-planning to plan, restructure, or audit a scientific manuscript from existing analyses and literature.
disable-model-invocation: true
---

# Manuscript Planning

Plan a paper with the user one decision at a time. The manuscript draft is the plan and the project's analysis records hold the results, so the session writes only to the draft and to analysis design docs. It keeps no separate plan file or journal.

The session serves three jobs: restructuring a draft after a new result, planning a new paper from existing analyses, and auditing the story of an existing draft.

## 1. Locate the paper

Read the project's CLAUDE.md and README for the manuscript source, the analysis layout, where analysis designs live, and the project's manuscript writing principles. Confirm that each path exists, because these pointers go stale. Check `git log` on the draft and the analysis records for recent changes. Identify the job from the request, and ask only if it is unclear.

**Complete when:** the manuscript file is found (or confirmed absent for a new paper), the analysis-record and design locations are known, the writing principles are read or confirmed absent, and the job is identified.

## 2. Gather the evidence

For each result in scope, collect:

- what it found, its caveats and status, and its source path (analysis record, saved output, figure statistics);
- where it sits in the draft (section, figure, line), or that it is absent;
- what prior work says. Search ANSA first (load `ansa-reference`), then search the web (load `web-research`) for precedents, conflicting results, and novelty challenges that ANSA lacks. Apply `scientific-claims-reference` when relating results to prior work.

Cite only papers a search returned, with an ANSA citekey or a DOI. List papers you expect but cannot find as unverified.

Take evidence from saved outputs, analysis records, and the draft. When a decision needs a number that no saved output provides, record it as a gap instead of computing it. Step 4 turns the gaps the user wants filled into analysis designs.

**Complete when:** every result in scope has its finding, caveats, source path, draft location, and literature position with citations, and every gap is listed: missing numbers, papers absent from ANSA, and draft text the results contradict.

## 3. Present the brief and the first decision

Present the evidence brief. List the open structural decisions by name only, for example "main storyline", "Figure 3's question", or "blank-screen result: main text or supplement". Then present the first decision with its options, your recommended answer, and the evidence behind it.

Structure past the current decision stays unproposed until the user settles the current one. A provisional figure layout, an outline, or fixes for later decisions all count as proposing it, so name those decisions in the list instead. When an option for the current decision would constrain a later one, name the later decision without answering it.

**Complete when:** the user has the brief, the named list of open decisions, and exactly one decision with options and a recommendation, and no file has changed.

## 4. Settle decisions one at a time

Wait for the user's answer. Apply the project's writing principles to every recommendation.

After each settled decision, edit the draft's structure to match: section headings, figure order and environments, the question each figure caption answers, and bullet placeholders where prose does not exist yet. For a new paper, create the skeleton at the project's manuscript location after the first settled decision. Leave existing prose in place, and mark prose that no longer fits with a comment in the draft's format that says why.

When a decision needs a new analysis or control, agree on its question and logic with the user, then write the design where the project keeps analysis designs. Implementation runs later through the project's analysis workflow, outside this session.

Then present the next decision as in Step 3.

**Complete when:** each settled decision appears in the draft or in a design doc, and the user has the next decision or has chosen to stop.

## 5. Close

Summarize the settled decisions with file paths, the decisions still open, the analysis designs written, and the papers to add to ANSA (suggest `/ansa-literature-review`).

**Complete when:** the user has that summary.
