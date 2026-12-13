---
name: paper-summarize
description: Use when a paper in ansa needs to be read and summarized using the QLMRI framework (Questions, Logic, Methods, Results, Inferences), or when re-summarizing a paper already in ansa.
---

# Paper Summarize

## Overview

Read a paper that lives in the ansa knowledge graph and write a structured QLMRI summary to its **scratchpad** (`PUT /api/papers/{id}/scratchpad`). One paper at a time, interactive — the user should be learning alongside the agent.

This skill no longer touches `references/<id>/`, `index.yaml`, `references.bib`, or any per-paper folder. The scratchpad markdown blob *is* the summary.

Load `ansa-reference` for remote, paper, storage, scratchpad, identifier, and related-work conventions. Load `scientific-claims-reference` when evaluating the relationship between reported results and author inferences. The QLMRI framework and artifact requirements remain part of this workflow.

## When to Use

- User points at a paper UUID, citekey, or title and wants a QLMRI summary.
- User wants to re-summarize a paper already in ansa (e.g. after a verify/rekey).
- A paper exists in ansa but its scratchpad is empty or only contains the auto-stub.

## ANSA access

Use the configured remote and current CLI/API surface described by `ansa-reference`. Resolve the active remote rather than hard-coding a URL when the CLI can use its configuration.

## Workflow

### Step 1 — Resolve the paper

Resolve a UUID, citekey or DOI and request the source references in the same call. Default lean reads omit `text`.

```bash
ansa paper get vaswani2017attention --fields citekey,title,year,journal,doi,abstract,pdf,text,text_status
```

For fragments, ambiguous identifiers or older servers, follow `ansa-reference`. Confirm citekey or title matches with the user. After a match, use its UUID; for a fallback `node get`, request the same fields.

**Complete when:** the paper's UUID, citekey and title are confirmed and the source references have been requested explicitly.

### Step 2 — Resolve the paper text

`properties.text` and `properties.pdf` are **`file_ref` dicts** (`{kind, path, managed_by_plugin}`), not raw content — they name a storage path. Fetch via the storage API. Try sources in this order:

1. **Extracted text** — use `client.get_file(*ref["path"].split("/", 2))` with `ref = properties["text"]` and decode as UTF-8. `text_status` distinguishes OCR (`done`) from embedded text (`extracted-text`).
2. **PDF** — if the sidecar is missing or unusable, fetch `properties.pdf` the same way and read the PDF. Use the stored path rather than reconstructing it from the citekey.

If neither is present, stop and tell the user — `pdf-retrieve` and `paper enrich --ocr` are the upstream fixes, not this skill's job.

Use the returned metadata and `ansa neighbors <UUID> --edge authored_by --direction out --fields name` for the citation. Order authors by edge position.

**Complete when:** you have read the entire paper and checked the citation metadata, or reported a missing source and stopped.

### Step 3 — Check the existing scratchpad

```bash
ansa paper scratchpad <UUID>
```

The route auto-stubs `# <citekey> — <title>\n\n` on first GET. If the body is just the stub (or empty after the stub), overwrite freely in Step 5. If it contains real content (prior summary, human notes), surface it to the user and ask before overwriting — the PUT is a full overwrite, not a merge.

**Complete when:** you have identified a stub or obtained permission to replace existing content. Otherwise preserve it and stop.

### Step 4 — Draft the QLMRI summary

Render this markdown, filling each section from the paper text. Keep section order; don't rename headings. The first heading is `# <citekey> — <short title>` so it lines up with the auto-stub.

```markdown
# <citekey> — <short title>

## Citation
Full citation, APA-ish, with DOI.

## Subject / Preparation
Species (genus species if known), preparation, age/sex/strain if relevant.
Computational work: "Computational model" / "Simulation" + framework details.
Multiple subjects: list all.

## Questions
- What specific questions does this paper address?
- Frame as the authors frame them.

## Logic
- Reasoning structure / hypothesis.
- Predictions that follow.
- What would falsify it.

## Methods
- Key experimental/computational methods.
- Sample sizes, statistical approaches.
- Stimulus parameters, recording methods, model architecture — whatever is central.

## Results
- Key findings with effect sizes and statistics where reported.
- Distinguish primary findings from secondary/exploratory.
- Reference figure numbers for key results (e.g. "Fig. 3B").

## Inferences
- What do the authors conclude?
- Are the conclusions supported by the data?
- Note overclaims or caveats the authors acknowledge.

## Key Figures
Reference figures by number with one-line captions. (No filesystem embeds — the scratchpad is a single markdown blob; figure assets live elsewhere if they exist at all.)
```

**Rendering notes.** The scratchpad renders through the same markdown pipeline as
notes: inline `$…$` and display `$$…$$` LaTeX render as math — use it freely for
a quantitative paper. If you reference *another* node (a related paper, a theme),
link it as `[<citekey-or-label>](/nodes/<uuid>)`, never a bare `` `citekey` `` —
same node-link convention as `theme-synthesize`.

**Complete when:** every required heading is present, findings are tied to the paper and interpretation is distinct from results.

### Step 5 — Write the scratchpad

Use the same noninteractive command locally and remotely, then compare the returned body with the draft:

```bash
ansa paper set-scratchpad <UUID> --body-file /tmp/qlmri-<UUID>.md
ansa paper scratchpad <UUID>
```

**Complete when:** the saved body matches the draft, including all headings, or a write or verification failure has been reported.

### Step 6 — Present and discuss

Show the rendered summary to the user. Ask:

- "Does this accurately capture the paper? Anything to correct or add?"
- If the user wants to tag/group this paper (status, topic, reading-list), that's a `collection` workflow — suggest the user run `/ansa-literature-review`. The scratchpad itself is just the QLMRI body.

**Complete when:** the user has seen the summary and can correct it or choose a next action.

### Step 7 — Surface related papers

Use the title, citekey and year returned by similarity search without fetching every hit:

```bash
ansa paper similar <UUID>
```

For citation neighbors, follow `cites` edges through the current neighbors or edge-list interface described by `ansa-reference`. Unresolved DOI-bearing references may appear as `cite_candidate` nodes.

**Complete when:** the user has seen the relevant semantic and citation neighbors or knows why they are unavailable.

## Rigor Requirements

- **Distinguish claims from evidence.** "Authors claim X" vs "Data show Y" when they diverge.
- **Note sample sizes.** N animals, n neurons/trials/subjects.
- **Report statistics.** p-values, effect sizes, confidence intervals when available.
- **Flag concerns.** Marginal significance, missing controls, overclaims, circular analyses.
- **Capture subject details.** Species, strain, age, sex, preparation.
- **For computational papers:** Note model assumptions, parameter choices, validation approach.

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Summarizing the abstract instead of the full paper | Read all sections — results often diverge from abstract framing. |
| Missing subject/preparation details | Always check Methods for species, strain, preparation. |
| Accepting author conclusions uncritically | Compare Results to Inferences — note any gaps. |
| Skipping statistics | Include p-values, N, effect sizes where reported. |
| Overwriting a human-edited scratchpad without asking | GET first; only overwrite the auto-stub silently. |
| Trying to read `references/<id>/...` files | Those don't exist anymore. Everything is HTTP against the ansa remote. |
