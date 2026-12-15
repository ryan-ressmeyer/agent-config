# Manuscript Style

Read this reference when drafting or editing scientific manuscripts. It supplements the shared rules in `../SKILL.md`. Use `scientific-claims-reference` for evidence attribution, causal scope, uncertainty, generalization, and consensus claims.

## Priorities

Preserve scientific meaning before improving style. Give the reader the definitions, premises, methods, qualifications, and quantitative evidence needed to follow the argument. Then improve logical structure and concision. Never delete a necessary condition or limitation merely to shorten a sentence.

## Sentence construction

- Put the grammatical subject and main verb early.
- Avoid long introductory modifiers that force readers to reinterpret the opening after reaching the main clause.
- Keep modifiers near the words they qualify.
- Prefer one main action or claim per sentence. Split a sentence that combines the question, method, result, and interpretation.
- Prefer sentences that can be understood in one reading. Sentence length is not itself the target.
- Use a longer sentence when it expresses a comparison, dependency, or qualification more clearly than several short sentences would.
- Vary clause structure as well as sentence length across neighboring sentences and adjacent paragraphs, without stacking fragments or producing a sequence of equally weighted short statements. Putting the main verb early does not mean ending sentence after sentence with a comma-tacked subordinate or participial clause (`, which`, `, where`, `, whereas`, `, although`, `, as`, or `, -ing`). A single such sentence is fine; when two or more cluster nearby, break the pattern by splitting into two sentences, fronting a brief condition or contrast, integrating a restrictive modifier, or coordinating the actions.

### Colons

Do not use a colon to connect a complete claim to its explanation, consequence, qualification, interpretation, or elaboration. This construction turns the material after the colon into an appended clause and often conceals a run-on sentence.

Avoid constructions such as these.

> The analysis has a structural problem: movement and retinal input covary.

> One rule applies: split the claim and explanation into separate sentences.

State the relationship directly instead.

> Because movement and retinal input covary, the analysis faces a structural problem.

> Split the claim and explanation into separate sentences.

Use a colon only when it is difficult to avoid without reducing clarity. Legitimate cases include a compact list introduced by a complete clause, a formal definition, a ratio, a clock time, or comparable technical notation. Prefer an integrated sentence when a list is short.

### Em dashes

Em dashes are acceptable for a genuine parenthetical interruption or apposition when commas or parentheses would obscure the sentence. Do not use them for dramatic pivots, false contrasts, or repeated emphasis. Avoid stacking more than one parenthetical interruption in a sentence.

## Paragraph architecture

- Give each paragraph one main idea.
- Open with the paragraph's reason or main claim. Do not turn it into a slogan or pull quote. A Methods paragraph opens with the purpose of the step ("To identify units with atypical response properties, we…") before the procedure or equation.
- State the general pattern before its exceptions.
- Arrange supporting sentences so that each follows from the previous sentence. In Methods, describe the procedure before its outcome.
- Give the reason for each nonobvious methodological choice in a clause. If you do not know the reason, ask the author instead of inventing one.
- End each Results section, and each Results paragraph that reports a finding, with a plain sentence stating what the reader should take from it, then stop. State an interpretive takeaway with its qualification instead of omitting it. Do not end on a limitation, a generic caveat, or a restatement.
- Qualify the claim where you make it. Cut closing disclaimers about claims you never made. Put fitting assumptions with the method.
- Split a paragraph when its sentences no longer support the same controlling idea.
- Do not place an unrelated acquisition or preprocessing detail inside a paragraph about a biological result. Keep methods, findings, and interpretation in separate paragraphs unless the methodological detail directly supports the paragraph's claim.

Reading the topic sentences in sequence should reveal the argument's progression. This is a diagnostic rather than a rigid template.

## Concision without under-explanation

Remove dispensable words, repeated premises, editorial intensifiers, and procedural narration. Preserve information that readers need to understand what was measured, under which conditions, and how the evidence supports the claim.

Leave out:

- what a standard reader in the field assumes;
- implementation details and code-level edge cases a reader can recover from the methods or code;
- statements of what was not done, unless a reader would otherwise assume it was;
- answers to objections no reader is likely to raise;
- restatements of figure contents or of numbers reported in another section.

An occasional roadmap is appropriate when a long or technically dense section would otherwise be difficult to navigate. A roadmap must identify a real sequence or distinction. Do not use it merely to announce that text follows.

## Section functions

- **Results** report this study's findings. Acknowledge established prior work in one sentence so a known finding is not presented as new, and save detailed comparison for the Discussion. Name each method in a clause and point to Methods instead of defining procedures or statistics inline.
- **Methods** give what a reader needs to interpret the results. State inclusion criteria in one sentence where possible. Move derivations and parameterization details to supplementary material or leave them out.
- **Discussion** makes an argument instead of summarizing papers in sequence. Summarize a prior study by what it did, what it predicts for this work, and the gap that remains. Do not repeat numbers from Results. State a limitation together with what it does and does not affect, and do not end a paragraph on it.
- **Figure captions** state what is shown, the panel key, and the takeaway. Put selection, normalization, and fitting procedures in Methods unless the reader needs them to read the panel.
- **Cross-references** name the section, figure, or panel ("Methods, Receptive-field mapping"; "Fig. 3B"), not "below" or "in detail later".

## Scientific conventions

### Tense

- Use past tense for procedures and observations from the completed study.
- Use present tense for the contents of figures and tables and for conclusions presented as currently supported.
- Keep tense stable within a passage unless the time or epistemic status changes.
- Follow journal conventions when they differ.

### Terms, labels, and symbols

Apply "Prefer plain words to terms" in `../SKILL.md`. In manuscripts:

- When Results precede Methods, a term defined only in Methods is undefined where Results first use it.
- Minimize abbreviations coined for a single manuscript. Define one only when it recurs enough to reduce rather than increase cognitive load. Prefer the full term when an abbreviation appears only a few times or competes with an established meaning.
- Give each symbol one meaning, and define a symbol only when an equation or later sentence uses it.
- Use verbs that name the operation performed. A contour computed from a map was defined or found, not drawn; a quantity computed from a model was estimated, not measured.
- Do not imply a classification the analysis has not established. "Other Magno units" asserts that the group being compared is Magno.

### Specific terminology

- Name the organism, preparation, population, cell type, or assay when `in vivo` or `in vitro` would hide information relevant to interpretation.
- Distinguish changes to DNA from amino-acid substitutions in the encoded protein.
- Use `participant` for people enrolled in research unless a more specific term is required by the study or reporting standard.
- Use sex and gender terminology that matches what the study measured. Preserve categories reported by the source and identify measurement limitations when relevant.
- Reserve `prove` for formal mathematical proof. Describe empirical evidence as supporting, contradicting, constraining, or changing confidence in a claim.

### Quantitative prose

Report the quantities needed to evaluate the result. Depending on the analysis, these may include effect sizes, uncertainty intervals, sample sizes, test statistics, exact probability values, model comparisons, and figure references. Name the statistical method when it is not already clear from nearby text.

Do not use `significant` as a substitute for reporting the effect or statistical evidence. Avoid treating a thresholded probability value as a measure of scientific importance. Apply `scientific-claims-reference` when deciding what inference the design and analysis support.

## Source

This guidance incorporates selected recommendations from Frederic D. Bushman's *Improving Your Scientific Writing*, version 67, especially its sections on editing sentences and paragraphs, scientific papers, usage, and writing and thinking. The source PDF is stored at `../source/scientificwritingv67.pdf`. Recommendations that are dated, discipline-specific, policy-dependent, or inconsistent with current statistical and inclusive-language guidance were not adopted.
