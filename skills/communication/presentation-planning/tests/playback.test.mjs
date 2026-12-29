import assert from "node:assert/strict";
import test from "node:test";
import MarpPlayback from "../scripts/speech/playback.js";

const fragmentState = "data-bespoke-marp-fragment";
const activeSlide = "bespoke-marp-active";
const controlledVideos = "video[data-play-from-start], video[data-play-then-advance]";

function element(selectors = {}) {
  const attributes = new Map();
  const classes = new Set();
  return {
    classList: {
      add: (value) => classes.add(value),
      remove: (value) => classes.delete(value),
      contains: (value) => classes.has(value),
      toggle: (value, on) => (on ? classes.add(value) : classes.delete(value)),
    },
    getAttribute: (name) => attributes.get(name) ?? null,
    hasAttribute: (name) => attributes.has(name),
    setAttribute: (name, value) => attributes.set(name, value),
    querySelector: (selector) => selectors[selector]?.[0] ?? null,
    querySelectorAll: (selector) => selectors[selector] || [],
  };
}

function deck(specs, passages, ids = Object.keys(specs)) {
  const slides = Object.values(specs);
  const doc = element({ "svg[data-marpit-svg]": slides });
  const warnings = [];
  const playback = MarpPlayback.create(doc, ids, { audio: { sample_rate: 100 }, passages },
    (message) => warnings.push(message));
  const shown = () => Object.keys(specs).filter((id) => specs[id].classList.contains(activeSlide));
  return { playback, shown, warnings };
}

const cue = (slide_id, action, start_frame) => ({ slide_id, action, start_frame, end_frame: start_frame });
const row = (slide_ids, start_frame, end_frame, events = []) => ({ slide_ids, start_frame, end_frame, events });

function movie({ manual = false, duration = 4, loop = false, readyState = 4, src = "fixture.webm" } = {}) {
  const video = Object.assign(new EventTarget(), element(), {
    duration,
    loop,
    readyState,
    currentTime: 0,
    paused: true,
    playbackRate: 1,
    playCalls: 0,
    closest: () => null,
    play() {
      this.playCalls += 1;
      this.paused = false;
      return Promise.resolve();
    },
    pause() {
      this.paused = true;
    },
  });
  if (src) video.setAttribute("src", src);
  video.setAttribute(manual ? "data-play-then-advance" : "data-play-from-start", "");
  return video;
}

test("reconstructs exact-frame transitions, including simultaneous cues and final zero-frame cues", () => {
  const fragments = [element(), element(), element()];
  const { playback, shown } = deck({
    setup: element(),
    result: element({ "[data-marpit-fragment]": fragments }),
    last: element(),
  }, [
    row(["setup", "result"], 0, 200, [
      cue("setup", "next-slide", 110),
      cue("result", "fragment", 110),
      cue("result", "fragment", 110),
      cue("result", "fragment", 190),
    ]),
    row(["last"], 200, 200, [cue("last", "next-slide", 200)]),
  ]);

  playback.sync(1.099, true);
  assert.deepEqual(shown(), ["setup"]);
  playback.sync(1.1, true);
  assert.deepEqual(shown(), ["result"]);
  assert.deepEqual(fragments.map((item) => item.getAttribute(fragmentState)), ["active", "active", "inactive"]);
  playback.sync(1.9, false);
  assert.equal(fragments[2].getAttribute(fragmentState), "active");
  playback.sync(1.1, false);
  assert.equal(fragments[2].getAttribute(fragmentState), "inactive");
  playback.sync(2, false);
  assert.deepEqual(shown(), ["last"]);
  playback.sync(0, true);
  assert.deepEqual(shown(), ["setup"]);
});

test("can inspect a skipped slide while its cues stay outside the narrated timeline", () => {
  const fragment = element();
  const { playback, shown, warnings } = deck({
    first: element(),
    gap: element({ "[data-marpit-fragment]": [fragment] }),
    later: element(),
  }, [
    row(["first"], 0, 100),
    row(["gap"], null, null, [cue("gap", "fragment", 100)]),
    row(["later"], 100, 200, [cue("later", "fragment", 150)]),
  ]);

  assert.equal(playback.showSlide("gap"), "gap");
  assert.deepEqual(shown(), ["gap"]);
  assert.equal(fragment.getAttribute(fragmentState), "inactive");
  assert.equal(playback.sync(1, false), "later");
  assert.deepEqual(shown(), ["later"]);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@later.*fragment/i);
});

test("warns about differing slide counts without pairing IDs with the wrong SVGs", () => {
  const { playback, shown, warnings } = deck({
    first: element(),
  }, [row(["first"], 0, 100)], ["first", "missing"]);

  assert.equal(playback.sync(0, false), null);
  assert.deepEqual(shown(), []);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /1.*rendered.*2.*slide ID/i);
});

test("reports a timeline slide that does not exist in the rendered deck", () => {
  const { playback, shown, warnings } = deck({
    first: element(),
  }, [row(["absent"], 0, 100)]);

  assert.equal(playback.sync(0, false), null);
  assert.deepEqual(shown(), []);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@absent.*rendered slide/i);
});

test("ignores a cue that names a different slide from the current passage state", () => {
  const fragment = element();
  const { playback, warnings } = deck({
    first: element({ "[data-marpit-fragment]": [fragment] }),
    later: element(),
  }, [row(["first", "later"], 0, 100, [cue("later", "fragment", 50)])]);

  assert.equal(playback.sync(0.5, false), "first");
  assert.equal(fragment.getAttribute(fragmentState), "inactive");
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@later.*@first/);
});

test("starts automatic and cued movies at their scheduled offsets and rewinds on slide exit", () => {
  const automatic = movie();
  const manual = movie({ manual: true });
  const { playback } = deck({
    auto: element({ [controlledVideos]: [automatic] }),
    manual: element({ [controlledVideos]: [manual] }),
    end: element(),
  }, [row(["auto", "manual", "end"], 0, 900, [
    cue("auto", "next-slide", 200),
    cue("manual", "play", 300),
    cue("manual", "next-slide", 800),
  ])]);

  playback.sync(1, true, 1.5);
  assert.equal(automatic.currentTime, 1);
  assert.equal(automatic.paused, false);
  assert.equal(automatic.muted, true);
  assert.equal(automatic.playbackRate, 1.5);
  playback.sync(2.5, true);
  assert.equal(automatic.paused, true);
  assert.equal(automatic.currentTime, 0);
  assert.equal(manual.playCalls, 0);
  playback.sync(3.5, false);
  assert.equal(manual.currentTime, 0.5);
  assert.equal(manual.paused, true);
  playback.sync(3.5, true);
  assert.equal(manual.paused, false);
  playback.sync(4, false);
  assert.equal(manual.paused, true);
  assert.equal(manual.currentTime, 1);
  playback.sync(2.5, true);
  assert.equal(manual.currentTime, 0);
  assert.equal(manual.paused, true);
  playback.sync(3, true);
  assert.equal(manual.playCalls, 2);
  playback.sync(8, true);
  assert.equal(manual.paused, true);
  assert.equal(manual.currentTime, 0);
});

test("wraps looping video offsets and holds finite movies at their end", () => {
  const finite = movie({ duration: 2 });
  const looping = movie({ duration: 2, loop: true });
  const { playback } = deck({
    demo: element({ [controlledVideos]: [finite, looping] }),
  }, [row(["demo"], 0, 500)]);

  playback.sync(3.5, true);
  assert.equal(finite.currentTime, 2);
  assert.equal(finite.playCalls, 0);
  assert.equal(looping.currentTime, 1.5);
  assert.equal(looping.paused, false);
  playback.sync(0.5, true);
  assert.equal(finite.currentTime, 0.5);
  assert.equal(finite.paused, false);
});

test("keeps small playback drift from restarting or re-seeking the video", () => {
  const video = movie();
  const { playback } = deck({
    demo: element({ [controlledVideos]: [video] }),
  }, [row(["demo"], 0, 500)]);

  playback.sync(0, true);
  playback.sync(0.01, true);
  playback.sync(0.02, true);
  assert.equal(video.currentTime, 0);
  assert.equal(video.playCalls, 1);
  playback.sync(1, true);
  assert.equal(video.currentTime, 1);
  assert.equal(video.playCalls, 1);
});

test("seeks an initially unloaded movie to the latest requested offset when metadata arrives", () => {
  const video = movie({ duration: NaN, readyState: 0 });
  const { playback } = deck({
    demo: element({ [controlledVideos]: [video] }),
  }, [row(["demo"], 0, 500)]);

  playback.sync(0.7, false);
  playback.sync(2.1, false);
  assert.equal(video.currentTime, 0);
  video.duration = 4;
  video.readyState = 1;
  video.dispatchEvent(new Event("loadedmetadata"));
  assert.equal(video.currentTime, 2.1);
  assert.equal(video.paused, true);
});

test("withholds hidden fragment movies and pauses them when a seek hides the fragment again", () => {
  const fragment = element();
  const video = movie();
  video.closest = () => fragment.getAttribute(fragmentState) === "inactive" ? fragment : null;
  const { playback } = deck({
    demo: element({ [controlledVideos]: [video], "[data-marpit-fragment]": [fragment] }),
  }, [row(["demo"], 0, 500, [cue("demo", "fragment", 100)])]);

  playback.sync(0.5, true);
  assert.equal(video.playCalls, 0);
  playback.sync(1.2, true);
  assert.equal(video.playCalls, 1);
  assert.equal(video.currentTime, 1.2);
  playback.sync(0.5, true);
  assert.equal(video.paused, true);
  assert.equal(video.currentTime, 0);
});

test("reports a failed load and suppresses further play attempts", () => {
  const video = movie({ duration: NaN, readyState: 0 });
  const { playback, warnings } = deck({
    demo: element({ [controlledVideos]: [video] }),
  }, [row(["demo"], 0, 500)]);

  playback.sync(1, true);
  video.error = { message: "Missing media" };
  video.dispatchEvent(new Event("error"));
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@demo.*fixture.webm.*Missing media/);
  playback.sync(2, true);
  assert.equal(video.playCalls, 0);
});

test("warns about a controlled movie with no source URL", () => {
  const video = movie({ src: null, duration: NaN, readyState: 0 });
  const { playback, warnings } = deck({
    demo: element({ [controlledVideos]: [video] }),
  }, [row(["demo"], 0, 500)]);

  playback.sync(1, true);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@demo.*no source/i);
});

test("holds a movie at the recording endpoint even when asked to run past it", () => {
  const video = movie();
  const { playback } = deck({
    demo: element({ [controlledVideos]: [video] }),
  }, [row(["demo"], 0, 150)]);

  playback.sync(2, true);
  assert.equal(video.currentTime, 1.5);
  assert.equal(video.playCalls, 0);
});

test("locks entry animations to the active slide's local time during playback and seeks", () => {
  const animation = {
    animationName: "enter",
    currentTime: 0,
    playState: "running",
    pause() { this.playState = "paused"; },
  };
  const figure = element();
  figure.getAnimations = () => figure.classList.contains("anim-run") ? [animation] : [];
  const { playback } = deck({
    first: element(),
    demo: element({ "[data-anim-on-enter]": [figure] }),
  }, [row(["first", "demo"], 0, 500, [cue("first", "next-slide", 100)])]);

  playback.sync(1.75, true, 1.5);
  assert.equal(figure.classList.contains("anim-run"), true);
  assert.equal(animation.playState, "paused");
  assert.equal(animation.currentTime, 750);
  playback.sync(1.1, false);
  assert.equal(animation.currentTime, 100);
  playback.sync(0.5, false);
  assert.equal(figure.classList.contains("anim-run"), false);
  playback.showSlide("demo");
  assert.equal(figure.classList.contains("anim-run"), true);
  assert.equal(animation.currentTime, 0);
});

test("names the affected slide and still advances when View Transitions are unavailable", () => {
  const section = element();
  section.setAttribute("data-transition", JSON.stringify({ name: "focus", duration: "900ms" }));
  const { playback, shown, warnings } = deck({
    first: element({ section: [section] }),
    second: element(),
  }, [row(["first"], 0, 100), row(["second"], 100, 200)]);
  playback.sync(1.3, false);
  playback.sync(1.6, true);
  assert.deepEqual(shown(), ["second"]);
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /@first: transition unavailable.*browser lacks View Transitions/);
});

test("never animates over an omitted slide or into a gap", () => {
  const section = element();
  section.setAttribute("data-transition", JSON.stringify({ name: "focus", duration: "900ms" }));
  const { playback, shown, warnings } = deck({
    start: element({ section: [section] }),
    skipped: element(),
    after: element(),
  }, [row(["start"], 0, 100), row(["skipped"], null, null), row(["after"], 100, 200)]);
  playback.sync(1.1, true);
  assert.deepEqual(shown(), ["after"]);
  playback.showSlide("skipped");
  assert.deepEqual(shown(), ["skipped"]);
  assert.deepEqual(warnings, []);
});
