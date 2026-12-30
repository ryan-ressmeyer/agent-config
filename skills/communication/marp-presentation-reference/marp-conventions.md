# Slide Authoring in Marp

- [Per-slide unit](#per-slide-unit)
- [The title](#the-title)
- [The visual](#the-visual)
- [The spoken frame](#the-spoken-frame)
- [Marp basics and themes](#marp-basics)
- [Slide template](#slide-template)
- [Progressive reveals](#progressive-reveals-builds)
- [Animated figures and video controls](#animated-figures-videos)
- [Figure files](#figure-directory-convention) and [legibility](#figure-legibility--matching-render-to-display)
- [Writing spoken prose](#writing-spoken-prose)
- [Rendering the deck](#rendering-the-deck)

## Per-slide unit

A slide develops one unit of argument. Give it a short title, a visual when the claim calls for evidence or an explanation, and a spoken passage that supplies context and guides attention. A spoken passage can run across several reveals. Keep sources, controls, and qualifications that affect how the audience should interpret the evidence.

Draft and revise the title, figure, reveals, and spoken passage in any order. An exploratory figure or a few lines of speech can help work out how to make the argument.

## The title

Use the most specific short statement the evidence supports. A complete sentence often makes the clearest result title. Name what changed and in which direction. For an engineering contribution, say what the tool lets someone do. For a setup or unfinished experiment, name the particular task or comparison. A focused question works when the audience should consider the alternatives before a reveal.

| Too vague | More informative |
|---|---|
| How can we study vision? | Precise eye tracking enabled a large-scale LGN survey in awake macaques |
| Transmission dynamics | The LGN relays a smaller fraction of retinal spikes just after a saccade |
| Detector performance | The detector misses flashes shorter than 10 ms |
| Better spatial coding | In the model, stabilizing the image reduces spatial information per spike |

Aim for one line. Allow a second line or adjust the layout when shortening would change the meaning. A precise phrase can work for a method or comparison. “Measured and predicted firing rates” tells the audience what to compare without giving away the result.

### Visible text

Apply the same standard to bullets, captions, annotations and labels. Give the audience the quantity, units, conditions and reference needed to read each comparison. Use the figure's own labels when they already supply that information.

For example, “Improved by 20%” leaves both the measure and baseline open. “Median position error fell from 5 to 4 arcminutes after calibration” supplies both. These numbers are illustrative. Use values from the source when drafting. During a reveal, keep the conditions identifiable before stating the conclusion.

---

## The visual

Choose a primary visual that supports the slide's claim. Reuse supplied assets or generate figures with the supplied data and relevant source and renderer. Keep the figure source and existing controls available during revision. If inputs are missing, describe the visual in an author comment and name what is needed. Specify the data, axes, panels, annotations, and what the audience should notice first.

### Visual rules

- Give the audience spoken guidance for each axis, panel, or legend entry that they need to interpret.
- Adapt a published figure to the talk by cropping, relabeling, or recoloring it while preserving attribution and the information needed to interpret the evidence.
- **Build up complex figures** via progressive reveals (see below).
- **No red-green pairs. No 3D chart effects. No gridlines unless they carry meaning.**
- Mark missing data or assets in the draft. Keep figure content grounded in the evidence supplied.
- **Figures are centered by default.** The locked-in themes ship `section p:has(img) { text-align: center; }`, so a standalone image (or a row of side-by-side images on one line) centers without per-slide CSS. Do not add manual centering; do not left-align figures unless a slide deliberately needs it.
- **Never stretch images.** Aspect ratio must be preserved. On `<img>` tags, do not combine `width: X%` with `max-height: Ypx` — when the natural height at that width exceeds the max, the browser clamps height while leaving width fixed and the image is squished. Use `max-width` + `max-height` (with `width: auto; height: auto`) so both bounds preserve intrinsic aspect ratio. Canonical sizing for an inline image:

  ```html
  <img src="..." alt="..."
       style="max-width: 80%; max-height: 468px; width: auto; height: auto; display: block; margin: 0 auto;">
  ```

  Only one constrained dimension (`width: 80%` alone, or `height: 432px` alone) is also safe. Two constrained dimensions on `<img>` is the failure mode. Videos behave the same way in principle, but typically render at their intrinsic aspect ratio inside the box; still prefer `max-width` + `max-height` if a video aspect mismatch ever appears.

---

## The spoken frame

Draft what the speaker will say in `script.md` from the first authoring pass. A passage can start as a full spoken draft, a few sentences, or a `TODO:` that names the missing explanation. The speaker can set up a slide before revealing it, guide attention once it appears, and bridge to the next idea as they move on. Keep those transitions in the spoken prose. Retain delivery cues such as where to pause, a number to check, or when to mention a control.

For legacy decks that use inline notes, see [inline notes and compilation](SKILL.md#inline-notes-and-compilation) before adding a routed script block.

---

## Marp basics

A Marp file is a markdown document with YAML frontmatter that enables Marp rendering. Slides are separated by horizontal rules (`---`). Marp supports directives (front-matter and per-slide), HTML comments as speaker notes, and standard markdown with a slide-aware CSS layer.

### Minimal frontmatter

```markdown
---
marp: true
theme: flexoki-dark
paginate: true
math: katex
---
```

| Directive | Purpose |
|-----------|---------|
| `marp: true` | Required — enables Marp rendering. |
| `theme: flexoki-dark` | Locked-in house theme. Alternative: `flexoki-light`. Do not use `default`. |
| `paginate: true` | Page numbers. |
| `math: katex` | Enables KaTeX math rendering (for equations). |

### Locked-in visual style

The new-deck setup in `presentation-planning` supplies both Flexoki themes, the Inter woff2 files and the Marp configuration.

The presentation then has:

```
<presentation>/
├── themes/
│   ├── flexoki-dark.css
│   ├── flexoki-light.css
│   └── fonts/
│       ├── InterVariable.woff2
│       └── InterVariable-Italic.woff2
├── fonts -> themes/fonts
├── .marprc.yml          # registers themes/, enables allowLocalFiles
└── slides.md            # frontmatter picks flexoki-dark or flexoki-light
```

Keep `allowLocalFiles: true` in `.marprc.yml`. Marp embeds the theme CSS in the output document, so `./fonts/` must resolve beside the deck. The starter links it to `themes/fonts`.

### Picking a theme

- `flexoki-dark` — default. Paper-black background, base-200 text, 400-series accents. Best for projected talks in darkened rooms. Kinder to photographic figures and fluorescence microscopy.
- `flexoki-light` — paper (#FFFCF0) background, base-900 text, 600-series accents. Best for bright rooms and decks that will also be printed or shared as PDFs.

Swap themes by editing one line in frontmatter. Do not hand-edit palette values or author a per-talk theme. If the talk needs more semantic handles (e.g. `--rgc`, `--lgn`), define them in the slides.md `<style>` block using existing `var(--*)` references.

### Per-slide directives

```markdown
---
<!-- _class: dark -->
<!-- _backgroundColor: #000 -->

# Fluorescence image slide
```

Use sparingly. Apply classes only where the slide's content actually requires it (e.g., a dark background for a microscopy slide).

---

## Slide template

In `slides.md`, give the slide a stable ID and a title. A figure description can stay alongside the finished asset when it helps identify the source or record a design decision.

```markdown
---

<!-- _id: result -->

## [State the finding and its comparison]

<!-- @ FIGURE: Describe the visual, the source evidence, and what to look at first. -->
```

The corresponding `script.md` block can hold speech or a placeholder.

```markdown
## @result

TODO: Explain what the comparison tests and what the control tells us.
```

---

## Progressive reveals (builds)

### One reveal per slide

Duplicate a slide and add one visual element at a time. Give each duplicate a unique ID that stays stable through title changes. Use one inclusive script range when the same spoken passage spans the reveals.

```markdown
---

<!-- _id: time-course-line -->

## Receptive-field anisotropy around a saccade

<img src="assets/anisotropy-timecourse-line.svg" alt="Mean anisotropy around a saccade"
     style="width: 60%; height: auto;">

---

<!-- _id: time-course-interval -->

## Receptive-field anisotropy around a saccade

<img src="assets/anisotropy-timecourse-interval.svg" alt="The same trace with a shaded confidence interval"
     style="width: 60%; height: auto;">
```

```markdown
## @time-course-line..time-course-interval

The line shows the average elongation of the receptive fields before and after the saccade. @(->) The shaded band is the confidence interval around that average.
```

The compiler attaches the same text to both slides. This is one spoken passage with a reveal cue. The timing command also recognizes `@(advance)` and `@(→)`. Use `--legacy-cues` when timing an older script that used bare `(advance)` or `(→)`. Keep ordinary parentheticals as written in new scripts.

### CSS fragments and animated figures

A `<!-- @ BUILD: Reveal the confidence interval on advance. -->` comment records a planned reveal. It takes CSS and deck wiring to turn that plan into a working fragment. Use separate slides when the deck has no fragment behavior. If the figure needs continuous motion, render a video and use the playback controls below.

---

## Animated figures (videos)

For videos that should *play under speaker control* (not start automatically the moment the slide appears), the deck ships a small JS controller — `marp-video-controls.js` — copied alongside `themes/` and `.marprc.yml` when starting the deck. The slides template loads it via a `<script src="./marp-video-controls.js"></script>` tag at the bottom of `slides.md`, which passes through to the rendered HTML thanks to `options.html: true` in `.marprc.yml` and the `--html` flag in `build.sh`. It enables two HTML attributes on `<video>` tags:

| Attribute | Behavior |
|-----------|----------|
| `data-play-from-start` | Autoplay from frame 0 each time the slide becomes active. Pause + rewind when the slide goes inactive. Use when the speaker wants the video already running on arrival. |
| `data-play-then-advance` | Show frame 0 on entry. The next advance keypress on this slide *plays the video* (and is consumed — does not advance). The press after that advances normally. Going back resets the played flag. Use when the speaker wants to land on a still frame, deliver a setup line, then trigger playback at a deliberate moment. |

**Prefer `data-play-then-advance`** for any video the speaker introduces verbally. It collapses what would otherwise be two duplicate slides (one paused, one autoplay) into one slide.

### Markup

```markdown
---

<!-- _id: free-viewing-eye -->

## Eye movements in free viewing

<video src="assets/free-viewing-eye.webm" data-play-then-advance loop muted playsinline
       style="width: 80%; max-height: 468px; display: block; margin: 0 auto;"></video>
```

In `script.md`, `@(play)` marks the keypress within the spoken passage.

```markdown
## @free-viewing-eye

Watch the eye as the animal explores the scene. @(play) It settles briefly, then jumps to a new location.
```

Use `@(pause 2s)` for two seconds of silent observation. If a finite movie should finish before the next sentence, place `@(wait for video)` there. The timing tool counts only the part left after simultaneous speech and pauses. A looping movie needs an explicit observation interval.

Required attributes on the `<video>` tag:

- `muted` — required for programmatic playback under browser autoplay policy.
- `playsinline` — keeps the video inline rather than going fullscreen on some browsers.
- `loop` — usually wanted; the video keeps looping while the slide is shown.
- One of `data-play-from-start` or `data-play-then-advance`.

Inline `style="width: ...; max-height: ...; display: block; margin: 0 auto;"` is the canonical layout for `<video>` (videos render at intrinsic aspect ratio inside that box). For `<img>`, use `max-width` + `max-height` with `width: auto; height: auto;` instead — see "Never stretch images" in the Visual rules section above. The width and max-height keep the element sized correctly even if the resource is briefly unloaded.

### Sizing units — never use `vh`/`vw`

Marp's slide `<section>` is a fixed-size canvas (default **1280×720 px**, 16:9). The HTML renderer scales the whole slide as a unit to fit the browser. But `vh`/`vw` resolve against the **browser viewport**, not the slide — so an element styled `height: 65vh` re-sizes when the deck is opened on a different display while the slide canvas around it is scaled differently. The result: layout drifts between machines/resolutions.

Always size figures, videos, and other inline media with **px values matched to the 720 px slide height** (or `%` of an explicitly-sized parent). Reference conversions for the default 1280×720 canvas:

| viewport intent | px on 720-tall slide |
|---|---|
| 65vh | 468px |
| 60vh | 432px |
| 55vh | 396px |
| 50vh | 360px |
| 40vh | 288px |

If the deck overrides the canvas size via `theme` CSS (`@page { size: ... }` or a `section { width/height: ... }` rule), recompute against the overridden height. Percent widths (e.g. `width: 80%`) are fine — they resolve against the slide, not the viewport.

### Build wiring

The `presentation-planning` starter includes the following resources.

```
<presentation>/
├── themes/                    # locked-in visual style
├── .marprc.yml                # registers themes/, allowLocalFiles, html: true
├── marp-video-controls.js     # video controller — loaded by <script src> in slides.md
└── build.sh                   # marp-cli driver
```

`slides.md` ends with `<script src="./marp-video-controls.js"></script>`. Because `.marprc.yml` sets `options.html: true` and `build.sh` passes `--html`, marp-cli emits the `<script>` tag verbatim into `slides.html`, which loads the controller at runtime. The script is inert during PDF rendering. Editing `marp-video-controls.js` takes effect on the next deck reload — no rebuild step required.

### Common pitfalls

- **Selector by class only, never by element.** Marp wraps each slide in `<svg><foreignObject><section>…</section></foreignObject></svg>`, and bespoke applies `bespoke-marp-active` / `bespoke-marp-slide` to the `<svg>`, not the `<section>`. Selecting `section.bespoke-marp-active` matches nothing. The shipped controller already gets this right; do not "simplify" it.
- **Do not call `v.load()` before `v.play()`.** `load()` unloads the current resource, drops the element's intrinsic aspect ratio for one frame, and produces a visible layout reflow (video collapses to the HTML5 default 300×150, surrounding content shifts). `currentTime = 0` is sufficient.
- **The keydown listener uses capture phase.** Bespoke binds advance keys at the bubble phase on `document`. The controller registers with `{ capture: true }` and calls `stopImmediatePropagation()` to consume the press. Capture is required — bubble would arrive too late.
- **PDF export does not animate.** Videos play in `slides.html` only. The PDF shows the first frame.

---

## Figure directory convention

Place figure and video files in the deck's `assets/` directory next to `slides.md`. Use `uv run tools/slide_summary.py slides.md` to see slide IDs, titles, image alt text, and video filenames.

---

## Figure legibility — matching render to display

Declared font sizes in a matplotlib figure only land at their nominal size on the slide if the SVG renders at **1.0× scale** — i.e., the figure's native size in inches equals its on-slide display size. When that ratio drifts, fonts shrink or grow per panel and the deck looks inconsistent even though every script sets the same `fontsize`.

**Rule.** Pick a slide-width fraction for each panel and size both ends to match.

- Marp's default canvas is 1280 × 720 px = **13.333 × 7.5 inches at 96 dpi**.
- In the figure script: `figsize = (13.333 × width_frac, 13.333 × width_frac / aspect)`. Provide one helper (e.g. `slide_figsize(width_frac, aspect)`) and call it everywhere; do not hand-tune figsizes per panel.
- In `slides.md`: display the image with `style="width: <width_frac × 100>%; height: auto"`. Drop `max-height` on these panels — combining a width fraction with a pixel height clamp re-scales the SVG and undoes the alignment.
- Multi-panel layouts: set the flex/grid column width to the desired fraction and let the image be `width: 100%` of its column.

**Center font sizes in one place.** A shared style helper (e.g. `_slide_style.apply_dark_style()` invoked at the top of every render script) sets `rcParams['font.size']`, `axes.labelsize`, `xtick.labelsize`, etc. Default range that survives projector and lecture hall: **16 pt body, 18 pt axis labels, 15 pt ticks/legend.** Remove per-script `fontsize=` overrides so all panels inherit; only override locally for inset annotations.

**Pure-SVG scripts** (hand-written SVG, not matplotlib) follow the same idea: set the SVG `viewBox` width to `width_frac × 1280` and size text in those user units. These panels are the place where `width: %` + `max-height: Npx` *is* warranted (the SVG has a fixed aspect that may overflow the slide vertically) — leave the height clamp on them.

**Axis units stay consistent across the deck.** If most time axes are in milliseconds, every time axis is in milliseconds — converting one panel to seconds for a smaller number range creates a unit mismatch the audience has to translate mid-talk.

---

## Slide review

- Check that the title fits the rendered layout. Read the visible text without the notes. Can a viewer identify the contribution, comparison or finding at this point in the reveal?
- Check that the draft identifies the intended evidence. On a slide with a rendered figure, verify that the spoken passage guides the audience through the axes, panels, and controls it needs to interpret the result.
- Check that the spoken passage sounds natural and sets up reveals or transitions where they occur.
- After adding, moving, or removing slides, verify which IDs each script block covers. Check compiled notes for gaps and unexpected omissions.

## Writing spoken prose

`script.md` is what the speaker says aloud. The rhythms that work on a page often fail at a podium.

### Explain the comparison in speech

Listeners get one hearing. Use the extra sentences to explain what the speaker did and how the evidence supports the conclusion. Point to a feature by its meaning as well as its location. “On the right” helps when the listener also knows which trace to follow and why. Use “this” or “it” when the referent is obvious on first hearing.

For example, “You can see a big difference here. That tells us the tracker works better” leaves the listener to guess what improved. With three receptive-field maps from the same recording, the speaker might say the following.

> I used the same spikes and the same images for all three maps. On the left, I ignored eye movements. In the middle, I tracked the pupil relative to the reflection from the cornea. On the right, I tracked the lens reflection relative to that same spot on the cornea. Look at the width of the colored patch. It's narrowest on the right. Tracking the two reflections gave me the sharpest map of this cell's receptive field.

Give the measured difference and its units when the size of the effect matters. For a general audience, explain the scale with a familiar reference. Preserve comparisons, uncertainty and the distinction between what was observed and what a model predicts.

### Transitions and pace

A transition can state what the last result leaves unresolved. “Both cells fired more often after the eye moved. I still couldn't tell what fraction of the incoming spikes got through.” The next comparison now has a purpose.

When slowing down, separate the setup, observation and inference into sentences the speaker can say comfortably. Prefer commas and periods to stacked punctuation. Read the passage aloud with the figure in view. Replace any remaining instruction like “explain the effect” with the words the audience should hear, or mark the missing explanation with `TODO:`.

---

## Rendering the deck

Render any draft to check title overflow, figure sizing, layout, and speaker notes. Use a separate output basename for a render you want to compare with an existing one.

```bash
./build.sh           # compile the source, render PDF and HTML
./build.sh -o name   # override the output basename
```

`build.sh` runs the compiler and passes its output to Marp for HTML and PDF. Rendering the raw `slides.md` directly omits routed notes. Marp CLI discovers `.marprc.yml` for theme registration and local-file access.

### A build waiting on standard input

Every marp-cli invocation needs `--no-stdin`. marp-cli treats a non-TTY stdin as a markdown input source and waits for EOF before converting:

```
[ INFO ] Currently waiting data from stdin stream. Conversion will start after
         finished reading. (Pass --no-stdin option if it was not intended)
```

From an interactive terminal stdin is a TTY, so marp skips it and the bug never reproduces by hand. It bites when something hands the script an open pipe or socket on fd 0 that never closes — CI, an editor task, an agent harness. marp then waits forever: no Chromium child, no output written, 0% CPU, indistinguishable from a slow render. Because `build.sh` renders the PDF first and uses `set -e`, the hang always presents as "the PDF step is stuck."

Recognise it by `ls -l /proc/<pid>/fd/0` pointing at a `socket:` or `pipe:` instead of `/dev/null`. It **cannot** be fixed in `.marprc.yml`; `stdin: false` there is ignored. `build.sh` passes the flag already — add it to any ad-hoc marp-cli call too, e.g. when rendering a few slides to PNG for a layout check.

Render the affected slides after editing their content, asset sizing, or reveal order. Inspect the compiled notes after routing changes and the PDF or HTML when checking layout. Use HTML to check video playback and the intended keypress.
