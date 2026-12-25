"use strict";
const $ = (s) => document.querySelector(s),
  main = $("#main"),
  dialog = $("dialog");
const gh = "https://github.com/",
  project = gh + "nagisanzenin/mitnc-pulse",
  base = "https://mitncpulse.dev/";
const fmt = (n) => n.toLocaleString("en-US"),
  date = (d) =>
    new Date(d).toLocaleString("en-GB", {
      dateStyle: "medium",
      timeStyle: "short",
    });
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const age = (d) => {
  const m = Math.max(0, Math.floor((Date.now() - Date.parse(d)) / 60000));
  return m < 1
    ? "just now"
    : m < 60
      ? m + "m ago"
      : m < 1440
        ? Math.floor(m / 60) + "h ago"
        : Math.floor(m / 1440) + "d ago";
};
const colors = {
  Migrated: "var(--migrated)",
  Born: "var(--born)",
  Added: "var(--added)",
  Unknown: "var(--unknown)",
  Left: "#d46653",
  Upgraded: "var(--gold)",
  Downgraded: "var(--added)",
};
const isVersionChange = (e) => e.type === "Upgraded" || e.type === "Downgraded";
const isAdoption = (e) => e.target === "MITNC" && !isVersionChange(e);
const label = (k) => (k === "Born" ? "Born MITNC" : k);
const tag = (k) => `<span class="tag ${k}">${label(k)}</span>`;
const count = (list, key) =>
  list.reduce((acc, r) => {
    const k = key(r);
    acc.set(k, (acc.get(k) || 0) + 1);
    return acc;
  }, new Map());
const sorted = (m) => [...m].sort((a, b) => b[1] - a[1]);
const options = (xs) =>
  xs.map((x) => `<option value="${esc(x)}">${esc(label(x))}</option>`).join("");
let data,
  all,
  active,
  events,
  achievementsById = new Map(),
  page,
  limit = 25,
  view;
const BADGE_TOP = 25;
const BADGE_SLOT_ORDER = [
  "daily-lang",
  "daily",
  "weekly-lang",
  "weekly",
  "monthly-lang",
  "monthly",
  "yearly-lang",
  "yearly",
  "rankings-lang",
  "rankings",
];
const BADGE_META = {
  daily: ["Daily trending", "Repository of the Day"],
  weekly: ["Weekly trending", "Repository of the Week"],
  monthly: ["Monthly trending", "Repository of the Month"],
  yearly: ["Yearly trending", "Repository of the Year"],
  rankings: ["Top starred", "Most Starred Repo"],
};
const tierOf = (rank) =>
  rank === 1 ? "gold" : rank === 2 ? "silver" : rank === 3 ? "bronze" : "cyan";
const cmpName = (a, b) => {
  const la = a.name.toLowerCase(),
    lb = b.name.toLowerCase();
  if (la !== lb) return la < lb ? -1 : 1;
  return a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
};
const badgeKind = (slot) => slot.replace(/-lang$/, "");
const badgePath = (id, slot, dark = false) =>
  `badges/trending/${id}/${slot}${dark ? "-dark" : ""}.svg`;
const badgeUrl = (id, slot, dark = false) => base + badgePath(id, slot, dark);
const hasBadge = (id, slot, lang = null) => {
  const entry = achievementsById.get(id)?.[slot];
  return Boolean(entry && (!lang || entry.language === lang));
};
function computeAchievements() {
  const byId = new Map();
  if (data.badges && typeof data.badges === "object") {
    for (const [id, slots] of Object.entries(data.badges)) {
      byId.set(Number(id), slots);
    }
    achievementsById = byId;
    return;
  }
  const achieved = data.updated.slice(0, 10);
  const put = (id, slot, entry) => {
    let map = byId.get(id);
    if (!map) {
      map = {};
      byId.set(id, map);
    }
    const prev = map[slot];
    if (
      !prev ||
      (slot.endsWith("-lang") && prev.language !== entry.language) ||
      entry.rank < prev.rank
    )
      map[slot] = { ...entry };
  };
  for (const r of all) {
    if (r.achievements) {
      for (const [slot, entry] of Object.entries(r.achievements))
        put(r.id, slot, entry);
    }
  }
  const boards = [
    ["daily", movers(24).map((x) => x.r)],
    ["weekly", movers(168).map((x) => x.r)],
    [
      "rankings",
      active
        .filter((r) => r.stars > 0)
        .sort((a, b) => b.stars - a.stars || cmpName(a, b)),
    ],
  ];
  for (const [kind, ordered] of boards) {
    ordered.slice(0, BADGE_TOP).forEach((r, i) => {
      put(r.id, kind, { rank: i + 1, achieved });
    });
    const counts = new Map();
    for (const r of ordered) {
      if (!r.language || r.language === "Other") continue;
      const n = (counts.get(r.language) || 0) + 1;
      if (n > BADGE_TOP) continue;
      counts.set(r.language, n);
      put(r.id, `${kind}-lang`, { rank: n, language: r.language, achieved });
    }
  }
  achievementsById = byId;
}
function repoAchievements(r) {
  if (r.license !== "MITNC" || r.fork) return [];
  const map = achievementsById.get(r.id);
  if (!map) return [];
  return BADGE_SLOT_ORDER.filter(
    (slot) => map[slot] && BADGE_META[badgeKind(slot)],
  ).map((slot) => {
    const entry = map[slot];
    const kind = badgeKind(slot);
    return {
      slot,
      kind,
      rank: entry.rank,
      language: slot.endsWith("-lang") ? entry.language : null,
      achieved: entry.achieved || "",
      lightSrc: badgePath(r.id, slot, false),
      darkSrc: badgePath(r.id, slot, true),
      lightUrl: badgeUrl(r.id, slot, false),
      darkUrl: badgeUrl(r.id, slot, true),
    };
  });
}
function normalizeRepoQuery(raw) {
  const trimmed = String(raw || "").trim();
  const isUrl = /^https?:\/\/github\.com\//i.test(trimmed);
  let clean = trimmed
    .replace(/^https?:\/\/github\.com\//i, "")
    .replace(/[?#].*$/, "")
    .replace(/\/+$/, "")
    .replace(/\.git$/i, "");
  if (isUrl) clean = clean.replace(/^([^/]+\/[^/]+)\/.*$/, "$1");
  return clean;
}
function licenseBadgeCode(r, theme, format) {
  const repoUrl = `${base}#repo/${r.name}`;
  const darkSrc = `${base}badges/${r.id}.svg`;
  const lightSrc = `${base}badges/${r.id}-light.svg`;
  if (theme === "system") {
    return `<a href="${repoUrl}" target="_blank" rel="noopener noreferrer">\n  <picture>\n    <source media="(prefers-color-scheme: dark)" srcset="${darkSrc}"/>\n    <img src="${lightSrc}" alt="${r.name} | MITNC Pulse" height="24"/>\n  </picture>\n</a>`;
  }
  const src = theme === "light" ? lightSrc : darkSrc;
  if (format === "html") {
    return `<a href="${repoUrl}" target="_blank" rel="noopener noreferrer"><img src="${src}" alt="${r.name} | MITNC Pulse" height="24"/></a>`;
  }
  return `[![MITNC Pulse](${src})](${repoUrl})`;
}
function renderMedalCards(r, achs) {
  return achs
    .map((ach) => {
      const [groupLabel, suffix] = BADGE_META[ach.kind];
      const scope = ach.language || "All languages";
      const note = ach.achieved ? ` · Observed ${ach.achieved}` : "";
      return `<div class="badge-card" data-tier="${tierOf(ach.rank)}"><div class="badge-card-meta"><strong>${esc(groupLabel)} · ${esc(scope)}</strong><small>#${ach.rank}${esc(note)}</small></div>
  <div class="badge-card-art"><img src="${ach.darkSrc}" alt="${esc(r.name)} #${ach.rank} ${esc(suffix)}" width="250" height="55"></div>
  <div class="badge-card-actions"><button type="button" class="embed-copy" data-copy-repo="${r.id}" data-copy-slot="${ach.slot}">Copy embed</button><button type="button" class="embed-trigger" data-badge-repo="${r.id}" data-badge-slot="${ach.slot}">&lt;/&gt; Customize</button></div></div>`;
    })
    .join("");
}
function renderLicensePlateSection(
  r,
  licenseTheme,
  licenseFormat,
  compact = false,
) {
  const verified = r.license === "MITNC";
  const cls = compact
    ? "panel box badge-workbench-card badge-license-compact"
    : "repo-license-workbench";
  return `<section class="${cls}">
  <div class="row">
    <h2>License status plate</h2>
    <div class="badge-license-toggles">
      <div class="segments" role="group" aria-label="License badge theme">
        <button type="button" data-license-theme="system" aria-pressed="${licenseTheme === "system"}" class="${licenseTheme === "system" ? "chosen" : ""}">System</button>
        <button type="button" data-license-theme="dark" aria-pressed="${licenseTheme === "dark"}" class="${licenseTheme === "dark" ? "chosen" : ""}">Dark</button>
        <button type="button" data-license-theme="light" aria-pressed="${licenseTheme === "light"}" class="${licenseTheme === "light" ? "chosen" : ""}">Light</button>
      </div>
      <div class="segments" id="license-format-group" role="group" aria-label="License badge format"${licenseTheme === "system" ? " hidden" : ""}>
        <button type="button" data-license-format="markdown" aria-pressed="${licenseFormat === "markdown"}" class="${licenseFormat === "markdown" ? "chosen" : ""}">Markdown</button>
        <button type="button" data-license-format="html" aria-pressed="${licenseFormat === "html"}" class="${licenseFormat === "html" ? "chosen" : ""}">HTML</button>
      </div>
    </div>
  </div>
  <div class="badge-license-deck">
    <div class="badge-license-pair">
      <div class="preview-stage dark compact"><span class="stage-tag">Dark</span><img src="badges/${r.id}.svg" alt="MITNC ${verified ? "verified" : "inactive"} (dark)" height="24"></div>
      <div class="preview-stage light compact"><span class="stage-tag">Light</span><img src="badges/${r.id}-light.svg" alt="MITNC ${verified ? "verified" : "inactive"} (light)" height="24"></div>
    </div>
    <div class="badge-license-snippet">
      <pre id="license-code"></pre>
      <button type="button" id="copy-license">Copy</button>
    </div>
  </div>
</section>`;
}
function bindBadgeWorkbench(root, r, state) {
  const syncLicense = () => {
    root.querySelectorAll("[data-license-theme]").forEach((b) => {
      const on = b.dataset.licenseTheme === state.theme;
      b.classList.toggle("chosen", on);
      b.setAttribute("aria-pressed", String(on));
    });
    const fmtGroup = root.querySelector("#license-format-group");
    if (fmtGroup) fmtGroup.hidden = state.theme === "system";
    if (state.theme === "system") state.format = "html";
    root.querySelectorAll("[data-license-format]").forEach((b) => {
      const on = b.dataset.licenseFormat === state.format;
      b.classList.toggle("chosen", on);
      b.setAttribute("aria-pressed", String(on));
    });
    const code = root.querySelector("#license-code");
    if (code) code.textContent = licenseBadgeCode(r, state.theme, state.format);
    const copyBtn = root.querySelector("#copy-license");
    if (copyBtn) copyBtn.textContent = "Copy";
  };
  syncLicense();
  root.onclick = async (e) => {
    const themeBtn = e.target.closest("[data-license-theme]");
    if (themeBtn) {
      state.theme = themeBtn.dataset.licenseTheme;
      if (state.theme !== "system" && state.format === "html")
        state.format = "markdown";
      syncLicense();
      return;
    }
    const fmtBtn = e.target.closest("[data-license-format]");
    if (fmtBtn) {
      state.format = fmtBtn.dataset.licenseFormat;
      syncLicense();
      return;
    }
    if (e.target.closest("#copy-license")) {
      try {
        await navigator.clipboard.writeText(
          root.querySelector("#license-code").textContent,
        );
        const btn = root.querySelector("#copy-license");
        if (btn) btn.textContent = "Copied";
      } catch {
        const btn = root.querySelector("#copy-license");
        if (btn) btn.textContent = "Select code";
      }
      return;
    }
    const copyBtn = e.target.closest("[data-copy-slot]");
    if (copyBtn) {
      const ach = repoAchievements(r).find(
        (a) => a.slot === copyBtn.dataset.copySlot,
      );
      if (!ach) return;
      try {
        await navigator.clipboard.writeText(
          badgeEmbedCode(r, ach, "system", "html"),
        );
        if (copyBtn.isConnected) {
          copyBtn.textContent = "Copied";
          setTimeout(() => {
            if (copyBtn.isConnected) copyBtn.textContent = "Copy embed";
          }, 1800);
        }
      } catch {
        openBadgeDialog(r, ach);
      }
    }
  };
}
function badgeEmbedCode(r, ach, theme, format) {
  const repoUrl = `${base}#repo/${r.name}`;
  const alt = `${r.name} | MITNC Pulse`;
  if (theme === "system") {
    return `<a href="${repoUrl}" target="_blank" rel="noopener noreferrer">\n  <picture>\n    <source media="(prefers-color-scheme: dark)" srcset="${ach.darkUrl}"/>\n    <img src="${ach.lightUrl}" alt="${alt}" width="250" height="55"/>\n  </picture>\n</a>`;
  }
  const src = theme === "dark" ? ach.darkUrl : ach.lightUrl;
  if (format === "markdown") return `[![${alt}](${src})](${repoUrl})`;
  return `<a href="${repoUrl}" target="_blank" rel="noopener noreferrer"><img src="${src}" alt="${alt}" width="250" height="55"/></a>`;
}
function openBadgeDialog(r, initialAch) {
  const achs = repoAchievements(r);
  let ach = initialAch;
  let theme = "system";
  let format = "html";
  dialog.classList.add("badge-dialog");
  const slotPicker =
    achs.length > 1
      ? `<div class="badge-group badge-slot-group"><small>Badge</small><select id="badge-slot" aria-label="Choose achievement badge">${achs
          .map((item) => {
            const [label] = BADGE_META[item.kind];
            const scope = item.language || "All languages";
            return `<option value="${esc(item.slot)}"${item.slot === ach.slot ? " selected" : ""}>${esc(label)} · ${esc(scope)} (#${item.rank})</option>`;
          })
          .join("")}</select></div>`
      : "";
  $("#panel").innerHTML = `<h2>Embed MITNC Pulse badge</h2>
 <p id="badge-summary"></p>
 <div class="badge-controls">
  ${slotPicker}
  <div class="badge-group"><small>Theme</small><div class="segments" role="group" aria-label="Badge theme">
   <button type="button" data-theme-choice="light" aria-pressed="false">Light</button>
   <button type="button" data-theme-choice="dark" aria-pressed="false">Dark</button>
   <button type="button" data-theme-choice="system" aria-pressed="true" class="chosen">System</button>
  </div></div>
  <div class="badge-group" id="format-group"><small>Format</small><div class="segments" role="group" aria-label="Embed format">
   <button type="button" data-format-choice="html" aria-pressed="true" class="chosen">HTML</button>
   <button type="button" data-format-choice="markdown" aria-pressed="false">Markdown</button>
  </div></div>
 </div>
 <small id="theme-note"></small>
 <div id="badge-preview" class="badge-preview"></div>
 <div class="row"><h3>Embed code</h3><button type="button" id="copy-embed">Copy</button></div>
 <pre id="embed-code"></pre>
 <small>Badge updates automatically if the repository earns a better rank on MITNC Pulse.</small>`;
  function sync() {
    const [groupLabel] = BADGE_META[ach.kind];
    const scope = ach.language || "All languages";
    $("#badge-summary").innerHTML =
      `Add this badge to your website or GitHub README to highlight <strong>${esc(r.name)}</strong> (${esc(groupLabel)} · ${esc(scope)} · #${ach.rank}).`;
    $("#panel")
      .querySelectorAll("[data-theme-choice]")
      .forEach((b) => {
        const on = b.dataset.themeChoice === theme;
        b.classList.toggle("chosen", on);
        b.setAttribute("aria-pressed", String(on));
      });
    const formatGroup = $("#format-group");
    formatGroup.hidden = theme === "system";
    if (theme === "system") format = "html";
    $("#panel")
      .querySelectorAll("[data-format-choice]")
      .forEach((b) => {
        const on = b.dataset.formatChoice === format;
        b.classList.toggle("chosen", on);
        b.setAttribute("aria-pressed", String(on));
      });
    $("#theme-note").textContent =
      theme === "system"
        ? "Uses <picture> so GitHub READMEs switch automatically with the reader’s light or dark theme."
        : theme === "dark"
          ? "Fixed dark badge tuned for dark README themes and sites."
          : "Fixed light badge tuned for light README themes and sites.";
    const preview = $("#badge-preview");
    preview.classList.toggle("dual", theme === "system");
    const lightCard = `<div class="preview-stage light"><span class="stage-tag">GitHub Light</span><img src="${ach.lightSrc}" alt="${esc(r.name)} light badge" width="250" height="55"></div>`;
    const darkCard = `<div class="preview-stage dark"><span class="stage-tag">GitHub Dark</span><img src="${ach.darkSrc}" alt="${esc(r.name)} dark badge" width="250" height="55"></div>`;
    preview.innerHTML =
      theme === "system"
        ? lightCard + darkCard
        : theme === "dark"
          ? darkCard
          : lightCard;
    $("#embed-code").textContent = badgeEmbedCode(r, ach, theme, format);
    $("#copy-embed").textContent = "Copy";
  }
  if ($("#badge-slot")) {
    $("#badge-slot").onchange = (e) => {
      const next = achs.find((item) => item.slot === e.target.value);
      if (next) {
        ach = next;
        sync();
      }
    };
  }
  $("#panel").onclick = async (e) => {
    const t = e.target.closest("[data-theme-choice]");
    if (t) {
      theme = t.dataset.themeChoice;
      sync();
      return;
    }
    const f = e.target.closest("[data-format-choice]");
    if (f) {
      format = f.dataset.formatChoice;
      sync();
      return;
    }
    if (e.target.closest("#copy-embed")) {
      try {
        await navigator.clipboard.writeText($("#embed-code").textContent);
        const btn = $("#copy-embed");
        if (btn) btn.textContent = "Copied";
      } catch {
        const btn = $("#copy-embed");
        if (btn) btn.textContent = "Select code below";
      }
    }
  };
  sync();
  dialog.showModal();
}
const link = (r) =>
  `<a class="name" href="#repo/${r.name}"><img alt="" width="26" height="26" loading="lazy" src="https://avatars.githubusercontent.com/u/${r.owner}?s=52"><b><span>${r.name.split("/")[0]} / </span>${r.name.split("/")[1]}</b></a>`;
const status = () => {
  const d = data.search,
    late = Date.now() - Date.parse(d) > 900000;
  if (failed)
    return `<a class="status late" href="${project}/actions">Refresh failed · Showing saved data ↗</a>`;
  if (late || data.warnings?.length)
    return `<a class="status late" href="https://github.com/nagisanzenin/mitnc-pulse/actions/workflows/pulse.yml" title="View workflow runs"><i class="dot"></i>${late ? "Delayed" : "Partial scan"} · Last search ${age(d)} ↗</a>`;
  return `<a class="status" href="${project}/actions/workflows/pulse.yml" title="${date(d)}"><i class="dot"></i>Last search ${age(d)} ↗</a>`;
};
const overflowButton = $("#overflow");
function closePages() {
  overflowButton.setAttribute("aria-expanded", "false");
}
overflowButton.onclick = () =>
  overflowButton.setAttribute(
    "aria-expanded",
    overflowButton.getAttribute("aria-expanded") !== "true",
  );
document.addEventListener("click", (e) => {
  if (e.target !== overflowButton) closePages();
});
document.addEventListener("focusin", (e) => {
  if (!e.target.closest("nav")) closePages();
});
document.addEventListener("keydown", (e) => {
  if (
    e.key === "Escape" &&
    overflowButton.getAttribute("aria-expanded") === "true"
  ) {
    closePages();
    overflowButton.focus();
  }
});
function intro(title, desc) {
  return `<div class="row intro"><div><h1>${title}</h1><p>${desc}</p></div>${status()}</div>`;
}
function chart() {
  const hours = Number($("#period").value),
    step = hours === 24 ? 3600000 : 86400000;
  const n = hours === 24 ? 24 : hours / 24,
    end = Date.parse(data.updated) + 1 - step;
  const groups = Array.from({ length: n }, (_, i) => ({
    t: end - (n - 1 - i) * step,
    v: {},
    total: 0,
  }));
  for (const { e } of events) {
    const g = groups[Math.floor((Date.parse(e.date) - groups[0].t) / step)];
    if (!g || !isAdoption(e) || e.date > data.updated) continue;
    g.v[e.type] = (g.v[e.type] || 0) + 1;
    g.total++;
  }
  const peak = groups.reduce((a, b) => (a.total > b.total ? a : b));
  const total = groups.reduce((sum, g) => sum + g.total, 0);
  const max = Math.ceil(Math.max(1, peak.total) / 4) * 4;
  const w = 568 / n;
  const time = (g) => {
    const d = new Date(g.t).toISOString();
    return (hours === 24 ? d.slice(11, 16) : d.slice(5, 10)) + " UTC";
  };
  const keys = ["Migrated", "Born", "Added", "Unknown"];
  const readout = (g) =>
    `<span>${g === peak ? "Peak · " : ""}${time(g)}</span><strong>${fmt(g.total)} events</strong>`;
  let svg = "";
  for (let i = 0; i <= 4; i++) {
    const y = 164 - 38 * i;
    svg += `<path class="gridline" d="M40 ${y}H608"/><text x="31" text-anchor="end" y="${y + 4}">${fmt((max * i) / 4)}</text>`;
  }
  groups.forEach((g, i) => {
    const x = 40 + i * w;
    const t = new Date(g.t).toISOString();
    const tick = hours === 24 ? t.slice(11, 16) : t.slice(5, 10);
    let y = 164;
    const stack = keys
      .map((k) => {
        const h = ((g.v[k] || 0) * 152) / max;
        y -= h;
        return h
          ? `<rect x="${x + w * 0.18}" width="${w * 0.64}" y="${y}" height="${h}" fill="${k === "Migrated" ? "url(#aqua)" : colors[k]}"/>`
          : "";
      })
      .join("");
    const mark = `<rect class="cursor" x="${x}" y="3" width="${w}" height="165"/><g class="stack" style="--lag:${Math.round((i * 280) / n)}ms">${stack}<rect x="${x + w * 0.18}" y="${y - 1}" width="${w * 0.64}" height="1.5" fill="${g === peak ? "var(--gold)" : "#c4fbff"}"/></g>`;
    svg += g.total
      ? `<a data-column="${i}" href="#live?from=${g.t}&amp;step=${step}" aria-label="${t.slice(0, 19)} UTC, ${g.total} events">${mark}</a>`
      : `<g data-column="${i}">${mark}</g>`;
    if (i % Math.ceil(n / 6) === 0 || n === 7)
      svg += `<text x="${x + w * 0.5}" y="187" text-anchor="middle">${tick}</text>`;
  });
  $("#period")
    .querySelectorAll("button")
    .forEach((b) => b.setAttribute("aria-pressed", Number(b.value) === hours));
  $("#plot").innerHTML =
    `<div class="readout"><span>${fmt(total)} events</span><div>${readout(peak)}</div></div>
  <svg role="group" aria-label="Adoption events by UTC ${hours === 24 ? "hour" : "day"}" viewBox="0 0 620 198"><defs><linearGradient id="aqua" x2="0%" y2="100%"><stop stop-color="#67f1ee"/><stop offset="1" stop-color="#19888f"/></linearGradient></defs>${svg}</svg>`;
  const info = $(".readout div");
  const legend = [...document.querySelectorAll(".legend a")];
  function inspect(group) {
    info.innerHTML = readout(group || peak);
    legend.forEach((a, i) => {
      const kind = keys[i];
      a.querySelector("output").textContent = group
        ? fmt(group.v[kind] || 0)
        : "";
      a.href = group
        ? `#live?kind=${kind}&from=${group.t}&step=${step}`
        : `#live?kind=${kind}&from=${groups[0].t}&step=${n * step}`;
    });
  }
  inspect(null);
  for (const col of $("#plot").querySelectorAll("[data-column]")) {
    col.onpointerenter = col.onfocus = () => {
      inspect(groups[+col.dataset.column]);
    };
    col.onpointerleave = col.onblur = () => {
      inspect(null);
    };
  }
}
function migrationRows(licenses) {
  return licenses.map(([name, n]) => ({
    name: name === "PolyForm-Noncommercial-1.0.0" ? "PolyForm NC" : name,
    n,
    color: colors.Migrated,
    href: filterLink("prev", name, "migrations"),
    hint: "Migrated from " + name,
  }));
}

// Both Born and Added store "None". Link by event type to keep them distinct.
function originFlow(licenses, rest, kinds) {
  if (!active.length) return "<p>No active repositories yet.</p>";
  const rows = migrationRows(licenses);
  for (const [kind, name, hint] of [
    ["Added", "Added", "No supported root license file in the parent commit"],
    ["Born", "Born MITNC", "MITNC in the first visible commit"],
    [
      "Unknown",
      "Unidentified",
      "Other or unclear prior terms, including variants and multiple files",
    ],
  ]) {
    const n = kinds.get(kind);
    if (n)
      rows.push({
        name,
        n,
        color: colors[kind],
        href: filterLink("kind", kind, "active"),
        hint,
      });
  }
  if (rest.length)
    rows.push({
      name: "+" + rest.length + " licenses",
      n: rest.reduce((sum, [, n]) => sum + n, 0),
      color: colors.Migrated,
      hint: "See all remaining recognized licenses",
    });
  rows.sort((a, b) => b.n - a.n);
  return ribbons(rows, "active");
}

function ribbons(rows, target) {
  const total = rows.reduce((sum, row) => sum + row.n, 0);
  // Each ribbon starts in its own 44-unit row, then meets the common
  // destination. Only the horizontal axis stretches with the card width.
  const height = rows.length * 44;
  let dest = height * 0.18;
  const links = rows
    .map(({ name, n, color, href, hint }, i) => {
      const share = (100 * n) / total;
      const pct = share < 0.1 ? "<0.1%" : share.toFixed(1) + "%";
      const dy = (n / total) * height * 0.64;
      const y = dest - 44 * i;
      dest += dy;
      const sy = Math.min(14, Math.max(2, dy / 2));
      const description = esc(hint + " · " + fmt(n) + " repos · " + pct);
      return `<${href ? 'a href="' + href + '"' : 'button id="more-licenses" aria-haspopup="dialog"'} class="origin" style="--source:${color}" title="${description}" aria-label="${esc(name)} · ${description}">
      <span>${esc(name)}</span><b>${fmt(n)}</b><small>${esc(pct)}</small>
      <svg viewBox="0 0 100 44" preserveAspectRatio="none" aria-hidden="true">
      <defs><linearGradient id="band${i}"><stop stop-color="${color}" stop-opacity=".85"/><stop offset=".56" stop-color="${color}" stop-opacity=".3"/><stop offset="1" stop-color="#fff34d" stop-opacity=".72"/></linearGradient></defs>
      <path fill="url(#band${i})" d="M0 ${22 - sy} C45 ${22 - sy} 55 ${y} 100 ${y} v${dy} C55 ${y + dy} 45 ${22 + sy} 0 ${22 + sy}Z"/>
      <rect fill="${color}" x="0" width="2.6" y="${22 - sy}" height="${2 * sy}"/></svg>
      </${href ? "a" : "button"}>`;
    })
    .join("");
  return `<div class="flow">${links}
    <a class="sink" href="#${target}"><strong>MITNC</strong>${fmt(total)}</a></div>`;
}
function bars(pairs, key = "prev") {
  const max = pairs[0]?.[1] || 1;
  return (
    pairs
      .map(
        ([k, v]) =>
          `<a class="source" href="${filterLink(key, k, key === "prev" ? "migrations" : "active")}"><div class="row"><span>${esc(k)}</span><b>${fmt(v)}</b></div><div class="bar"><div style="width:${(100 * v) / max}%"></div></div></a>`,
      )
      .join("") || "<p>No results yet.</p>"
  );
}
function versionChart() {
  const counts = count(active, (r) => r.version);
  const versions = ["1.0", "1.1"].map((version) => {
    const n = counts.get(version) || 0;
    const share = active.length ? (100 * n) / active.length : 0;
    const percent = share > 0 && share < 0.1 ? "<0.1%" : share.toFixed(1) + "%";
    return {
      version,
      n,
      share,
      percent,
      href: filterLink("version", version, "active"),
    };
  });
  return `<section class="versions box" aria-label="License version distribution">
    <div class="version-head"><h2>License versions</h2><a href="#live?kind=Upgraded">Upgrade history →</a></div>
    <div class="version-chart">
    <div class="version-track" aria-hidden="true">${versions.map(({ share }) => `<i style="width:${share}%"></i>`).join("")}</div>
    <div class="version-keys">${versions.map(({ version, n, percent, href }) => `<a href="${href}"><i></i><span>MITNC ${version}</span><b>${fmt(n)}</b><small>${esc(percent)}</small></a>`).join("")}</div>
    </div></section>`;
}
function overview(refresh = false, period = "24") {
  const migrated = active.filter((r) => r.last.type === "Migrated");
  const kinds = count(active, (r) => r.last.type);
  const licenses = sorted(count(migrated, (r) => r.last.previous));
  const rest = licenses.length > 4 ? licenses.splice(3) : [];
  const totalStars = active.reduce((sum, r) => sum + r.stars, 0);
  const stats = [
    ["Total stars", totalStars, "Across active repos", "rankings"],
    ["Migrated", migrated.length, "From another license", "migrations"],
    [
      "Added",
      kinds.get("Added") || 0,
      "No prior root license",
      "active?kind=Added",
    ],
    ["Born MITNC", kinds.get("Born") || 0, "From the first commit", "new"],
    [
      "Unknown",
      kinds.get("Unknown") || 0,
      "Prior terms unclear",
      "active?kind=Unknown",
    ],
    [
      "Unique owners",
      new Set(active.map((r) => r.owner)).size,
      "Users and organizations",
      "rankings?by=owners",
    ],
  ];
  const lastDay = active.filter((r) => {
    const elapsed = Date.parse(data.updated) - Date.parse(r.last.date);
    return elapsed >= 0 && elapsed < 86400000;
  }).length;
  const icons = [
    "M12 2 15 8.6 22.2 9.5 17 14.6 18.4 22 12 18.4 5.6 22 7 14.6 1.8 9.5 9 8.6Z",
    "M3 7h17l-4.5-4.5M21 17H4l4.5 4.5",
    "M5 3h10l4 4v14H5ZM12 9v8M8 13h8",
    "M12 1Q12 12 23 12Q12 12 12 23Q12 12 1 12Q12 12 12 1ZM19 1v6M16 4h6",
    "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9 9a3 3 0 1 1 5 2.2q-2 1.2-2 3M12 17h.01",
    "M15 21v-2c0-6-13-6-13 0v2M12.5 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM16 3a4 4 0 0 1 0 8M17 15q5 .5 5 4v2",
  ];
  if (!refresh) {
    $("#hero-slot").innerHTML = `<section class="sky">
      <div class="signal">GitHub license tracker</div>
      <h1><a href="#active"><b data-echo="${fmt(active.length)}"><span>${fmt(active.length)}</span><i aria-hidden="true" class="incandescence" data-value="${fmt(active.length)}"></i><i aria-hidden="true" class="afterglow" data-value="${fmt(active.length)}"></i></b>Repositories on <em>MITNC</em></a></h1>
      <div class="telemetry"><a class="daily" href="#last-day"><svg aria-hidden="true" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M1 12l5-5 3 3 6-7m-6 0h6v6"/></svg> <strong>+${fmt(lastDay)}</strong> in 24h</a>${status()}</div>
      <div class="scene-info"></div>
    </section>`;
  } else {
    const total = fmt(active.length);
    $(".sky h1 b span").textContent = total;
    $(".sky h1 b").dataset.echo = total;
    for (const layer of document.querySelectorAll(".sky h1 b [data-value]"))
      layer.dataset.value = total;
    $(".daily strong").textContent = "+" + fmt(lastDay);
  }
  main.innerHTML = `<div class="stats" ${refresh ? "data-refresh" : ""}>${stats.map(([title, v, note, to], i) => `<a class="stat box" href="#${to}"><div class="row"><strong><svg viewBox="0 0 24 24" width="17" height="17" stroke-width="1.7" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[i]}"/></svg>${title}</strong><span class="icon" aria-hidden="true">↗</span></div><b>${fmt(v)}</b><small>${note}</small></a>`).join("")}</div>
 <div class="charts"><section class="box chart"><div class="row"><h2>Adoption activity</h2><div id="period" role="group" aria-label="Activity period"><button value="24">24h</button><button value="168">7d</button><button value="720">30d</button></div></div><div id="plot"></div>
 <div class="legend">${Object.entries(colors)
   .slice(0, 4)
   .map(
     ([k, c]) =>
       `<a href="#live?kind=${k}"><i class="dot" style="background:${c}"></i>${label(k)}<output></output></a>`,
   )
   .join("")}</div></section>
 <section class="box chart movement"><div class="row"><h2>Adoption origins</h2><a href="#active">View all →</a></div>
 <p>How active repositories adopted MITNC</p>${originFlow(licenses, rest, kinds)}</section></div>
 ${versionChart()}
 <div class="row section recent"><h2>Recently detected</h2><svg class="trace" width="100" height="28" viewBox="0 0 100 28" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.5" d="M0 15H21L25 11L29 15H39L43 23L49 2L54 26L60 11L64 15H100"/></svg><a href="#live">Full feed →</a></div>${table(events.slice(0, 10))}
 <p class="section">Partial coverage · ${fmt(data.pending)} candidates queued · Forks excluded · <a href="#data">How we verify</a></p>`;
  if ($("#more-licenses")) {
    $("#more-licenses").onclick = () => {
      $("#panel").innerHTML =
        `<h2>More licenses</h2><p>Active migrations by previous license</p>${bars(rest)}`;
      dialog.showModal();
    };
  }
  document.querySelectorAll("#period button").forEach(
    (btn) =>
      (btn.onclick = () => {
        $("#period").value = btn.value;
        chart();
      }),
  );
  $("#period").value = period;
  chart();
}
function activity() {
  const live = page === "live";
  const args = params();
  const from = Number(args.get("from")),
    step = Number(args.get("step"));
  const windowed =
    live &&
    from > 0 &&
    from < 8640000000000000 &&
    [3600000, 86400000, 604800000, 2592000000].includes(step);
  const owner = args.get("owner");
  const activeOnly = ["active", "new", "migrations"].includes(page);
  const description = windowed
    ? `Adoptions from ${new Date(from).toISOString().slice(0, 19).replace("T", " ")} UTC · ${step === 3600000 ? "1 hour" : step === 86400000 ? "1 day" : step / 86400000 + " days"}`
    : owner
      ? "Active repositories owned by " + esc(owner)
      : live
        ? "Search repositories or browse license changes as Pulse detects them."
        : activeOnly
          ? "Currently verified MITNC projects."
          : "Search by project name, owner, or GitHub URL.";

  const custom = {
    "all-time": [
      "All-time adoption",
      "Each project appears once at its latest recorded adoption, even if it later left MITNC.",
    ],
    migrated: [
      "All-time migrations",
      "Each project appears once at its latest recorded switch from a recognized license.",
    ],
    "last-day": [
      "Adoptions in 24 hours",
      "Active projects whose latest adoption commit falls in the 24 hours ending " +
        date(data.updated) +
        ".",
    ],
  }[page];
  function visibleEvents(r) {
    if (activeOnly && r.license !== "MITNC") return [];
    if (owner && ownerOf(r) !== owner) return [];
    if (windowed)
      return r.events.filter(
        (e) =>
          isAdoption(e) &&
          e.date <= data.updated &&
          Date.parse(e.date) >= from &&
          Date.parse(e.date) < from + step,
      );
    if (live) return $("#latest")?.checked ? [r.latest] : r.events;
    if (page === "last-day") {
      const elapsed = Date.parse(data.updated) - Date.parse(r.last.date);
      return r.license === "MITNC" && elapsed >= 0 && elapsed < 86400000
        ? [r.last]
        : [];
    }
    if (custom) {
      const event = r.events.findLast((e) =>
        page === "migrated" ? e.type === "Migrated" : isAdoption(e),
      );
      return event ? [event] : [];
    }
    return [r.last];
  }
  const currentVersion = activeOnly || page === "last-day";
  const eventTypes =
    live && !windowed ? Object.keys(colors) : Object.keys(colors).slice(0, 4);
  const preset = { new: "Born", migrations: "Migrated" }[page];
  main.innerHTML =
    (custom ? intro(...custom) : intro("Activity", description)) +
    `${live ? `<div class="tools"><span id="checked" aria-live="polite">Snapshot ${new Date(data.updated).toLocaleTimeString()}</span><a href="feed.xml">RSS ↗</a><button id="refresh">↻ Refresh</button></div>` : ""}${page === "migrations" ? migrationMap() : ""}<div class="filters"><input type="search" aria-label="Repository" placeholder="Search repo, owner or GitHub URL…"><select id="kind" aria-label="Event">${options(["All events", ...eventTypes])}</select><select id="version" aria-label="${currentVersion ? "Current MITNC version" : "MITNC version at event"}"><option value="">All versions</option><option value="1.1">MITNC 1.1</option><option value="1.0">MITNC 1.0</option></select><select id="lang" aria-label="Language">${options(["All languages", ...new Set(all.map((r) => r.language).sort())])}</select><select id="prev" aria-label="Previous license">${options(["All origins", ...new Set(all.flatMap((r) => r.events.map((e) => e.previous)).sort())])}</select>
 <select id="order" aria-label="Sort by">${options(live && !windowed ? ["Recently detected", "Most stars", "Oldest commit", "Latest commit"] : ["Newest", "Most stars", "Oldest"])}</select></div>
 <div class="row filter-summary"><div><small id="total"></small> · <a id="reset" href="#live">Reset</a></div><div class="filter-options">${live && !windowed ? '<label><input id="latest" type="checkbox"> Latest per repo</label>' : ""}<label><input id="forks" type="checkbox"> Include forks</label></div></div><div id="results" style="margin-top:12px"></div>`;
  $("#reset").onclick = (e) => {
    if (location.hash === e.currentTarget.hash) {
      e.preventDefault();
      render();
    }
  };
  if ($("#latest")) $("#latest").checked = args.get("latest") === "1";
  if (preset) $("#kind").value = preset;
  for (const key of ["prev", "kind", "lang", "version"])
    if (
      args.has(key) &&
      Array.from($("#" + key).options).some((o) => o.value === args.get(key))
    )
      $("#" + key).value = args.get(key);
  function filter() {
    const q = $("input[type=search]")
      .value.toLowerCase()
      .trim()
      .replace(/^https?:\/\/github.com\//, "")
      .replace(/\/$|\.git$/, "");
    view = all
      .filter(
        (r) =>
          ($("#forks").checked || !r.fork) &&
          r.name.toLowerCase().includes(q) &&
          (!$("#lang").selectedIndex || r.language === $("#lang").value),
      )
      .flatMap((r) => visibleEvents(r).map((e) => ({ r, e })))
      .filter(
        ({ r, e }) =>
          (!$("#kind").selectedIndex || e.type === $("#kind").value) &&
          (!$("#version").value ||
            $("#version").value ===
              (currentVersion
                ? r.version
                : e.version || e.previousVersion || "1.0")) &&
          (!$("#prev").selectedIndex || e.previous === $("#prev").value),
      )
      .sort((a, b) =>
        $("#order").value === "Recently detected"
          ? seen(b.e).localeCompare(seen(a.e)) ||
            byCommit(b.e).localeCompare(byCommit(a.e))
          : $("#order").selectedIndex === 1
            ? b.r.stars - a.r.stars
            : ($("#order").selectedIndex === 2 ? 1 : -1) *
              byCommit(a.e).localeCompare(byCommit(b.e)),
      );
    const unit = live && !$("#latest")?.checked ? "event" : "repo";
    $("#total").textContent =
      fmt(view.length) + " " + unit + (view.length === 1 ? "" : "s");
    $("#results").innerHTML =
      table(view.slice(0, limit)) +
      (view.length > limit ? '<button id="more">Load more</button>' : "");
    if ($("#clear-empty")) $("#clear-empty").onclick = $("#reset").onclick;
    if ($("#more"))
      $("#more").onclick = () => {
        limit += 50;
        filter();
      };
  }
  refreshView = filter;
  main.oninput = (event) => {
    if (event.target.id === "version") {
      const current = params();
      if (event.target.value) current.set("version", event.target.value);
      else current.delete("version");
      history.replaceState(
        null,
        "",
        "#" + page + (current.size ? "?" + current : ""),
      );
    }
    if (event.target.id === "latest") {
      const current = params();
      if (event.target.checked) current.set("latest", "1");
      else current.delete("latest");
      history.replaceState(
        null,
        "",
        "#live" + (current.size ? "?" + current : ""),
      );
    }
    limit = 25;
    filter();
  };
  filter();
}
function details(r) {
  if (!r) {
    main.innerHTML =
      "<h1>Repository not indexed</h1><p>Use Submit repo to request verification.</p>";
    return;
  }
  const url = base + "#repo/" + r.name;
  const achs = repoAchievements(r);
  const licenseState = { theme: "system", format: "html" };
  const achievementSection = achs.length
    ? `<section class="panel box achievements"><div class="row"><h2>Trending &amp; ranking medals <span class="badge-count">${achs.length}</span></h2><a href="#trending">View trending →</a></div>
 <p>Copy an adaptive Light/Dark <code>&lt;picture&gt;</code> embed in one click, or customize theme and format.</p>
 <div class="badge-grid">${renderMedalCards(r, achs)}</div></section>`
    : "";
  main.innerHTML = `<div class="repo-hero"><a href="#live">← Activity</a></div><div id="repo-workbench"><section class="panel box repo-card"><h1>${r.name}</h1>
 <p>${esc(r.language)} · ☆ ${fmt(r.stars)} · ${r.fork ? "Fork · " : ""}Last verified ${date(r.checked)} ${r.stale ? "· Recheck pending" : ""}</p>
 ${starDetail(r)}
 <h2>${r.license === "MITNC" ? `MITNC-${r.version} verified` : "No longer verified as MITNC"}</h2>
 <div class="actions"><a class="button primary" href="${gh + r.name}">GitHub ↗</a>${r.path ? `<a class="button" href="${gh + r.name}/blob/${r.head}/${r.path}">License evidence ↗</a>` : ""}<button id="share">Download share card</button><a class="button" href="#badges?repo=${r.name}">Badge workbench →</a></div>
 ${renderLicensePlateSection(r, licenseState.theme, licenseState.format, false)}</section>
 ${achievementSection}</div>
 <h2 class="section">Recorded history</h2>${table([...r.events].reverse().map((e) => ({ r, e })))}`;
  bindBadgeWorkbench($("#repo-workbench"), r, licenseState);
  $("#share").onclick = () => {
    const c = document.createElement("canvas");
    c.width = 1200;
    c.height = 630;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#123e36";
    ctx.fillRect(0, 0, 1200, 630);
    ctx.fillStyle = "#79f1bc";
    ctx.font = "bold 44px sans-serif";
    ctx.fillText("MITNC Pulse", 70, 105);
    ctx.fillStyle = "white";
    ctx.font = "bold 70px sans-serif";
    ctx.fillText(r.name, 70, 290, 1060);
    ctx.font = "38px sans-serif";
    ctx.fillText(
      `${label(r.last.type)}  ·  ${r.last.date.slice(0, 10)}  ·  ${fmt(r.stars)} stars`,
      70,
      385,
    );
    ctx.font = "26px sans-serif";
    ctx.fillText(url, 70, 555, 1050);
    const a = document.createElement("a");
    a.download = "pulse-" + r.id + ".png";
    a.href = c.toDataURL();
    a.click();
  };
}
function about() {
  main.innerHTML = `<article class="about">
  <div class="signal">License guide // 1.0 + 1.1</div>
  <h1>About MITNC</h1>
  <p class="lede">MITNC is a family of source-available licenses. The project calls version 1.1 <strong>MIT + No Capture</strong> and version 1.0 <strong>MIT + No Claude</strong>.</p>
  <div class="actions"><a class="button primary" href="${gh}the-shop/mitnc" target="_blank" rel="noopener">MITNC on GitHub ↗</a><a class="button" href="${gh}the-shop/mitnc/blob/v1.1/LICENSE">Read 1.1 ↗</a><a class="button" href="${gh}the-shop/mitnc/blob/v1.0/LICENSE">Read 1.0 ↗</a></div>
  <section><h2>What changed in 1.1?</h2><p>Version 1.0 names Anthropic in its exclusion. Version 1.1 defines exclusions by conduct, including how AI providers restrict research or access to models. Check the exact license in the repository and its Section 2 for the full criteria and exceptions.</p></section>
  <section><h2>How are upgrades counted?</h2><p>Pulse counts a repository once across both versions. Switching from 1.0 to 1.1 updates its current version and records an upgrade. The original adoption date and origin stay the same.</p><a href="#live?kind=Upgraded">Browse upgrades →</a></section>
  <section><h2>What does Pulse track?</h2><p>Pulse independently checks public GitHub repositories against both published license texts. Forks are excluded by default. A README mention alone doesn’t count.</p>
  <div class="actions"><a href="#active">Browse verified repositories →</a><a href="#badges">Get a badge →</a><a href="#data">How we verify →</a></div></section></article>`;
}
function badgesPage() {
  const initial = params().get("repo") || "";
  const featured = active
    .filter((r) => repoAchievements(r).length > 0)
    .sort(
      (a, b) =>
        repoAchievements(b).length - repoAchievements(a).length ||
        b.stars - a.stars ||
        cmpName(a, b),
    )
    .slice(0, 5);
  const sampleRepo = featured[0] || active[0];
  // Pull real representative badges across all 4 tiers from top-starred repos first.
  const byStars = active
    .slice()
    .sort((a, b) => b.stars - a.stars || cmpName(a, b));
  const tierSamples = [];
  for (const [key, label, match] of [
    ["gold", "#1 Gold", (a) => a.rank === 1 && !a.language],
    ["silver", "#2 Silver", (a) => a.rank === 2],
    ["bronze", "#3 Bronze", (a) => a.rank === 3],
    ["cyan", "#4–25 Cyan", (a) => a.rank >= 4],
  ]) {
    let found = null;
    for (const r of byStars) {
      const a = repoAchievements(r).find(match);
      if (a) {
        found = { key, label, r, a };
        break;
      }
    }
    if (!found && key === "gold") {
      for (const r of byStars) {
        const a = repoAchievements(r).find((x) => x.rank === 1);
        if (a) {
          found = { key, label, r, a };
          break;
        }
      }
    }
    if (found) tierSamples.push(found);
  }
  main.innerHTML =
    intro(
      "Get a badge",
      "Find any verified repository to copy its MITNC status plate or adaptive Top 25 achievement medals.",
    ) +
    `<section class="panel box badge-finder">
  <label class="badge-finder-label" for="badge-lookup">Repository URL or owner/name</label>
  <div class="badge-finder-row">
    <input id="badge-lookup" type="search" autocomplete="off" spellcheck="false" placeholder="https://github.com/owner/project or owner/repo" value="${esc(initial)}">
    <button type="button" id="badge-clear"${initial ? "" : " hidden"}>Clear</button>
  </div>
  <p class="badge-finder-hint">Search across ${fmt(active.length)} verified MITNC projects or paste any public GitHub URL.</p>
  ${
    featured.length
      ? `<div class="badge-picks"><span>Featured:</span>${featured
          .map(
            (r) =>
              `<button type="button" class="badge-pick" data-pick-repo="${esc(r.name)}">${esc(r.name)}</button>`,
          )
          .join("")}</div>`
      : ""
  }
</section>
<div id="badge-result" aria-live="polite"></div>`;
  const input = $("#badge-lookup");
  const clearBtn = $("#badge-clear");
  const result = $("#badge-result");
  const licenseState = { theme: "system", format: "html" };
  let activeTier = tierSamples[0]?.key || "gold";
  function renderOverviewCards() {
    const sampleLicense = sampleRepo
      ? `<div class="badge-license-pair">
          <div class="preview-stage dark compact"><span class="stage-tag">GitHub Dark</span><img src="badges/${sampleRepo.id}.svg" alt="MITNC verified (dark)" height="24"></div>
          <div class="preview-stage light compact"><span class="stage-tag">GitHub Light</span><img src="badges/${sampleRepo.id}-light.svg" alt="MITNC verified (light)" height="24"></div>
        </div>`
      : "";
    const metricStrip = `<div class="badge-metrics-showcase">
      <span class="badge-mini-label">Live site metric plates</span>
      <div class="badge-metrics-row">
        <img src="badges/repositories.svg" alt="MITNC repos count" height="24">
        <img src="badges/all-time.svg" alt="All-time adopters" height="24">
        <img src="badges/adoptions-24h.svg" alt="Adoptions in 24h" height="24">
        <img src="badges/migrated.svg" alt="Migrated repos" height="24">
        <img src="badges/owners.svg" alt="Unique owners" height="24">
      </div>
    </div>`;
    const tierBar = tierSamples.length
      ? `<div class="badge-tier-bar" role="group" aria-label="Preview medal tier">${tierSamples
          .map(
            (t) =>
              `<button type="button" class="tier-chip${t.key === activeTier ? " chosen" : ""}" data-tier-preview="${t.key}" aria-pressed="${t.key === activeTier}">${t.label}</button>`,
          )
          .join("")}</div>`
      : "";
    const currentSample =
      tierSamples.find((t) => t.key === activeTier) || tierSamples[0];
    const sampleAchievement = currentSample
      ? `<div class="badge-overview-dual">
          <div class="preview-stage dark"><span class="stage-tag">GitHub Dark · Midnight Rain</span><img src="${currentSample.a.darkSrc}" alt="${esc(currentSample.r.name)} dark badge" width="250" height="55"></div>
          <div class="preview-stage light"><span class="stage-tag">GitHub Light · Silver Overcast</span><img src="${currentSample.a.lightSrc}" alt="${esc(currentSample.r.name)} light badge" width="250" height="55"></div>
        </div>`
      : "";
    result.innerHTML = `<div class="badge-overview-grid">
  <section class="panel box badge-workbench-card">
    <div class="row"><h2>License &amp; metric plates</h2><span class="badge-pill">All verified repos</span></div>
    <p>Every indexed MITNC repository receives a chamfered dual-polarity status plate that updates automatically if the root license changes.</p>
    ${sampleLicense}
    ${metricStrip}
    ${sampleRepo ? `<div class="badge-overview-links"><button type="button" class="badge-pick" data-pick-repo="${esc(sampleRepo.name)}">Inspect ${esc(sampleRepo.name)} →</button></div>` : ""}
  </section>
  <section class="panel box badge-workbench-card">
    <div class="row"><h2>Trending &amp; ranking medals</h2><span class="badge-pill">Top ${BADGE_TOP} boards</span></div>
    <p>Active non-fork projects reaching Top ${BADGE_TOP} in Trending (24h/7d) or Rankings — overall or by primary language — unlock horological Light/Dark medals.</p>
    ${tierBar}
    ${sampleAchievement}
    <div class="badge-overview-links">${currentSample ? `<button type="button" class="badge-pick" data-pick-repo="${esc(currentSample.r.name)}">Inspect ${esc(currentSample.r.name)} →</button>` : ""}<a href="#trending">View Trending →</a><a href="#rankings">View Rankings →</a></div>
  </section>
</div>`;
    result.onclick = (e) => {
      const chip = e.target.closest("[data-tier-preview]");
      if (!chip) return;
      activeTier = chip.dataset.tierPreview;
      renderOverviewCards();
    };
  }
  function renderRepoWorkbench(r) {
    const achs = repoAchievements(r);
    const verified = r.license === "MITNC";
    const statusText = verified
      ? `MITNC-${r.version} verified`
      : "No longer verified as MITNC";
    const achievementsHtml = achs.length
      ? `<section class="panel box achievements">
  <div class="row"><h2>Trending &amp; ranking medals <span class="badge-count">${achs.length}</span></h2><a href="#trending">View trending →</a></div>
  <p>Copy an adaptive Light/Dark <code>&lt;picture&gt;</code> embed in one click, or customize theme and format.</p>
  <div class="badge-grid">${renderMedalCards(r, achs)}</div>
</section>`
      : `<section class="panel box badge-empty-ach">
  <h2>Trending &amp; ranking medals</h2>
  <p>${
    r.fork
      ? "Forks receive the license status plate above; Top 25 Trending and Ranking medals are reserved for active non-fork repositories."
      : !verified
        ? "This repository is no longer verified as MITNC, so new achievement medals are paused."
        : `No Top ${BADGE_TOP} Trending or Ranking medal yet. Reach the Top ${BADGE_TOP} in Trending (24h/7d) or Rankings — overall or within ${esc(r.language)} — and your dynamic achievement medal will unlock here automatically.`
  }</p>
  <div class="badge-overview-links"><a href="#trending">Explore Trending →</a><a href="#rankings">View Rankings →</a></div>
</section>`;
    result.innerHTML = `<div class="panel box badge-repo-bar">
  <div class="badge-repo-id"><span class="badge-avatar">${avatar(r)}</span><div><a href="#repo/${r.name}"><strong>${esc(r.name)}</strong></a><small>${esc(r.language)} · ☆ ${fmt(r.stars)}${r.fork ? " · Fork" : ""} · ${statusText}</small></div></div>
  <a class="badge-repo-link" href="#repo/${r.name}">Full history &amp; stats →</a>
</div>
${renderLicensePlateSection(r, licenseState.theme, licenseState.format, true)}
${achievementsHtml}`;
    bindBadgeWorkbench(result, r, licenseState);
  }
  function update(raw, pushUrl = false) {
    result.onclick = null;
    clearBtn.hidden = !raw.trim();
    const q = normalizeRepoQuery(raw);
    if (!q) {
      if (pushUrl) history.replaceState(null, "", "#badges");
      renderOverviewCards();
      return;
    }
    const exact = all.find((r) => r.name.toLowerCase() === q.toLowerCase());
    if (exact) {
      if (pushUrl) history.replaceState(null, "", "#badges?repo=" + exact.name);
      renderRepoWorkbench(exact);
      return;
    }
    const ql = q.toLowerCase();
    const matches = all
      .filter((r) => r.name.toLowerCase().includes(ql))
      .sort(
        (a, b) =>
          (b.license === "MITNC") - (a.license === "MITNC") ||
          b.stars - a.stars ||
          cmpName(a, b),
      )
      .slice(0, 8);
    const validName =
      /^[\w-]{1,39}\/[\w.-]{1,100}$/.test(q) && !q.includes("/.");
    const submitHref = `${project}/issues/new?title=${encodeURIComponent("Submit: " + q)}&body=${encodeURIComponent("Please verify " + gh + q)}`;
    if (matches.length) {
      result.innerHTML = `<section class="panel box badge-match-panel">
  <div class="row"><h2>Matching repositories</h2><small>${matches.length === 8 ? "Top 8 matches" : `${matches.length} ${matches.length === 1 ? "match" : "matches"}`}</small></div>
  <div class="badge-matches">${matches
    .map((r) => {
      const n = repoAchievements(r).length;
      const summary = n
        ? `${n} achievement ${n === 1 ? "badge" : "badges"} + license badge`
        : "License status badge";
      return `<button type="button" class="badge-match-row" data-pick-repo="${esc(r.name)}"><span class="badge-match-id">${avatar(r)}<strong>${esc(r.name)}</strong></span><span class="badge-match-meta">${esc(r.language)} · ☆ ${fmt(r.stars)} · ${summary}</span></button>`;
    })
    .join("")}</div>
  ${validName ? `<p class="badge-finder-hint">Looking for <strong>${esc(q)}</strong>? <a href="${submitHref}">Submit it on GitHub ↗</a></p>` : ""}
</section>`;
      return;
    }
    if (validName) {
      result.innerHTML = `<section class="panel box badge-empty-ach">
  <h2>${esc(q)} is not indexed yet</h2>
  <p>Submit the repository on GitHub so Pulse can verify its root MITNC-1.0 or MITNC-1.1 license. Once verified (usually within 5–10 minutes), Pulse closes the issue with your ready-to-paste README badge.</p>
  <div class="actions"><a class="button primary" href="${submitHref}">Submit ${esc(q)} on GitHub ↗</a></div>
</section>`;
      return;
    }
    result.innerHTML = `<section class="panel box badge-empty-ach">
  <p>No matching repository found for “${esc(q)}”. Enter <code>owner/repository</code> or paste a public GitHub URL.</p>
</section>`;
  }
  input.oninput = () => update(input.value, false);
  clearBtn.onclick = () => {
    input.value = "";
    update("", true);
    input.focus();
  };
  main.onclick = (e) => {
    const pick = e.target.closest("[data-pick-repo]");
    if (!pick) return;
    input.value = pick.dataset.pickRepo;
    update(input.value, true);
  };
  update(initial, false);
}
function methodology() {
  main.innerHTML =
    intro("Data & API", "Open snapshots of observed MITNC adoption.") +
    `<section class="panel box"><h2>Use the data</h2><div class="actions"><a class="button primary" href="api/v1.json">JSON API ↗</a><a class="button" href="feed.xml">RSS feed ↗</a><a class="button" href="${project}/blob/main/README.md">API guide ↗</a></div>
 <pre>GET ${base}api/v1.json</pre><p>Last run ${date(data.updated)} · ${fmt(data.pending)} queued candidates · ${data.errors} deferred checks in this batch. ${data.processed == null ? "" : fmt(data.processed) + " repositories checked."} Scans are scheduled every 5 minutes. GitHub can delay or skip runs.</p></section>
 <section class="panel box"><h2>How verification works</h2>
 <p>We search public GitHub commits and code, then compare root LICENSE, LICENCE or COPYING files with the pinned <a href="${gh}the-shop/mitnc/blob/v1.0/LICENSE">MITNC-1.0</a> and <a href="${gh}the-shop/mitnc/blob/v1.1/LICENSE">MITNC-1.1</a> texts. We normalize whitespace and a copyright block. Mentions alone never count.</p>
 <p>${tag("Upgraded")} A verified switch from 1.0 to 1.1. The reverse is a downgrade. Neither counts as a new adoption. Active lists show current versions. Activity shows the version at each event.</p>
 <p>${tag("Born")} The file appears in a root commit of the visible history. Imports and history rewrites may obscure earlier terms.</p>
 <p>${tag("Migrated")} The first parent has a recognizable prior license. Pulse estimates license names from text patterns, including AGPL, LGPL, MPL, ISC, Unlicense, WTFPL and CC0.</p>
 <p>${tag("Added")} No supported root file in the parent. This makes no claim about earlier licensing.</p>
 <p>${tag("Unknown")} MITNC is verified. The earlier file was unrecognized, a variant or one of multiple files. These origins appear as Unidentified in the chart.</p>
 <p>${tag("Left")} A later check found a replacement or removal. An inaccessible repository retains its last known status and is flagged for recheck.</p>
  <h2>Trending</h2><p>We take periodic snapshots of GitHub star counts and rank active projects by positive net change. Forks and projects marked stale are excluded. For each window we compare the most recent sample with the last known count at the start of the window, or the first available sample if history is shorter. Click a repository for its measurement times. Star counts are refreshed in batches, so not every project is sampled on every run.</p>
  <h2>Coverage limits</h2><p>Counts reflect last verified states, excluding forks. Pulse matches the standard MITNC text after normalizing whitespace and removing a copyright line. Extra scope clauses can cause a repository to be classified as a variant and excluded. We include verified commits from before Pulse launched. Owner IDs count accounts, not individuals. The activity feed and RSS use detection time. The chart uses commit time in UTC. If a commit is dated after the snapshot, the list uses detection time for sorting and flags clock skew. Search indexing, result caps, alternate filenames, and changes between checks can leave gaps. Historical discovery starts with the most recent adoption. MITNC is source-available. This tracker provides evidence, not legal advice.</p>
  <h2>Traffic</h2><p>Page visits are counted with Cloudflare Web Analytics, without cookies.</p><a href="${project}/issues/new">Report a correction ↗</a></section>`;
}
$("#submit").onclick = () => {
  dialog.classList.remove("badge-dialog");
  $("#panel").onclick = null;
  $("#panel").innerHTML =
    `<h2>Submit a repository</h2><p>Enter a public GitHub URL or owner/repository. You’ll review a public issue on GitHub before submitting.</p>
 <input aria-label="GitHub URL" placeholder="https://github.com/owner/project"><div id="check" aria-live="polite"></div>`;
  $("#panel input").oninput = (e) => {
    const n = e.target.value
      .trim()
      .replace(/^https?:\/\/github.com\//i, "")
      .replace(/\/$|\.git$/, "");
    const r = all?.find((r) => r.name.toLowerCase() === n.toLowerCase());
    $("#check").innerHTML = r
      ? `Already indexed. ${link(r)} · <a href="#badges?repo=${r.name}">Get badges →</a>`
      : /^[\w-]{1,39}\/[\w.-]{1,100}$/.test(n) && !n.includes("/.")
        ? `<a class="button primary" href="${project}/issues/new?title=${encodeURIComponent("Submit: " + n)}&body=${encodeURIComponent("Please verify " + gh + n)}">Continue to GitHub ↗</a>`
        : "Enter a valid owner and repository.";
  };
  dialog.showModal();
};
function render() {
  if (!data) return;
  dialog.close();
  $("#feed-notice").hidden = true;
  main.oninput = null;
  main.onclick = null;
  refreshView = null;
  limit = 25;
  const [route, ...path] = location.hash.slice(1).split("?")[0].split("/");
  const switchingBoard = page === "rankings" && route === "rankings";
  const sortFocus = document.activeElement?.dataset.sort;
  const tabFocus = document.activeElement?.closest(".ranking-tabs");
  if (route === "explore") {
    const args = params();
    args.set("latest", "1");
    history.replaceState(null, "", "#live?" + args);
  }
  page = route === "explore" ? "live" : route || "overview";
  if (page !== "overview") $("#hero-slot").replaceChildren();
  document.title =
    (page === "about"
      ? "About MITNC"
      : page === "badges"
        ? "Get a badge"
        : page === "trending"
          ? "Trending"
          : page === "rankings"
            ? "Rankings"
            : page === "data"
              ? "Data & API"
              : page === "overview"
                ? "Overview"
                : "Activity") + " · MITNC Pulse";
  document
    .querySelectorAll("nav a")
    .forEach((a) =>
      a.classList.toggle(
        "active",
        a.hash ===
          "#" +
            ([
              "all-time",
              "migrated",
              "last-day",
              "active",
              "new",
              "migrations",
              "repo",
            ].includes(page)
              ? "live"
              : page),
      ),
    );
  if (page === "repo")
    details(
      all.find((r) => r.name.toLowerCase() === path.join("/").toLowerCase()),
    );
  else if (page === "about") about();
  else if (page === "badges") badgesPage();
  else if (page === "data") methodology();
  else if (page === "rankings") rankings();
  else if (page === "trending") trending();
  else if (
    [
      "all-time",
      "migrated",
      "last-day",
      "active",
      "live",
      "migrations",
      "new",
    ].includes(page)
  )
    activity();
  else overview();
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.classList.contains("active")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (!switchingBoard) window.scrollTo(0, 0);
  else if (sortFocus)
    $(`[data-sort="${sortFocus}"]`)?.focus({ preventScroll: true });
  else if (tabFocus) $(".ranking-tabs .chosen")?.focus({ preventScroll: true });
}
function migrationMap() {
  const sources = sorted(
    count(
      active.filter((r) => r.last.type === "Migrated"),
      (r) => r.last.previous,
    ),
  );
  if (!sources.length) return "";
  // A selected source should open directly at the matching list.
  if (sources.some(([name]) => name === params().get("prev"))) return "";
  return `<section class="box chart movement migration-map"><h2>Active license migrations</h2>
    <p>Share of migrations by previous license</p>
    ${ribbons(migrationRows(sources), "migrations")}</section>`;
}

const filterLink = (key, value, route = "live") =>
  `#${route}?${key}=${encodeURIComponent(value)}`;
const params = () => new URLSearchParams(location.hash.split("?")[1] || "");
const ownerOf = (r) => r.name.split("/")[0];
const seen = (e) => e.seen || e.date;
const byCommit = (e) =>
  Date.parse(e.date) > Date.parse(data.updated) ? seen(e) : e.date;
const avatar = (r) =>
  `<img alt="" width="26" height="26" loading="lazy" src="https://avatars.githubusercontent.com/u/${r.owner}?s=52">`;
const repoName = (r) =>
  `<div class="name">${avatar(r)}<div><a class="owner" href="${filterLink("owner", ownerOf(r), "active")}">${ownerOf(r)}</a> / <a class="repo" href="#repo/${r.name}">${r.name.split("/")[1]}</a> <a class="external" aria-label="Open ${r.name} on GitHub" href="${gh + r.name}">↗</a></div></div>`;
function table(items) {
  if (!items.length)
    return '<p class="panel box">No matches. <a href="#live" id="clear-empty">Clear all filters</a> or submit a repository.</p>';
  const discoveries =
    page === "overview" ||
    (page === "live" &&
      !params().has("from") &&
      $("#order")?.value === "Recently detected");
  const ranked = page === "rankings";
  const currentVersion = [
    "active",
    "migrations",
    "new",
    "last-day",
    "rankings",
  ].includes(page);
  const heading = discoveries ? "Detected" : "Commit";
  return `<div class="table box"><table><thead><tr><th>${ranked ? "Rank · " : ""}Repository</th><th>Event</th><th class="wide">Previous</th><th class="hide">Language</th><th class="wide">Stars</th><th>${heading} ↗</th></tr></thead><tbody>${items
    .map(({ r, e }, i) => {
      const time = discoveries ? seen(e) : e.date;
      const future =
        !discoveries && Date.parse(time) > Date.parse(data.updated);
      const when = future ? "Clock skew" : age(time);
      const version = currentVersion
        ? r.version
        : e.version || e.previousVersion || "1.0";
      const change = isVersionChange(e)
        ? e.previousVersion + " → " + e.version
        : version;
      const title = `Commit ${date(e.date)} · Detected ${date(seen(e))} · ${e.sha}`;
      return `<tr data-event="${eventKey(r, e)}"><td><div class="identity">${ranked ? `<strong class="rank">${i + 1}</strong>` : ""}${repoName(r)}</div>${r.stale ? "<small>Recheck pending</small>" : ""}${r.fork ? "<small>Fork</small>" : ""}</td>
  <td><a href="${filterLink("kind", e.type, "live")}">${tag(e.type)}</a> <small class="event-version">${esc(change)}</small><small class="compact"> ${ranked ? "☆ " + fmt(r.stars) : e.type === "Migrated" ? "from " + esc(e.previous) : ""}</small></td>
  <td class="wide">${e.previous === "None" ? "—" : `<a href="${filterLink("prev", e.previous, "live")}">${esc(e.previous)}</a>`}</td>
  <td class="hide"><a href="${filterLink("lang", r.language)}">${esc(r.language)}</a></td>
  <td class="wide"><a class="stars" href="${gh + r.name}/stargazers">☆ ${fmt(r.stars)}</a></td>
  <td>${ranked && i < BADGE_TOP && hasBadge(r.id, "rankings") ? `<div class="cell-actions"><button type="button" class="badge-btn" data-badge-repo="${r.id}" data-badge-slot="rankings" title="Embed ranking badge">Badge</button><a href="${gh + r.name}/commit/${e.sha}" title="${title}" aria-label="${title}">${when} ↗</a></div>` : `<a href="${gh + r.name}/commit/${e.sha}" title="${title}" aria-label="${title}">${when} ↗</a>`}</td></tr>`;
    })
    .join("")}</tbody></table></div>`;
}
const ownerBoard = "#rankings?by=owners";
const ownerStarBoard = ownerBoard + "&sort=stars";

function rankings() {
  const args = params();
  const byOwner = args.get("by") === "owners";
  const byStars = byOwner && args.get("sort") === "stars";
  const ascending = byOwner && args.get("dir") === "asc";
  const expanded = $(".rank-grid")?.classList.contains("expanded") || false;
  const rows = active
    .slice()
    .sort((a, b) => b.stars - a.stars || cmpName(a, b));
  const owners = new Map();
  for (const r of rows) {
    if (!owners.has(r.owner)) owners.set(r.owner, { r, n: 0, stars: 0 });
    const o = owners.get(r.owner);
    o.n++;
    o.stars += r.stars;
  }
  // Keep the top five and rank numbers stable when reversing the list.
  const rankedOwners = [...owners.values()].sort((a, b) => {
    const stars = b.stars - a.stars;
    const repos = b.n - a.n;
    return (byStars ? stars || repos : repos || stars) || cmpName(a.r, b.r);
  });
  const board = !byOwner ? "#rankings" : byStars ? ownerStarBoard : ownerBoard;
  const tabs = [
    ["#rankings", "Repos by stars"],
    [ownerBoard, "Owners by repos"],
    [ownerStarBoard, "Owners by stars"],
  ]
    .map(
      ([href, label]) =>
        `<a href="${href}" ${href === board ? 'class="chosen" aria-current="page"' : ""}>${label}</a>`,
    )
    .join("");
  const ownerMetric = byStars ? "stars" : "repos";
  main.innerHTML =
    intro(
      "Rankings",
      byOwner
        ? "Stars are summed across each owner’s active MITNC repositories, excluding forks."
        : "Explore active MITNC projects and the people and organizations behind them.",
    ) +
    `<div class="rank-grid${expanded ? " expanded" : ""}">
 <section class="panel box"><div class="row"><h2>Top owners by ${ownerMetric}</h2><a href="${byStars ? ownerStarBoard : ownerBoard}">All ${fmt(owners.size)} →</a></div>${bars(
   rankedOwners.slice(0, 5).map((o) => [ownerOf(o.r), byStars ? o.stars : o.n]),
   "owner",
 )}</section>
 <section class="panel box"><div class="row"><h2>Languages</h2><a href="#active">View repos →</a></div>${bars(sorted(count(rows, (r) => r.language)).slice(0, 5), "lang")}</section></div>
 <div class="row section"><div class="segments ranking-tabs" role="group" aria-label="Rankings">${tabs}</div><span class="muted wide">${fmt(byOwner ? rankedOwners.length : rows.length)} ranked</span></div>
 <div id="ranking-list"></div>`;
  const summaries = $(".rank-grid");
  const allOwners = summaries.querySelector(".row a");
  allOwners.onclick = (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
      return;
    $(".ranking-tabs").scrollIntoView({ block: "start" });
  };
  const toggle = document.createElement("button");
  toggle.className = "summary-toggle";
  toggle.textContent = "Top owners & languages";
  toggle.setAttribute("aria-expanded", String(expanded));
  toggle.onclick = () =>
    toggle.setAttribute(
      "aria-expanded",
      String(summaries.classList.toggle("expanded")),
    );
  summaries.before(toggle);
  function sortLink(label, href) {
    const selected = board === href;
    const action = selected && !ascending ? "ascending" : "descending";
    const url = href + (selected && !ascending ? "&dir=asc" : "");
    const arrow = selected ? (ascending ? "↑" : "↓") : "↕";
    return `<a href="${url}" data-sort="${label}" class="${selected ? "sorted" : ""}" aria-label="${label}${selected ? (ascending ? ", ascending" : ", descending") : ""}. Sort ${action}">${label} <span aria-hidden="true">${arrow}</span></a>`;
  }
  const list = !byOwner
    ? rows
    : ascending
      ? rankedOwners.reverse()
      : rankedOwners;
  function draw() {
    $("#ranking-list").innerHTML =
      (byOwner
        ? `<div class="owner-list box" data-metric="${ownerMetric}"><div class="owner-row"><strong>Owner</strong>${sortLink("Repos", ownerBoard)}${sortLink("Stars", ownerStarBoard)}</div>${list
            .slice(0, limit)
            .map(
              ({ r, n, stars }, i) =>
                `<div class="owner-row"><div class="identity"><b class="rank">${ascending ? list.length - i : i + 1}</b>${avatar(r)}<a href="${filterLink("owner", ownerOf(r), "active")}">${ownerOf(r)}</a><a class="external" aria-label="Open GitHub profile" href="${gh + ownerOf(r)}">↗</a></div><a href="${filterLink("owner", ownerOf(r), "active")}">${fmt(n)}</a><span>${fmt(stars)}</span></div>`,
            )
            .join("")}</div>`
        : table(rows.slice(0, limit).map((r) => ({ r, e: r.last })))) +
      (list.length > limit ? '<button id="more">Load more</button>' : "");
    if ($("#more"))
      $("#more").onclick = () => {
        limit += 50;
        draw();
      };
  }
  draw();
}
let busy = false,
  failed = false,
  refreshView = null;
async function load(force = false) {
  if (busy || (document.hidden && !force && data)) return;
  busy = true;
  const button = $("#refresh");
  if (button) {
    button.disabled = true;
    button.textContent = "Checking…";
  }
  try {
    const stamp = force ? Date.now() : Math.floor(Date.now() / 60000);
    const get = async (path) => {
      const res = await fetch(`${path}?v=${stamp}`, { cache: "no-store" });
      if (!res.ok) throw Error(res.status);
      return res.json();
    };
    const first = !data;
    const latest = await get("badges/metrics.json").catch(() => null);
    if (latest && !first && !force && !failed) {
      if (latest.updated === data.updated) {
        if (refreshView) refreshView();
        else if (page === "overview") {
          const target = $(".table");
          if (target) target.outerHTML = table(events.slice(0, 10));
        }
        return;
      }
    }
    const version = latest?.updated?.replace(/[^0-9]/g, "");
    let next;
    if (version?.length === 14) {
      next = await get("api/snapshot-" + version + ".json").catch(() => null);
    }
    if (!next) next = await get("api/v1.json");
    if (latest && next.updated < latest.updated)
      throw Error("Snapshot is still publishing");
    if (data && next.updated < data.updated) return;
    const previous = first ? null : rememberFeed();
    data = next;
    failed = false;
    all = data.repositories.map((r) => ({
      ...r,
      version: r.version || (r.license === "MITNC" ? "1.0" : null),
      latest: r.events.at(-1),
      // Version changes belong in the feed, not in origin or adoption counts.
      last: r.events.findLast((e) => !isVersionChange(e)),
    }));
    active = all.filter((r) => !r.fork && r.license === "MITNC");
    computeAchievements();
    events = all
      .filter((r) => !r.fork)
      .flatMap((r) => r.events.map((e) => ({ r, e })))
      .sort(
        (a, b) =>
          seen(b.e).localeCompare(seen(a.e)) ||
          byCommit(b.e).localeCompare(byCommit(a.e)),
      );
    if (previous && page === "live" && scrollY > 200) {
      const arrivals = events.filter(
        ({ r, e }) => !previous.known.has(eventKey(r, e)),
      ).length;
      limit = Math.min(
        all.reduce((n, r) => n + r.events.length, 0),
        limit + arrivals,
      );
    }
    if (first) render();
    else if (page === "overview") {
      const period = $("#period").value;
      overview(true, period);
    } else if (refreshView) refreshView();
    else if (page === "rankings") rankings();
    else if (page === "trending") trending();
    else if (page === "data") methodology();
    else if (
      page === "badges" &&
      !dialog.open &&
      document.activeElement?.id !== "badge-lookup"
    )
      badgesPage();
    else if (
      page === "repo" &&
      !dialog.open &&
      !document.getSelection()?.toString()
    )
      details(
        all.find(
          (r) => r.name.toLowerCase() === location.hash.slice(6).toLowerCase(),
        ),
      );
    animateFeed(previous);
  } catch (e) {
    failed = true;
    console.error(e);
    if (!data)
      main.innerHTML =
        '<p>Unable to load the snapshot. <a href="">Retry</a></p>';
  } finally {
    busy = false;
    if ($(".status")) $(".status").outerHTML = status();
    if ($("#refresh")) {
      $("#refresh").disabled = false;
      $("#refresh").textContent = "↻ Refresh";
    }
    if ($("#checked"))
      $("#checked").textContent =
        "Snapshot " + new Date(data.updated).toLocaleTimeString();
  }
}
function movers(hours) {
  const end = Date.parse(data.updated),
    start = end - hours * 3600000;
  return active
    .flatMap((r) => {
      if (!r.starHistory?.length || r.stale) return [];
      const sample = Date.parse(r.starsChecked);
      if (!(sample > start && sample <= end)) return [];
      const history = r.starHistory;
      const base =
        history.findLast((p) => Date.parse(p[0]) <= start) || history[0];
      const gain = r.stars - base[1];
      if (gain <= 0) return [];
      return [{ r, gain, base, partial: Date.parse(base[0]) > start }];
    })
    .sort(
      (a, b) => b.gain - a.gain || b.r.stars - a.r.stars || cmpName(a.r, b.r),
    );
}
function historyPlot(r, base, start) {
  const end = Date.parse(r.starsChecked);
  if (end <= start) return "";
  const series = [
    [start, base[1]],
    ...r.starHistory
      .map(([t, v]) => [Date.parse(t), v])
      .filter(([t]) => t > start && t < end),
    [end, r.stars],
  ];
  const values = series.map((p) => p[1]),
    lo = Math.min(...values),
    hi = Math.max(...values);
  const points = series
    .map(([t, v]) =>
      [
        2 + (98 * (t - start)) / (end - start),
        25 - (21 * (v - lo)) / Math.max(1, hi - lo),
      ]
        .map((x) => x.toFixed(2))
        .join(","),
    )
    .join(" ");
  return `<svg class="spark" viewBox="0 0 104 30" aria-hidden="true"><polyline points="${points}" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="100" cy="${25 - (21 * (r.stars - lo)) / Math.max(1, hi - lo)}" r="2.7" fill="currentColor"/></svg>`;
}
function trending() {
  const week = params().get("window") === "7d";
  const hours = week ? 168 : 24;
  const rows = movers(hours);
  const total = rows.reduce((n, x) => n + x.gain, 0);
  const earliest = active.reduce(
    (t, r) => Math.min(t, Date.parse(r.starHistory?.[0][0] || r.checked)),
    Date.parse(data.updated),
  );
  const partial = Date.parse(data.updated) - earliest < hours * 3600000;
  const range = week ? "7d" : "24h";
  const languages = [...new Set(rows.map((x) => x.r.language))].sort();
  const language = $("#trend-lang")?.value;
  main.innerHTML =
    intro(
      "Trending",
      "Active MITNC projects ranked by net GitHub stars gained.",
    ) +
    `<div class="row section trend-controls"><div class="segments" aria-label="Trending period"><a class="${week ? "" : "chosen"}" href="#trending">24 hours</a><a class="${week ? "chosen" : ""}" href="#trending?window=7d">7 days</a></div>
 <select id="trend-lang" aria-label="Filter trending by language">${options(["All languages", ...languages])}</select></div>
 <section class="trend-summary box"><div><small>Rising projects</small><b>${fmt(rows.length)}</b></div><div><small>Stars gained by risers</small><b>+${fmt(total)}</b></div><div><small>${partial ? "Partial history" : "Rolling window"}</small><strong>${partial ? "Since " + date(earliest) : week ? "Last 7 days" : "Last 24 hours"}</strong><a href="#data">How it works →</a></div></section>
 <p class="coverage">${partial ? "Pulse has less than " + (week ? "7 days" : "24 hours") + " of data. Both windows can show the same results. " : ""}Each comparison starts at the window boundary or the first available sample. Times are local.</p>
 <div id="trends"></div>`;
  if (languages.includes(language)) $("#trend-lang").value = language;
  function draw() {
    const selectedLang = $("#trend-lang").selectedIndex
      ? $("#trend-lang").value
      : "";
    const filtered = rows.filter(
      (x) => !selectedLang || x.r.language === selectedLang,
    );
    const baseKind = week ? "weekly" : "daily";
    const rowSlot =
      selectedLang && selectedLang !== "Other" ? `${baseKind}-lang` : baseKind;
    $("#trends").innerHTML = filtered.length
      ? `<div class="table box"><table class="trend-table"><thead><tr><th>Rank · Repository</th><th class="hide">Language</th><th class="wide">Measured from</th><th>Stars</th><th>Gain · ${range}</th></tr></thead><tbody>${filtered
          .slice(0, limit)
          .map(({ r, gain, base, partial }, i) => {
            const start = partial
              ? Date.parse(base[0])
              : Date.parse(data.updated) - hours * 3600000;
            const badgeBtn =
              i < BADGE_TOP &&
              selectedLang !== "Other" &&
              hasBadge(r.id, rowSlot, selectedLang || null)
                ? `<button type="button" class="badge-btn" data-badge-repo="${r.id}" data-badge-slot="${rowSlot}" title="Embed trending badge">Badge</button>`
                : "";
            return `<tr><td><div class="identity"><strong class="rank">${i + 1}</strong>${repoName(r)}</div></td>
 <td class="hide"><a href="${filterLink("lang", r.language, "active")}">${esc(r.language)}</a></td>
 <td class="wide"><small title="Baseline ${fmt(base[1])} stars · Sampled ${date(base[0])}">${date(start)}</small></td>
 <td><a class="stars" href="${gh + r.name}/stargazers">☆ ${fmt(r.stars)}</a></td>
 <td><div class="gain-cell"><a class="gain" href="#repo/${r.name}" title="${fmt(base[1])} → ${fmt(r.stars)} stars · Checked ${date(r.starsChecked)}">${historyPlot(r, base, start)}↗ +${fmt(gain)}</a>${badgeBtn}</div></td></tr>`;
          })
          .join("")}</tbody></table></div>` +
        (filtered.length > limit ? '<button id="more">Load more</button>' : "")
      : '<p class="panel box">No measured increases yet. Check back after another star sample.</p>';
    if ($("#more"))
      $("#more").onclick = () => {
        limit += 50;
        draw();
      };
  }
  $("#trend-lang").onchange = () => {
    limit = 25;
    draw();
  };
  draw();
}
function starDetail(r) {
  const sample = r.starsChecked || r.checked;
  const lines = [24, 168]
    .map((h) => {
      const cutoff = Date.parse(data.updated) - h * 3600000;
      const history = r.starHistory || [];
      const base =
        history.findLast((p) => Date.parse(p[0]) <= cutoff) || history[0];
      if (!base || Date.parse(sample) <= cutoff || sample === base[0])
        return "";
      const gain = r.stars - base[1];
      return `<span><a href="#trending${h === 24 ? "" : "?window=7d"}">${h === 24 ? "24h" : "7d"}</a> · ${gain > 0 ? "+" : ""}${fmt(gain)} since ${date(Math.max(Date.parse(base[0]), cutoff))}</span>`;
    })
    .join("");
  return `<div class="star-info"><small>Stars checked ${date(sample)}</small>${lines}</div>`;
}
const eventKey = (r, e) => r.id + "-" + e.sha;
function rememberFeed() {
  if (!["overview", "live"].includes(page)) return;
  const known = new Set(
    all.flatMap((r) => r.events.map((e) => eventKey(r, e))),
  );
  const positions = new Map(
    Array.from(main.querySelectorAll("tr[data-event]"), (row) => [
      row.dataset.event,
      row.getBoundingClientRect().top,
    ]),
  );
  return { known, positions };
}
function animateFeed(previous) {
  if (!previous) return;
  const rows = [...main.querySelectorAll("tr[data-event]")];
  const fresh = rows.filter((row) => !previous.known.has(row.dataset.event));
  if (!fresh.length) return;
  const notice = $("#feed-notice");
  if (notice) {
    const arrivals = (page === "live" ? view : events).filter(
      ({ r, e }) => !previous.known.has(eventKey(r, e)),
    ).length;
    notice.textContent = `${fmt(arrivals)} new ${arrivals === 1 ? "event" : "events"}`;
    notice.hidden = false;
    setTimeout(() => {
      notice.hidden = true;
    }, 12000);
  }
  const anchor = rows.find(
    (row) =>
      previous.positions.get(row.dataset.event) >= 0 &&
      previous.positions.get(row.dataset.event) < innerHeight,
  );
  if (anchor && scrollY > 200) {
    window.scrollBy(
      0,
      anchor.getBoundingClientRect().top -
        previous.positions.get(anchor.dataset.event),
    );
  }
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  for (const row of rows) {
    const top = row.getBoundingClientRect().top;
    const delta = previous.positions.get(row.dataset.event) - top;
    if (
      Number.isFinite(delta) &&
      Math.abs(delta) > 1 &&
      top < innerHeight &&
      top > -100
    ) {
      row.animate(
        [
          { transform: `translateY(${Math.max(-60, Math.min(60, delta))}px)` },
          { transform: "translateY(0)" },
        ],
        { duration: 340, easing: "ease-out" },
      );
    }
  }
  fresh.forEach((row, i) => {
    row.classList.add("arriving");
    row.style.animationDelay = Math.min(i, 7) * 45 + "ms";
  });
}

window.onhashchange = render;
dialog.addEventListener("close", () => {
  dialog.classList.remove("badge-dialog");
  $("#panel").onclick = null;
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) load();
});
main.addEventListener("click", (e) => {
  if (e.target.closest("#refresh")) load(true);
  const trigger = e.target.closest("[data-badge-repo]");
  if (trigger) {
    const repo = all?.find((r) => String(r.id) === trigger.dataset.badgeRepo);
    const ach = repo
      ? repoAchievements(repo).find((a) => a.slot === trigger.dataset.badgeSlot)
      : null;
    if (repo && ach) openBadgeDialog(repo, ach);
    return;
  }
  if (!e.target.closest("a,button") && !document.getSelection()?.toString()) {
    const row = e.target.closest("tbody tr,.owner-row");
    row?.querySelector(".repo,.identity a")?.click();
  }
});
load();
setInterval(load, 60000);
