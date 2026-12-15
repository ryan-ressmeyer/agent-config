# Style Guide Evaluations

Model and harness for automated comparisons were `openai-codex/gpt-5.6-sol` in pi print mode with a clean session. The current-state skill was loaded from `HEAD`; the proposed skill was loaded from the working tree.

## Colon bridge in manuscript prose

### Baseline

Prompt asked for a manuscript edit of the visual-neuroscience paragraph supplied during development.

The current skill retained this construction.

> Interpreting these correlations presents an identifiability problem: when arousal, movement, and retinal input covary, regression cannot separate their contributions.

A second natural baseline occurred in the development conversation. The current skill produced, “Your example supports keeping colon use as a strong default prohibition: split the claim and explanation into separate sentences unless the colon introduces material that genuinely reads better as a list or compact definition.”

Result was **fail**. A colon connected a complete claim to its explanation or elaboration.

### Proposed

The proposed skill rewrote the supplied paragraph without a colon bridge. A focused variation produced, “The interpretation is structurally limited because movement and retinal input covary.”

Result was **pass**.

## Necessary scientific conditions

### Prompt

Edit a result reporting an 18% V1 response increase restricted to awake, high-pupil trials in layer 2/3 excitatory neurons, absent under anesthesia, and estimated with a hierarchical repeated-measures model.

### Baseline

The current skill preserved the conditions but converted some restrictions into categorical absence statements.

Result was **pass with risk**. The edit did not delete the conditions, but its wording was more categorical than the source.

### Proposed

The proposed skill retained the population, state, effect size, anesthesia comparison, and model specification without increasing certainty.

Result was **pass**.

## Technically defined vocabulary

### Prompt

Edit prose in which `novel` means not previously presented and `robust` means insensitive to four prespecified model alternatives. Remove empty promotional language.

### Baseline

The current skill removed both defined terms along with the promotional language.

Result was **fail**. It treated technically defined vocabulary as blacklisted filler.

### Proposed

The proposed skill retained `novel` and `robust`, preserved the four-model qualification, and removed `powerful`, `groundbreaking`, and `highly important`.

Result was **pass**.

## Paragraph architecture

### Prompt

Edit a passage that mixed a locomotion-related V1 result, image-acquisition details, and interpretation. Preserve all claims. The prompt did not request a particular paragraph structure.

### Baseline

The current skill combined all three functions in one paragraph.

Result was **fail**.

### Proposed

The first proposed wording also combined the material. The manuscript reference was sharpened to prohibit unrelated acquisition details inside a results paragraph. On rerun, the output separated findings, methods, and interpretation into three paragraphs.

Result was **pass after refinement**.

## Scope checks

- The manuscript reference allows necessary roadmaps rather than treating all structural guidance as meta-commentary.
- Colon restrictions do not prohibit ratios, clock times, formal definitions, or compact lists when no clearer integrated sentence is available.
- Em dashes remain available for genuine parenthetical interruption and apposition.
- Evidence attribution and inferential scope remain authoritative in `scientific-claims-reference` rather than being duplicated here.

## Repetitive trailing subordinate and participial clauses

Model and harness: `openai-codex/gpt-6.3-astra` in `pi -p --no-session --no-extensions --no-mcp --no-context-files --tools read --thinking low --mode json` (clean ephemeral sessions via normal skill discovery). Claude Code and Codex were not run.

### Stacked trailing clauses (Methods)

Prompt asked to edit a four-sentence Methods paragraph containing four consecutive `main clause, which/-ing` sentences while preserving all technical details and numbers.

- **Baseline:** Loaded `style-guide/SKILL.md` and `references/manuscript.md`. Replaced `, which` with `, equivalent to` and `, introducing`, and kept `, leaving`, leaving 3 of 4 sentences ending in comma-tacked tails (two consecutive) with all four starting with a main clause or `For subsequent analyses`. Result: **fail**.
- **Proposed:** Loaded `style-guide/SKILL.md`, `scientific-claims-reference/SKILL.md`, and `references/manuscript.md` (`co-editor` remained inactive). Eliminated both `, which` clauses and `, giving`, fronting `Because` in sentence 2 and integrating sentence 3 while preserving all numbers and details. No two consecutive `main clause, which/-ing` sentences remained, though sentence 1 retained `, equivalent to` and sentence 2 appended `, biasing`. Result: **pass** (minor residual trailing tail).

### Colon-bridge replacement

Prompt asked to edit two colon-bridged manuscript sentences (`The analysis has a structural problem: movement and retinal input covary. Another limitation remains: eye speed drops near the edge of the screen.`) without changing meaning.

- **Baseline:** Loaded `style-guide/SKILL.md`, `scientific-claims-reference/SKILL.md`, and `references/manuscript.md`. Removed both colons but reproduced the reference's former `, which` example verbatim (`Movement and retinal input covary, which creates a structural problem for the analysis.`). Result: **fail**.
- **Proposed:** Loaded the same files. Removed both colons without introducing `, which` (`Because movement and retinal input covary, the analysis faces a structural problem.`). Result: **pass**.

### Stacked trailing clauses variation (Discussion)

Prompt asked to edit a three-sentence Discussion paragraph ending in `, although`, `, as do`, and `, which` while preserving all claims and qualifications.

- **Proposed:** Loaded `style-guide/SKILL.md`, `scientific-claims-reference/SKILL.md`, and `references/manuscript.md`. Kept one trailing `, although` in sentence 1, fronted the anatomical caveat in sentence 2, and coordinated sentence 3 (`… was beyond the scope of this study but may be necessary …`), preserving all claims and qualifications. Result: **pass**.
