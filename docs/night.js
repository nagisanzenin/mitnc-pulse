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
    frame,
    observer,
    visible = false,
    ctx,
    t = 0,
    x = 0,
    y = 0,
    tx = 0,
    ty = 0,
    w,
    h,
    particles = [],
    last = 0;
  const panel = document.createElement("aside");
  panel.className = "player";
  panel.hidden = true;
  panel.setAttribute("aria-label", "Soundtrack");
  panel.innerHTML = `<div class="row"><strong>The Rebel Path / Cello</strong><button class="stop" title="Stop music and turn off autoplay" aria-label="Stop music and turn off autoplay">Sound off ×</button></div><div class="video"></div><div class="row"><button class="amb" aria-pressed="false">Rain audio +</button><a target="_blank" rel="noopener" href="https://youtu.be/AGsjA1pXajk">Open YouTube ↗</a></div>`;
  document.body.append(panel);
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
  let player,
    pulseFrame,
    lastPulse = 0;
  const toggle = document.createElement("button");
  toggle.className = "sync-light";
  toggle.textContent = "Light sync";
  toggle.setAttribute("aria-pressed", String(!reduced.matches));
  toggle.title = "Pulse with the playback clock";
  amb.after(toggle);
  function pulse(now) {
    if (
      !player?.getPlayerState ||
      paused ||
      document.hidden ||
      toggle.getAttribute("aria-pressed") !== "true" ||
      player.getPlayerState() !== 1
    ) {
      root.style.removeProperty("--beat");
      root.style.removeProperty("--swell");
      return;
    }
    pulseFrame = requestAnimationFrame(pulse);
    if (now - lastPulse < 32) return;
    lastPulse = now;
    if (player.isMuted() || player.getVolume() === 0) {
      root.style.removeProperty("--beat");
      root.style.removeProperty("--swell");
      return;
    }
    // Use the YouTube transport clock, including seeks and playback speed.
    const beat = (player.getCurrentTime() * 90) / 60;
    // The second, softer crest follows the first by about 150 ms.
    const phase = beat % 1;
    const peak = (center, width) =>
      Math.exp(-(((phase - center) / width) ** 2));
    const wave =
      peak(0.095, 0.084) + 0.42 * peak(0.32, 0.12) + peak(1.095, 0.084);
    const swell = (1 + Math.cos((beat * Math.PI) / 2)) / 2;
    root.style.setProperty("--beat", (wave * (0.68 + 0.32 * swell)).toFixed(3));
    root.style.setProperty("--swell", swell.toFixed(3));
  }
  function resync() {
    cancelAnimationFrame(pulseFrame);
    pulse(performance.now());
  }
  toggle.onclick = () => {
    toggle.setAttribute(
      "aria-pressed",
      String(toggle.getAttribute("aria-pressed") !== "true"),
    );
    resync();
  };
  let manualStart = false,
    fadeTimer,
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
    if (
      !ready ||
      document.hidden ||
      panel.hidden ||
      panel.classList.contains("blocked")
    )
      return;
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
  function blocked() {
    if (panel.hidden) return;
    pendingStart = resumeTrack = false;
    retry.hidden = false;
    panel.classList.add("blocked");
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
            panel.classList.remove("blocked");
            retry.hidden = true;
            fadeIn();
          }
          resync();
        },
        onAutoplayBlocked(e) {
          if (e.target === player && !manualStart) blocked();
        },
        onError(e) {
          if (e.target === player) {
            retry.textContent = "Open YouTube ↗";
            blocked();
          }
        },
      },
    });
  }
  window.onYouTubeIframeAPIReady = attach;
  const preference = document.createElement("label");
  preference.className = "auto-pref";
  preference.innerHTML = '<input type="checkbox"> Autoplay on next visit';
  panel.append(preference);
  const auto = preference.querySelector("input");
  const key = "pulse-autoplay";
  try {
    auto.checked = localStorage.getItem(key) !== "no";
  } catch {
    preference.hidden = true;
  }
  auto.onchange = () => {
    try {
      if (auto.checked) localStorage.setItem(key, "yes");
      else localStorage.setItem(key, "no");
    } catch {
      auto.checked = false;
      preference.textContent = "Cannot save this preference";
    }
  };
  const retry = document.createElement("button");
  retry.textContent = "▶ Play music";
  retry.hidden = true;
  retry.onclick = () => {
    if (!ready || retry.textContent.includes("YouTube")) {
      window.open("https://youtu.be/AGsjA1pXajk", "_blank", "noopener");
      return;
    }
    manualStart = true;
    panel.classList.remove("blocked");
    retry.hidden = true;
    startTrack();
  };
  video.after(retry);
  function music(restore = false) {
    if (!panel.hidden) {
      if (!retry.hidden) retry.click();
      return;
    }
    manualStart = restore !== true;
    panel.hidden = false;
    retry.textContent = "▶ Play music";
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
        retry.textContent = "Open YouTube ↗";
        blocked();
        script.remove();
      };
      document.head.append(script);
    }
    if (restore !== true)
      panel.querySelector(".stop").focus({ preventScroll: true });
  }
  panel.querySelector(".stop").onclick = () => {
    auto.checked = false;
    auto.onchange();
    retry.hidden = true;
    silence();
    panel.classList.remove("blocked");
    clearInterval(fadeTimer);
    ready = resumeTrack = pendingStart = fadePending = false;
    player?.destroy();
    player = null;
    resync();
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
  function size() {
    const cv = sky.querySelector("canvas"),
      d = Math.min(1.5, devicePixelRatio);
    w = sky.clientWidth;
    h = sky.clientHeight;
    cv.width = w * d;
    cv.height = h * d;
    ctx = cv.getContext("2d");
    ctx.scale(d, d);
    particles = Array.from({ length: Math.min(590, w * 0.45) }, () => [
      Math.random(),
      Math.random(),
      Math.random(),
    ]);
    draw();
  }
  function draw() {
    ctx.clearRect(0, 0, w, h);
    sky.querySelector(".art").style.transform =
      "translate3d(" + x * 7 + "px," + y * 4 + "px,0) scale(1.035)";
    const hue = "183,216,233";
    function glow(cx, cy, r, c, a) {
      let g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
      g.addColorStop(0, "rgba(" + c + "," + a + ")");
      g.addColorStop(1, "rgba(" + c + ",0)");
      ctx.fillStyle = g;
      ctx.fillRect(cx - r, cy - r, 2 * r, 2 * r);
    }
    glow(
      w * (0.47 + 0.12 * Math.sin(0.4 * t)),
      h * 0.82,
      h * 0.72,
      hue,
      0.09 + 0.03 * Math.sin(t),
    );
    ctx.lineWidth = 0.8;
    ctx.strokeStyle = "#c1faff";
    ctx.font = "11px monospace";
    for (let i = 0; i < particles.length; i++) {
      const [u, v, z] = particles[i];

      const cy = ((v + t * (0.56 + z * 1.15)) % 1) * (h + 60) - 30;
      const cx =
        ((u * (w + 180) - cy * 0.31 + 180 + x * z * 13) % (w + 180)) - 60;
      const len = 5 + z * z * 27;
      ctx.globalAlpha = 0.08 + z * z * 0.36;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx - len * 0.31, cy + len);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  function loop(now) {
    if (!visible || paused || document.hidden || !sky) return;
    frame = requestAnimationFrame(loop);
    if (now - last < 32) return;
    t += Math.min(0.055, (now - last) / 1000);
    last = now;
    x += (tx - x) * 0.09;
    y += (ty - y) * 0.09;
    draw();
  }
  function sync() {
    cancelAnimationFrame(frame);
    if (sky && visible && !paused && !document.hidden)
      frame = requestAnimationFrame(loop);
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
    cancelAnimationFrame(frame);
    sky = el;
    if (!sky) return;
    sky.insertAdjacentHTML(
      "afterbegin",
      '<div class="art"></div><canvas aria-hidden="true"></canvas><div class="veil"></div>',
    );
    sky.insertAdjacentHTML(
      "beforeend",
      `<div class="deck" role="group" aria-label="Scene controls"><button class="toggle"></button><button class="music" aria-label="Play The Rebel Path on YouTube">${play}<span><small>Night radio</small>The Rebel Path</span><div class="wave">${[6, 12, 18, 10, 22, 14, 8, 16, 8].map((a) => '<i style="height:' + a + 'px"></i>').join("")}</div></button></div>`,
    );
    const btn = sky.querySelector(".toggle");
    function change() {
      btn.innerHTML =
        (paused ? play : pause) + (paused ? "Resume rain" : "Pause rain");
      btn.title = paused ? "Resume motion" : "Pause motion";
      btn.setAttribute("aria-label", btn.title);
      draw();
      sync();
    }
    btn.onclick = () => {
      paused = !paused;
      if (paused) for (const el of waiting.keys()) reveal(el);
      root.classList.toggle("still", paused);
      resync();
      change();
    };
    sky.querySelector(".music").onclick = music;
    sky.onpointermove = (e) => {
      let r = sky.getBoundingClientRect();
      tx = ((e.clientX - r.left) / w) * 2 - 1;
      ty = ((e.clientY - r.top) / h) * 2 - 1;
    };
    sky.onpointerleave = () => (tx = ty = 0);
    size();
    change();
    observer = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      sync();
    });
    observer.observe(sky);
  }
  new MutationObserver(mount).observe(document.querySelector("main"), {
    childList: true,
  });
  window.addEventListener("resize", () => sky && size());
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
  if (auto.checked) music(true);
})();
