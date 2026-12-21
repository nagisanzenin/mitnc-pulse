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
  panel.innerHTML = `<div class="video"></div><div class="radio-info"><small>Night radio // OST Station</small><strong>The Rebel Path · Cello</strong><div class="row"><button class="amb" aria-pressed="false">Rain audio +</button><button class="stop">Sound off ×</button></div><a href="https://youtu.be/AGsjA1pXajk" target="_blank" rel="noopener">Open YouTube ↗</a><span class="radio-note" role="status"></span></div>`;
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
          [{ transform: "scale(1.11)" }, { transform: "scale(1.035)" }],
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
    amb.textContent = "Rain audio +";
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
    amb.textContent = "Rain audio −";
    amb.setAttribute("aria-pressed", "true");
  };
  const root = document.documentElement;
  let player;
  const toggle = document.createElement("button");
  toggle.className = "sync-light";
  toggle.textContent = "Light sync";
  toggle.setAttribute("aria-pressed", String(!reduced.matches));
  toggle.title = "Pulse with the playback clock";
  amb.after(toggle);
  // Keep music timing local. Animate cached layers instead of invalidating
  // inherited styles on every element with each audio frame.
  const period = 60000 / 90;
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
      cycle(
        sky.querySelector("h1 b"),
        [0, 0.095, 0.21, 0.32, 0.55, 1].map((offset, i) => ({
          offset,
          transform: "scale(" + [1, 1.009, 1, 1.004, 1, 1][i] + ")",
          easing: "ease-in-out",
        })),
        1,
      );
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
            blocked("Playback unavailable. Try the YouTube link.");
        },
      },
    });
  }
  window.onYouTubeIframeAPIReady = attach;
  function music() {
    if (!panel.hidden) return;
    chooseEntry("sound");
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
        blocked("Playback unavailable. Try the YouTube link.");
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
  // Paint a repeating strip per depth only when the banner changes size.
  // Each strip wraps by its own height along the same slope as its drops.
  function size() {
    const w = sky.clientWidth,
      h = sky.clientHeight;
    if (!w || !h) return;
    for (const animation of rain) animation.cancel();
    rain = [];
    sky.querySelectorAll("canvas").forEach((cv, i) => {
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
        const goal = Number(text.replaceAll(",", "")),
          prefix = text.startsWith("+") ? "+" : "";
        const show = () => {
          node.removeAttribute("data-count");
          node.classList.remove("counting");
          node.classList.add("settled");
        };
        if (paused || reduced.matches) return;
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
    chartChanges.disconnect();
    const plot = document.querySelector("#plot");
    if (plot) chartChanges.observe(plot, { childList: true });
    const el = document.querySelector(".sky");
    if (el === sky) return;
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
      `<div class="deck" role="group" aria-label="Scene controls"><button class="music">${play} Enter with sound</button><button class="silent">Enter silently ↓</button><button class="toggle"></button></div>`,
    );
    sky.querySelector(".silent").onclick = () => {
      chooseEntry("silent");
      sky.querySelector(".music").focus({ preventScroll: true });
    };
    const btn = sky.querySelector(".toggle");
    function change() {
      btn.innerHTML =
        (paused ? play : pause) + (paused ? "Resume rain" : "Pause rain");
      btn.title = paused ? "Resume motion" : "Pause motion";
      btn.setAttribute("aria-label", btn.title);
      sync();
    }
    btn.onclick = () => {
      paused = !paused;
      if (paused) for (const el of waiting.keys()) reveal(el);
      root.classList.toggle("still", paused);
      change();
    };
    sky.querySelector(".music").onclick = music;
    const art = sky.querySelector(".art");
    sky.onpointermove = (e) => {
      if (!visible || paused || e.pointerType !== "mouse") return;
      cancelAnimationFrame(pointerFrame);
      pointerFrame = requestAnimationFrame(() => {
        const r = sky.getBoundingClientRect();
        const dx = ((e.clientX - r.left) / r.width - 0.5) * 14;
        const dy = ((e.clientY - r.top) / r.height - 0.5) * 8;
        art.style.transform =
          "translate3d(" + dx + "px," + dy + "px,0) scale(1.035)";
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
    if (!card || paused) return;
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
  const tip = document.createElement("div");
  tip.className = "bar-tip";
  tip.hidden = true;
  document.body.append(tip);
  function point(e) {
    const link = e.target.closest("#plot a");
    if (!link) return;
    const r = link.getBoundingClientRect();
    tip.textContent = link
      .getAttribute("aria-label")
      .replace("T", " · ")
      .replace(" UTC,", " UTC  / ");
    tip.hidden = false;
    tip.style.left =
      Math.max(
        8,
        Math.min(
          innerWidth - tip.offsetWidth - 8,
          r.left + r.width / 2 - tip.offsetWidth / 2,
        ),
      ) + "px";
    tip.style.top = Math.max(4, r.top - 39) + "px";
  }
  for (const ev of ["pointerover", "focusin"])
    document.addEventListener(ev, point);
  for (const ev of ["pointerout", "focusout", "scroll", "change"])
    document.addEventListener(ev, () => (tip.hidden = true), true);
  mount();
})();
