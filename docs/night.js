(() => {
  const icon = (d) =>
    '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    d +
    '"/></svg>';
  const play = icon("M6 3L20 12L6 21Z"),
    pause = icon("M8 5V19 M16 5V19");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let paused = reduced.matches,
    sky,
    observer,
    sizeObserver,
    visible = false,
    pointerFrame,
    rain = [],
    beatEffects = [],
    beatTimer;
  const panel = document.createElement("aside");
  panel.className = "player";
  panel.hidden = true;
  panel.setAttribute("aria-label", "Soundtrack");
  panel.innerHTML = `
    <div class="video"></div>
    <div class="radio-info">
      <div class="radio-topline">
        <small>${icon("M2 10v4m5-9v14m5-17v20m5-16v12m5-8v4")} Night radio</small>
        <a href="https://youtu.be/AGsjA1pXajk" target="_blank" rel="noopener" aria-label="Open The Rebel Path on YouTube">YouTube ↗</a>
      </div>
      <strong>The Rebel Path <span>· Cello</span></strong>
      <div class="radio-controls">
        <button class="amb" aria-pressed="false">${icon("M5 3 2 9m11-6L9 12m12-9-3 6M6 15l-3 6m12-6-3 6m10-9-3 6")} Rain audio</button>
        <button class="sync-light" aria-pressed="false">${icon("M2 12h5l3-8 4 16 3-8h5")} Light sync</button>
        <button class="stop">${icon("M3 9h4l5-4v14l-5-4H3Z M16 10l5 5m0-5-5 5")} Sound off</button>
      </div>
      <span class="radio-note" role="status"></span>
    </div>`;
  document.querySelector("#hero-slot").after(panel);
  const note = panel.querySelector(".radio-note");
  const stopButton = document.querySelector("#audio-stop");
  let entered = false;
  try {
    entered =
      !!localStorage.getItem("pulse-entry") ||
      localStorage.getItem("pulse-autoplay") === "no";
  } catch {}
  function chooseEntry(choice) {
    entered = true;
    try {
      localStorage.setItem("pulse-entry", choice);
    } catch {}
    if (!sky?.classList.contains("welcome")) return;
    sky.classList.remove("welcome");
    if (!reduced.matches && !paused) {
      sky
        .querySelector(".art")
        .animate(
          [{ transform: "scale(1.05)" }, { transform: "scale(1.014)" }],
          { duration: 720, easing: "cubic-bezier(.2,.65,.25,1)" },
        );
      document.querySelector("#main").animate(
        [
          { opacity: 0.65, transform: "translateY(12px)" },
          { opacity: 1, transform: "none" },
        ],
        { duration: 400, easing: "ease-out" },
      );
    }
  }
  const video = panel.querySelector(".video"),
    amb = panel.querySelector(".amb");
  let audio;
  function silence() {
    audio?.close();
    audio = null;
    amb.setAttribute("aria-pressed", "false");
  }
  amb.onclick = () => {
    if (audio) return silence();
    audio = new AudioContext();
    const buf = audio.createBuffer(2, audio.sampleRate * 6, audio.sampleRate);
    for (let i = 0; i < 2; i++) {
      let s = buf.getChannelData(i),
        b = 0;
      for (let j = 0; j < s.length; j++) {
        b = 0.964 * b + 0.036 * (Math.random() * 2 - 1);
        s[j] = b + 0.033 * (Math.random() * 2 - 1);
      }
    }
    const noise = audio.createBufferSource(),
      g = audio.createGain();
    noise.buffer = buf;
    noise.loop = true;
    g.gain.value = 0;
    g.gain.linearRampToValueAtTime(0.32, audio.currentTime + 1.2);
    noise.connect(g).connect(audio.destination);
    noise.start();
    amb.setAttribute("aria-pressed", "true");
  };
  const root = document.documentElement;
  let player;
  const toggle = panel.querySelector(".sync-light");
  toggle.setAttribute("aria-pressed", String(!reduced.matches));
  toggle.title = "Pulse with the playback clock";
  // Keep music timing local. Animate cached layers instead of invalidating
  // inherited styles on every element with each audio frame.
  const period = 60000 / 90;
  // One double beat in the numeral itself. A faint rim trails the first peak.
  // Only transform and opacity vary. The text shadows stay on cached layers.
  function numberPulse(cycle) {
    const number = sky.querySelector("h1 b");
    const pulse = (property, values) =>
      [0, 0.095, 0.21, 0.32, 0.55, 1].map((offset, i) => ({
        offset,
        [property]: values[i],
        easing: "ease-in-out",
      }));
    cycle(
      number,
      pulse(
        "transform",
        [1, 1.009, 1, 1.004, 1, 1].map((n) => "scale(" + n + ")"),
      ),
      1,
    );
    cycle(
      number.querySelector(".incandescence"),
      pulse("opacity", [0, 0.36, 0.065, 0.18, 0.025, 0]),
      1,
    );
    cycle(
      number.querySelector(".afterglow"),
      [
        { offset: 0, opacity: 0, transform: "scale(1)" },
        { offset: 0.11, opacity: 0.23, transform: "scale(1.009)" },
        { offset: 0.4, opacity: 0.065, transform: "scale(1.025)" },
        { offset: 0.82, opacity: 0, transform: "scale(1.04)" },
        { offset: 1, opacity: 0, transform: "scale(1.04)" },
      ],
      1,
    );
  }
  function stopEffects() {
    for (const effect of beatEffects) effect.cancel();
    beatEffects = [];
  }
  function alignBeat() {
    if (player.isMuted() || player.getVolume() === 0) {
      stopEffects();
      return;
    }
    const time = player.getCurrentTime() * 1000;
    const speed = player.getPlaybackRate() || 1;
    // Replace the finite entry response when music becomes available.
    if (beatEffects[0]?.effect.getTiming().iterations === 1) stopEffects();
    if (!beatEffects.length) {
      const cycle = (node, keyframes, beats) => {
        const anim = node.animate(keyframes, {
          duration: period * beats,
          iterations: Infinity,
        });
        anim.currentTime = time;
        anim.playbackRate = speed;
        beatEffects.push(anim);
      };
      numberPulse(cycle);
      cycle(
        sky.querySelector(".signal"),
        [{ opacity: 1 }, { opacity: 0.75 }, { opacity: 1 }],
        2,
      );
      cycle(
        sky.querySelector(".reflection"),
        [{ opacity: 0.95 }, { opacity: 0.32 }, { opacity: 0.95 }],
        4,
      );
    } else {
      for (const effect of beatEffects) {
        if (Math.abs(effect.currentTime - time) > 85) effect.currentTime = time;
        if (effect.playbackRate !== speed) effect.updatePlaybackRate(speed);
      }
    }
  }
  function resync() {
    clearInterval(beatTimer);
    if (
      !sky ||
      !visible ||
      paused ||
      reduced.matches ||
      document.hidden ||
      toggle.getAttribute("aria-pressed") !== "true" ||
      !player?.getPlayerState ||
      player.getPlayerState() !== 1
    ) {
      stopEffects();
      return;
    }
    alignBeat();
    beatTimer = setInterval(alignBeat, 750);
  }
  toggle.onclick = () => {
    toggle.setAttribute(
      "aria-pressed",
      String(toggle.getAttribute("aria-pressed") !== "true"),
    );
    resync();
  };
  let fadeTimer,
    fadePending = false,
    resumeTrack = false,
    ready = false,
    pendingStart = false;
  function fadeIn() {
    if (!fadePending) return;
    fadePending = false;
    let volume = 1;
    clearInterval(fadeTimer);
    fadeTimer = setInterval(() => {
      // Stop fading immediately if the listener changes the volume.
      if (
        !player ||
        player.getPlayerState() !== 1 ||
        player.isMuted() ||
        player.getVolume() !== volume
      ) {
        clearInterval(fadeTimer);
        return;
      }
      player.setVolume(++volume);
      if (volume >= 16) clearInterval(fadeTimer);
    }, 200);
  }
  function startTrack() {
    if (!ready || panel.hidden || document.hidden) return;
    const rect = video.getBoundingClientRect();
    if (
      !rect.height ||
      Math.min(rect.bottom, innerHeight) - Math.max(0, rect.top) <=
        rect.height / 2
    )
      return;
    pendingStart = false;
    player.playVideo();
  }
  new IntersectionObserver(
    () => {
      if (pendingStart) startTrack();
    },
    { threshold: [0.51, 1] },
  ).observe(video);
  function blocked(message) {
    if (panel.hidden) return;
    pendingStart = resumeTrack = false;
    note.textContent = message;
    resync();
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      audio?.suspend();
      if (ready && player.getPlayerState() === 1) {
        resumeTrack = true;
        player.pauseVideo();
      }
    } else {
      audio?.resume();
      if (resumeTrack || pendingStart) {
        resumeTrack = false;
        pendingStart = true;
        startTrack();
      }
    }
    resync();
  });
  window.addEventListener("resize", () => {
    if (pendingStart) startTrack();
  });
  function attach() {
    if (!video.firstChild || player || !window.YT?.Player) return;
    player = new YT.Player(video.firstChild, {
      events: {
        onReady(e) {
          if (e.target !== player) return;
          ready = true;
          fadePending = true;
          player.setVolume(1);
          pendingStart = true;
          startTrack();
        },
        onStateChange(e) {
          if (e.target !== player) return;
          if (e.data === 1) {
            if (document.hidden) {
              resumeTrack = true;
              player.pauseVideo();
              return;
            }
            note.textContent = "";
            fadeIn();
          }
          resync();
        },
        onAutoplayBlocked(e) {
          if (e.target === player) blocked("Press play in the video to start.");
        },
        onError(e) {
          if (e.target === player)
            blocked("Playback unavailable. Open on YouTube.");
        },
      },
    });
  }
  window.onYouTubeIframeAPIReady = attach;
  function music() {
    if (!panel.hidden) return;
    chooseEntry("sound");
    // One visual response while the embedded player connects.
    if (
      !paused &&
      !reduced.matches &&
      toggle.getAttribute("aria-pressed") === "true"
    ) {
      numberPulse((node, keyframes, beats) => {
        beatEffects.push(node.animate(keyframes, { duration: period * beats }));
      });
    }
    panel.hidden = false;
    stopButton.hidden = false;
    note.textContent = "Connecting…";
    video.innerHTML =
      '<iframe title="The Rebel Path (Cello Version) — OST Station" src="https://www.youtube-nocookie.com/embed/AGsjA1pXajk?autoplay=0&loop=1&playlist=AGsjA1pXajk&playsinline=1&enablejsapi=1&origin=' +
      encodeURIComponent(location.origin) +
      '" referrerpolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture; fullscreen"></iframe>';
    if (window.YT?.Player) attach();
    else if (!document.querySelector("#yt-api")) {
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.id = "yt-api";
      script.onerror = () => {
        blocked("Playback unavailable. Open on YouTube.");
        script.remove();
      };
      document.head.append(script);
    }
    panel.querySelector(".stop").focus({ preventScroll: true });
    panel.scrollIntoView({
      block: "nearest",
      behavior: reduced.matches ? "instant" : "smooth",
    });
  }
  stopButton.onclick = () => panel.querySelector(".stop").click();
  panel.querySelector(".stop").onclick = () => {
    chooseEntry("silent");
    silence();
    clearInterval(fadeTimer);
    ready = resumeTrack = pendingStart = fadePending = false;
    player?.destroy();
    player = null;
    resync();
    stopButton.hidden = true;
    video.replaceChildren();
    panel.hidden = true;
    sky?.querySelector(".music").focus({ preventScroll: true });
  };
  document.addEventListener("keydown", (e) => {
    if (
      e.key === "Escape" &&
      !panel.hidden &&
      !document.querySelector("dialog[open]")
    )
      panel.querySelector(".stop").click();
  });
  // Slice the two skyline plates together so the sign, skyline and figure tear
  // in the same coordinate space. Cache the color channels only while visible.
  function createSignal(scene) {
    const art = scene.querySelector(".art");
    const number = scene.querySelector("h1 b");
    const display = document.createElement("canvas");
    display.className = "interference";
    display.setAttribute("aria-hidden", "true");
    display.hidden = true;
    art.append(display);
    const ctx = display.getContext("2d");
    const plates = ["skyline.webp", "hirasaka.svg"].map((name) => {
      const img = new Image();
      img.src = document.querySelector(
        'link[as="image"][href$="' + name + '"]',
      ).href;
      return img;
    });
    let timer,
      active = false,
      channels,
      round = 0,
      first = true,
      last = -Infinity;
    function prepareChannels() {
      const width = art.clientWidth,
        height = art.clientHeight;
      if (
        !ctx ||
        !width ||
        !height ||
        plates.some((p) => !p.complete || !p.naturalWidth)
      )
        return false;
      if (channels && width === display.width && height === display.height)
        return true;
      display.width = width;
      display.height = height;
      const style = getComputedStyle(art);
      const coverage = style.backgroundSize.split(",")[0];
      const h =
        coverage === "cover"
          ? Math.max(width / 3, height)
          : (height * parseFloat(coverage.split(" ")[1])) / 100;
      const left =
        ((width - h * 3) * parseFloat(style.backgroundPositionX)) / 100;
      channels = ["#ff0000", "#00ffff"].map((tint) => {
        const plate = document.createElement("canvas");
        plate.width = width;
        plate.height = height;
        const c = plate.getContext("2d");
        for (const image of plates) c.drawImage(image, left, 0, h * 3, h);
        c.globalCompositeOperation = "multiply";
        c.fillStyle = tint;
        c.fillRect(0, 0, width, h);
        return plate;
      });
      return true;
    }
    function draw(step) {
      if (!prepareChannels()) return;
      const w = display.width,
        h = display.height;
      const unit = Math.max(0.57, Math.min(1.4, w / 1340));
      const dir = step % 2 === 0 ? 1 : -1;
      const amplitude = [0.42, 1, 0.72, 0.22, 0, 0.49, 0.11][step];
      ctx.clearRect(0, 0, w, h);
      display.hidden = !amplitude;
      if (!amplitude) return;
      // Hold the visual landmarks still between short skips. Use hard cuts,
      // different heights and horizontal offsets rather than moving the page.
      const y0 =
        [0.265, 0.48, 0.19, 0.34][round % 4] +
        [0.005, 0, 0.011, 0.026, 0, 0.103, 0.105][step];
      const rows = [
        [-0.085, 0.004, -26, 6],
        [-0.044, 0.012, 10, 5],
        [-0.018, 0.006, -18, 7],
        [0, 0.035, 21, 8],
        [0.035, 0.008, -33, 10],
        [0.052, 0.003, 18, 4],
        [0.081, 0.011, -11, 4],
        [0.214, 0.004, 26, 9],
        [0.226, 0.018, -16, 6],
      ];
      for (const [offset, depth, shift, split] of rows) {
        const y = Math.round(h * (y0 + offset)),
          size = Math.max(1, Math.round(h * depth));
        const dx = Math.round(shift * unit * dir * amplitude);
        const spread = Math.ceil(split * unit * amplitude) * dir;
        const left = Math.floor(w * (w < 700 ? 0.03 : 0.32)),
          width = w - left;
        ctx.globalCompositeOperation = "source-over";
        ctx.drawImage(
          channels[0],
          left,
          y,
          width,
          size,
          left + dx - spread,
          y,
          width,
          size,
        );
        ctx.globalCompositeOperation = "lighter";
        ctx.drawImage(
          channels[1],
          left,
          y,
          width,
          size,
          left + dx + spread,
          y,
          width,
          size,
        );
      }
      ctx.globalCompositeOperation = "source-over";
      // Brief data dropouts travel with the split, never over the live text.
      for (let i = 0; i < 48 * amplitude; i++) {
        const x = Math.round(w * (0.38 + Math.random() * 0.62));
        const y = Math.round(
          h * (y0 + [0, 0.04, 0.084, 0.229][i % 4]) + Math.random() * 7,
        );
        ctx.fillStyle = ["#ff344c9c", "#05131ed9", "#60fff6bd", "#fdf651aa"][
          i % 4
        ];
        ctx.fillRect(
          x,
          y,
          Math.round((3 + Math.random() ** 3 * 76) * unit),
          i % 7 === 0 ? 3 : 1,
        );
      }
      ctx.fillStyle = "#0a0c1890";
      for (let y = Math.round(h * y0); y < h * (y0 + 0.044); y += 3)
        ctx.fillRect(0, y, w, 1);
    }
    function clear() {
      clearTimeout(timer);
      display.hidden = true;
      number.removeAttribute("data-tear");
    }
    function hit() {
      if (!active || performance.now() - last < 980) return;
      if (number.classList.contains("counting")) {
        clearTimeout(timer);
        timer = setTimeout(hit, 1100);
        return;
      }
      last = performance.now();
      clear();
      let step = 0;
      const next = () => {
        if (step === 7) {
          clear();
          round++;
          timer = setTimeout(hit, 4400 + Math.random() * 3400);
          return;
        }
        draw(step);
        if (!number.classList.contains("counting")) number.dataset.tear = step;
        timer = setTimeout(next, [48, 82, 55, 54, 94, 60, 70][step++]);
      };
      next();
    }
    number.addEventListener("pointerenter", hit);
    number.parentElement.addEventListener("focus", hit);
    return (running) => {
      const enabled = running && !reduced.matches;
      if (enabled === active) return;
      active = enabled;
      if (!enabled) {
        clear();
        channels = null;
        display.width = display.height = 1;
      } else {
        timer = setTimeout(hit, first ? 1120 : 1530);
        first = false;
      }
    };
  }
  let setSignal;
  // Paint a repeating strip per depth only when the banner changes size.
  // Each strip wraps by its own height along the same slope as its drops.
  function size() {
    const w = sky.clientWidth,
      h = sky.clientHeight;
    if (!w || !h) return;
    for (const animation of rain) animation.cancel();
    rain = [];
    sky.querySelectorAll(".rain canvas").forEach((cv, i) => {
      const step = i ? 311 : 239;
      const drift = step * 0.31;
      cv.width = w + Math.ceil(drift);
      cv.height = h + step;
      cv.style.width = cv.width + "px";
      cv.style.height = cv.height + "px";
      const ctx = cv.getContext("2d");
      ctx.strokeStyle = "#d2f3ff";
      ctx.lineWidth = i ? 1 : 0.75;
      const count = Math.min(210, Math.ceil(cv.width * (i ? 0.046 : 0.13)));
      for (let n = 0; n < count; n++) {
        const u = Math.random() * (cv.width + cv.height * 0.31);
        const v = Math.random() * step;
        const length = (i ? 15 : 5) + Math.random() * (i ? 17 : 10);
        ctx.globalAlpha = (i ? 0.2 : 0.07) + Math.random() * (i ? 0.2 : 0.12);
        ctx.beginPath();
        for (let y = v - step; y < cv.height; y += step) {
          const x = u - y * 0.31;
          ctx.moveTo(x, y);
          ctx.lineTo(x - length * 0.31, y + length);
        }
        ctx.stroke();
      }
      const move = cv.animate(
        [
          { transform: "translate3d(0," + -step + "px,0)" },
          { transform: "translate3d(" + -drift + "px,0,0)" },
        ],
        { duration: i ? 530 : 870, iterations: Infinity },
      );
      rain.push(move);
    });
    sync();
  }
  function sync() {
    const running = visible && !paused && !document.hidden;
    setSignal?.(running);
    for (const animation of rain)
      running ? animation.play() : animation.pause();
    if (!running) cancelAnimationFrame(pointerFrame);
    resync();
  }
  document.addEventListener("visibilitychange", sync);
  root.classList.toggle("still", paused);
  const waiting = new Map();
  const formatter = new Intl.NumberFormat("en-US");
  const enter = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (e.isIntersecting && e.intersectionRatio >= 0.22) reveal(e.target);
      }
    },
    { threshold: [0, 0.22] },
  );
  function reveal(node) {
    const start = waiting.get(node);
    enter.unobserve(node);
    waiting.delete(node);
    if (start && node.isConnected) start();
  }
  function prepare(node, start) {
    if (paused || reduced.matches) {
      start();
      return;
    }
    waiting.set(node, start);
    enter.observe(node);
  }
  function metrics() {
    for (const el of waiting.keys()) if (!el.isConnected) reveal(el);
    document
      .querySelectorAll(
        ".sky h1 b,.stat b,.trend-summary b,.source b,.plot-total b",
      )
      .forEach((node, idx) => {
        if (node.dataset.rolled) return;
        const text = node.textContent;
        if (!/^\+?[0-9,]+$/.test(text)) return;
        node.dataset.rolled = "true";
        if (node.closest(".stat")) node.dataset.echo = text;
        const goal = Number(text.replaceAll(",", "")),
          prefix = text.startsWith("+") ? "+" : "";
        const show = () => {
          node.removeAttribute("data-count");
          node.classList.remove("counting");
          node.classList.add("settled");
        };
        if (paused || reduced.matches || node.closest("[data-refresh]")) return;
        node.classList.add("counting");
        node.dataset.count = prefix + "0";
        prepare(node, () => {
          const hero = node.closest(".sky");
          const start = performance.now() + (hero ? 0 : (idx % 5) * 34);
          const duration = hero ? 780 : 640;
          function step(now) {
            if (!node.isConnected) return;
            const progress = Math.max(0, Math.min(1, (now - start) / duration));
            if (progress === 1 || paused || reduced.matches) {
              show();
              return;
            }
            node.dataset.count =
              prefix +
              formatter.format(Math.floor(goal * (1 - (1 - progress) ** 2.4)));
            requestAnimationFrame(step);
          }
          step(performance.now());
        });
      });
    document
      .querySelectorAll(
        "#plot svg:not([data-enter]),.source .bar:not([data-enter])",
      )
      .forEach((el, i) => {
        el.style.setProperty("--i", i % 5);
        el.dataset.enter = "waiting";
        prepare(el, () => (el.dataset.enter = "in"));
      });
  }
  const chartChanges = new MutationObserver(metrics);
  function mount() {
    metrics();
    const heading = document.querySelector(".intro h1");
    if (heading) heading.dataset.echo = heading.textContent;
    chartChanges.disconnect();
    const plot = document.querySelector("#plot");
    if (plot) chartChanges.observe(plot, { childList: true });
    const el = document.querySelector(".sky");
    if (el === sky) return;
    setSignal?.(false);
    setSignal = null;
    observer?.disconnect();
    sizeObserver?.disconnect();
    cancelAnimationFrame(pointerFrame);
    for (const a of rain) a.cancel();
    rain = [];
    visible = false;
    sky = el;
    resync();
    if (!sky) return;
    sky.classList.toggle("welcome", !entered);
    sky.insertAdjacentHTML(
      "afterbegin",
      '<div class="art"></div><div class="rain" aria-hidden="true"><canvas></canvas><canvas></canvas></div><div class="reflection" aria-hidden="true"></div><div class="veil"></div>',
    );
    sky.insertAdjacentHTML(
      "beforeend",
      `<div class="deck" role="group" aria-label="Scene controls"><button class="music">${play} Enter with sound</button><button class="silent">Explore data ↓</button><button class="toggle"></button></div>`,
    );
    sky.querySelector(".silent").onclick = () => {
      chooseEntry("silent");
      document.querySelector(".stats a").focus({ preventScroll: true });
      document.querySelector(".stats").scrollIntoView({
        behavior: paused || reduced.matches ? "instant" : "smooth",
      });
    };
    setSignal = createSignal(sky);
    const btn = sky.querySelector(".toggle");
    sky.querySelector(".scene-info").append(btn);
    sky.querySelector(".music").innerHTML =
      '<span class="wave" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span> Enter with sound';
    function change() {
      btn.innerHTML =
        (paused ? play : pause) + (paused ? "Resume rain" : "Pause rain");
      btn.title = paused ? "Resume rain" : "Pause rain";
      btn.setAttribute("aria-label", btn.title);
      sync();
    }
    btn.onclick = () => {
      paused = !paused;
      if (paused) {
        for (const el of waiting.keys()) reveal(el);
      }
      root.classList.toggle("still", paused);
      change();
    };
    sky.querySelector(".music").onclick = music;
    const art = sky.querySelector(".art");
    sky.onpointermove = (e) => {
      if (!visible || paused || reduced.matches || e.pointerType !== "mouse")
        return;
      cancelAnimationFrame(pointerFrame);
      pointerFrame = requestAnimationFrame(() => {
        const r = sky.getBoundingClientRect();
        const dx = ((e.clientX - r.left) / r.width - 0.5) * 8;
        const dy = ((e.clientY - r.top) / r.height - 0.5) * 8;
        art.style.transform =
          "translate3d(" + dx + "px," + dy + "px,0) scale(1.014)";
      });
    };
    sky.onpointerleave = () => {
      cancelAnimationFrame(pointerFrame);
      art.style.transform = "";
    };
    change();
    sizeObserver = new ResizeObserver(size);
    sizeObserver.observe(sky);
    observer = new IntersectionObserver((entries) => {
      if (entries[0].target !== sky) return;
      visible = entries[0].isIntersecting;
      sync();
    });
    observer.observe(sky);
  }
  new MutationObserver(mount).observe(document.querySelector("#main"), {
    childList: true,
  });
  reduced.onchange = (e) => {
    if (e.matches && sky && !paused) sky.querySelector(".toggle").click();
  };
  document.addEventListener("pointermove", (e) => {
    const card = e.target.closest(".stat");
    if (!card) return;
    const r = card.getBoundingClientRect();
    card.style.setProperty("--x", e.clientX - r.left + "px");
    card.style.setProperty("--y", e.clientY - r.top + "px");
  });
  document.addEventListener("pointerout", (e) => {
    const card = e.target.closest(".stat");
    if (card && !card.contains(e.relatedTarget)) {
      card.style.removeProperty("--x");
      card.style.removeProperty("--y");
    }
  });
  mount();
})();
