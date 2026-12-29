const MarpPlayback = (() => {
  const activeClass = "bespoke-marp-active";
  const fragmentAttribute = "data-bespoke-marp-fragment";
  const movieSelector = "video[data-play-from-start], video[data-play-then-advance]";
  const movieDrift = 0.25;
  const seekTolerance = 0.001;

  function entry(slideId, frame) {
    return { slideId, frame, enteredAt: frame, revealed: 0, movieStartedAt: null };
  }

  function timeline(passages, slides, warn) {
    const states = [];
    for (const passage of passages) {
      if (passage.start_frame == null) continue;
      const ids = passage.slide_ids;
      for (const id of ids) {
        if (!slides.has(id)) warn(`@${id} has no corresponding rendered slide.`);
      }
      let index = 0;
      let state = entry(ids[index], passage.start_frame);
      states.push(state);
      for (const event of passage.events) {
        if (!event.action) continue;
        if (event.slide_id !== state.slideId) {
          warn(`Playback cue names @${event.slide_id} while @${state.slideId} is active.`);
          continue;
        }
        const frame = event.start_frame;
        const slide = slides.get(state.slideId);
        if (event.action === "fragment") {
          if (state.revealed >= (slide?.fragments.length ?? 0)) {
            warn(`@${state.slideId} has a reveal cue without a rendered fragment.`);
            continue;
          }
          state = { ...state, frame, revealed: state.revealed + 1 };
        } else if (event.action === "play") {
          if (slide?.movies.length !== 1 || !slide.movies[0].manual || state.movieStartedAt !== null) {
            warn(`@${state.slideId} has a play cue without one pending controlled movie.`);
            continue;
          }
          state = { ...state, frame, movieStartedAt: frame };
        } else if (event.action === "next-slide" && index + 1 < ids.length) {
          index += 1;
          state = entry(ids[index], frame);
        } else {
          continue;
        }
        states.push(state);
      }
    }
    return states;
  }

  function stateAt(states, frame) {
    // Upper bound preserves report order when several actions share one frame.
    let start = 0;
    let end = states.length;
    while (start < end) {
      const middle = Math.floor((start + end) / 2);
      if (states[middle].frame <= frame) start = middle + 1;
      else end = middle;
    }
    return states[start - 1];
  }

  function controlMovie(video, id, warn) {
    const manual = video.hasAttribute("data-play-then-advance");
    const source = video.getAttribute("src") || video.querySelector("source[src]")?.getAttribute("src");
    let failed = false;
    let request;
    let target = { elapsed: null, playing: false, rate: 1 };

    function fail(error) {
      if (failed) return;
      failed = true;
      if (!video.paused) video.pause();
      warn(`@${id} could not play ${source || "video"}: ${error?.message || "media unavailable"}.`);
    }

    function apply(align) {
      if (failed) return;
      if (video.error || video.networkState === 3) {
        fail(video.error);
        return;
      }

      const { elapsed, playing, rate } = target;
      const duration = video.duration;
      const finite = Number.isFinite(duration) && duration > 0;
      const time = elapsed ?? 0;
      const offset = finite
        ? (video.loop ? time % duration : Math.min(time, duration))
        : time;
      const running = playing && (!finite || video.loop || time < duration);

      try {
        if (!running) {
          request = null;
          if (!video.paused) video.pause();
        }
        if (elapsed !== null && video.preload === "none") video.preload = "metadata";
        if (video.readyState < 1) return;

        const distance = Math.abs(video.currentTime - offset);
        const drift = finite && video.loop ? Math.min(distance, duration - distance) : distance;
        // Let a running movie use its native clock between drift corrections.
        const correction = drift > movieDrift && video.readyState >= 3 && !video.seeking;
        const seek = align || !running ? distance > seekTolerance : correction;
        if (seek) video.currentTime = offset;
        if (running && video.playbackRate !== rate) video.playbackRate = rate;
        if (running && video.paused && !request) {
          const attempt = {};
          request = attempt;
          Promise.resolve(video.play()).then(
            () => { if (request === attempt) request = null; },
            (error) => { if (request === attempt) fail(error); },
          );
        }
      } catch (error) {
        fail(error);
      }
    }

    video.autoplay = false;
    video.muted = true;
    video.playsInline = true;
    video.pause();
    video.addEventListener("loadedmetadata", () => apply(true));
    video.addEventListener("error", () => fail(video.error));
    if (!source) fail({ message: "no source URL" });
    else if (video.error) fail(video.error);

    return {
      manual,
      sync(elapsed = null, playing = false, rate = 1) {
        if (video.closest(`[${fragmentAttribute}="inactive"]`)) elapsed = null;
        playing = playing && elapsed !== null;
        const align = playing && (!target.playing ||
          elapsed < target.elapsed || elapsed - target.elapsed > movieDrift);
        target = { elapsed, playing, rate };
        apply(align);
      },
    };
  }

  // Marp writes the transition directive on the outgoing slide. The Bespoke
  // stylesheet supplies the keyframes and the rules for named shared elements.
  function keyframes(doc) {
    const frames = new Map();
    for (const sheet of doc.styleSheets) {
      for (const rule of sheet.cssRules) {
        if (rule.type === CSSRule.KEYFRAMES_RULE) frames.set(rule.name, rule);
      }
    }
    return frames;
  }

  function transitionSpec(doc, frames, raw, back = false) {
    const { name, duration, builtinFallback } = JSON.parse(raw);
    if (name === "none") return null;
    function lookup(key) {
      return ["", "outgoing-", "incoming-"].map(part => {
        const prefix = "marp-" + part + "transition-";
        return (back && frames.get(prefix + "backward-" + key)) || frames.get(prefix + key);
      });
    }
    let rules = lookup(name);
    if (!rules.some(Boolean) && builtinFallback) rules = lookup("__builtin__" + name);
    if (!rules.some(Boolean)) throw new Error("missing keyframes for " + name);
    const [both, outgoing, incoming] = rules;
    const defaultDuration = rules.find(Boolean).cssRules[0]?.style
      .getPropertyValue("--marp-transition-duration");
    const length = (duration || defaultDuration || "0.5s").trim();
    if (!/^(?:\d*\.)?\d+m?s$/.test(length)) throw new Error("invalid duration " + length);
    const ms = parseFloat(length) * (length.endsWith("ms") ? 1 : 1000);
    if (!ms) return null;
    const prop = "--marp-bespoke-transition-animation-";
    function root(part, rule) {
      const key = rule || both;
      const value = key ? CSS.escape(key.name) : "__bespoke_marp_transition_no_animation__";
      const reverse = !rule && both && part === "new" ? prop + "direction:reverse;" : "";
      return "::view-transition-" + part + "(root){" + prop + "name:" + value + ";" + reverse + "}";
    }
    let css = `:root{--marp-transition-direction:${back ? -1 : 1}}
      ::view-transition-group(*){${prop}duration:${ms}ms}`;
    if (!doc.defaultView.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      css += root("old", outgoing) + root("new", incoming);
    }
    return { ms, css, back };
  }

  // A view transition captures the old slide asynchronously. Recreate it from
  // the timeline even when the user seeks directly into the middle of a move.
  function withTransitions(doc, ids, slides, states, sampleRate, show, warn) {
    const moves = new Map();
    let frames;
    for (let i = 1; i < states.length; i++) {
      const from = states[i - 1], to = states[i];
      if (from.slideId === to.slideId || ids[ids.indexOf(from.slideId) + 1] !== to.slideId) continue;
      const raw = slides.get(from.slideId)?.svg.querySelector("section")?.getAttribute("data-transition");
      if (!raw) continue;
      try {
        if (!doc.startViewTransition) throw new Error("browser lacks View Transitions");
        frames ??= keyframes(doc);
        const spec = transitionSpec(doc, frames, raw);
        if (!spec) continue;
        const move = { ...spec, from, start: to.enteredAt };
        moves.set(to.slideId, move);
        const back = slides.get(to.slideId).svg.querySelector("section")?.getAttribute("data-transition-back");
        const reverse = back && transitionSpec(doc, frames, back, true);
        if (reverse) move.reverse = { ...reverse, from: to };
      } catch (error) {
        warn("@" + from.slideId + ": transition unavailable. " + error.message);
      }
    }
    if (!moves.size) return show;
    let current, skipped;
    function stop() {
      if (!current) return;
      const old = current;
      current = null;
      old.view?.skipTransition();
      old.style.remove();
      doc.documentElement.classList.remove("bespoke-marp-transition-warming-up");
    }
    function fail(run, error) {
      if (current !== run) return;
      stop();
      skipped = run.move; // Avoid retrying every frame. Allow a later replay.
      warn("@" + run.move.from.slideId + ": transition unavailable. " + error.message);
      show(...run.args);
    }
    function align(run) {
      for (const a of run.animations) a.currentTime = run.elapsed;
    }
    function start(run) {
      const { move } = run;
      if (!move.back) show(move.from, move.start - 1, false, 1);
      run.style.textContent = move.css;
      doc.head.append(run.style);
      if (!move.back) doc.documentElement.classList.add("bespoke-marp-transition-warming-up");
      run.view = doc.startViewTransition(() => {
        if (current !== run) return;
        run.updated = true;
        show(...run.args);
      });
      // An explicit jump to the preceding passage is a navigation action,
      // outside the recording. Marp plays its return effect once at native speed.
      if (move.back) {
        run.view.ready.catch(error => fail(run, error));
        run.view.finished.then(() => {
          if (current === run) stop();
        }, error => fail(run, error));
        return;
      }
      run.view.ready.then(() => {
        if (current !== run) return;
        run.animations = doc.getAnimations().filter(a =>
          a.effect?.pseudoElement?.startsWith("::view-transition"));
        if (!run.animations.length) throw new Error("browser could not seek the animation");
        for (const a of run.animations) a.pause();
        align(run);
      }).catch(error => fail(run, error));
      run.view.finished.catch(error => fail(run, error));
    }
    return (state, frame, playing, rate, navigateFrom) => {
      const previous = moves.get(navigateFrom);
      let move = moves.get(state?.slideId);
      if (previous?.from.slideId === state?.slideId && previous?.reverse) {
        move = previous.reverse;
      } else if (current?.move.back && current.args[0] === state && (playing || frame === current.args[1])) {
        move = current.move;
      }
      const elapsed = move && !move.back ? (frame - move.start) * 1000 / sampleRate : 0;
      if (!move || elapsed < 0 || elapsed >= move.ms) {
        stop();
        skipped = null;
        return show(state, frame, playing, rate);
      }
      if (move === skipped) return show(state, frame, playing, rate);
      skipped = null;
      if (current?.move !== move) {
        stop();
        current = { move, style: doc.createElement("style"), animations: [] };
      }
      const run = current;
      run.args = [state, frame, playing, rate];
      run.elapsed = elapsed;
      try {
        if (!run.view) start(run);
        else if (run.updated) {
          show(...run.args);
          align(run);
        }
      } catch (error) {
        fail(run, error);
      }
      return state.slideId;
    };
  }

  function create(doc, ids, report, warn = () => {}) {
    const sampleRate = report.audio.sample_rate;
    const slides = new Map();
    const svgs = doc.querySelectorAll("svg[data-marpit-svg]");
    const matched = svgs.length === ids.length;
    if (!matched) warn(`Found ${svgs.length} rendered slides for ${ids.length} slide IDs.`);
    svgs.forEach((svg, index) => {
      svg.classList.add("bespoke-marp-slide");
      svg.classList.remove(activeClass);
      const fragments = Array.from(svg.querySelectorAll("[data-marpit-fragment]"));
      fragments.forEach((fragment) => fragment.setAttribute(fragmentAttribute, "inactive"));
      const movies = Array.from(svg.querySelectorAll(movieSelector),
        (video) => controlMovie(video, ids[index] ?? index + 1, warn));
      const animated = svg.querySelectorAll("[data-anim-on-enter]");
      animated.forEach((element) => element.classList.remove("anim-run"));
      if (matched) slides.set(ids[index], { svg, fragments, movies, animated });
    });
    const states = matched ? timeline(report.passages, slides, warn) : [];
    const endFrame = report.passages.findLast((row) => row.end_frame != null)?.end_frame ?? 0;
    let active;
    let displayed;
    const animations = new Set();

    function show(state, frame, playing, rate) {
      const slide = slides.get(state?.slideId);
      if (slide !== active) {
        active?.svg.classList.remove(activeClass);
        active?.movies.forEach((movie) => movie.sync());
        active?.animated.forEach((element) => element.classList.remove("anim-run"));
        animations.clear();
        slide?.svg.classList.add(activeClass);
        slide?.animated.forEach((element) => element.classList.add("anim-run"));
        active = slide;
      }
      if (slide && state !== displayed) {
        slide.fragments.forEach((fragment, index) => {
          fragment.setAttribute(fragmentAttribute, index < state.revealed ? "active" : "inactive");
        });
        // A reveal can introduce new CSS animations. Preserve held ones for rewind.
        for (const animation of animations) {
          if (animation.playState === "idle") animations.delete(animation);
        }
        for (const element of slide.animated) {
          for (const animation of element.getAnimations?.() ?? []) {
            if (animation.animationName) animations.add(animation);
          }
        }
      }
      slide?.movies.forEach((movie) => {
        const start = movie.manual ? state.movieStartedAt : state.enteredAt;
        movie.sync(start === null ? null : (frame - start) / sampleRate, playing, rate);
      });
      for (const animation of animations) {
        const time = (frame - state.enteredAt) * 1000 / sampleRate;
        try {
          if (animation.playState !== "paused") animation.pause();
          if (animation.currentTime !== time) animation.currentTime = time;
        } catch {
          animations.delete(animation);
          warn(`@${state.slideId} could not synchronize CSS animation "${animation.animationName}".`);
        }
      }
      displayed = state;
      return slide ? state.slideId : null;
    }

    const present = withTransitions(doc, ids, slides, states, sampleRate, show, warn);
    return {
      sync(seconds, playing, rate = 1, navigateFrom) {
        const frame = Math.min(endFrame, Math.floor(seconds * sampleRate + 1e-7));
        return present(stateAt(states, frame), frame, playing && frame < endFrame, rate, navigateFrom);
      },
      showSlide(id) {
        return present(entry(id, 0), 0, false, 1);
      },
    };
  }

  return { create };
})();

if (typeof module !== "undefined" && module.exports) module.exports = MarpPlayback;
