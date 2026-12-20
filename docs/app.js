"use strict";
const $ = (s) => document.querySelector(s),
  main = $("#main"),
  dialog = $("dialog");
const gh = "https://github.com/",
  project = gh + "nagisanzenin/mitnc-pulse",
  base = location.href.split("#")[0];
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
  Migrated: "#108664",
  Born: "#8463cf",
  Added: "#5a9de3",
  Unknown: "#a5b4b1",
  Left: "#d46653",
};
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
  page,
  limit = 25,
  view;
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
function intro(title, desc) {
  return `<div class="row intro"><div><h1>${title}</h1><p>${desc}</p></div>${status()}</div>`;
}
function chart() {
  const hours = Number($("#period").value),
    step = hours === 24 ? 3600000 : 86400000;
  const n = hours === 24 ? 24 : hours / 24,
    end = Math.floor(Date.parse(data.updated) / step) * step;
  const groups = Array.from({ length: n }, (_, i) => ({
    t: end - (n - 1 - i) * step,
    v: {},
    total: 0,
  }));
  for (const { e } of events) {
    const g = groups[Math.floor((Date.parse(e.date) - groups[0].t) / step)];
    if (!g || e.type === "Left" || e.date > data.updated) continue;
    g.v[e.type] = (g.v[e.type] || 0) + 1;
    g.total++;
  }
  const max = Math.ceil(Math.max(1, ...groups.map((g) => g.total)) / 4) * 4;
  let svg = "";
  for (let i = 0; i <= 4; i++) {
    const y = 164 - i * 38;
    svg += `<path stroke="#e2e9e6" d="M38 ${y}H608"/><text x="31" text-anchor="end" y="${y + 4}">${(max * i) / 4}</text>`;
  }
  const w = 570 / n;
  groups.forEach((g, i) => {
    let y = 164,
      x = 38 + i * w;
    const d = new Date(g.t).toISOString(),
      tick = hours === 24 ? d.slice(11, 13) + "h" : d.slice(5, 10);
    svg += `<g>${g.total ? `<a href="#live?from=${g.t}&amp;step=${step}" aria-label="${d.slice(0, 13)} UTC, ${g.total} adoptions">` : ""}<title>${d.slice(0, 13)} UTC · ${g.total} adoptions</title>`;
    for (const k of ["Migrated", "Born", "Added", "Unknown"]) {
      const h = ((g.v[k] || 0) * 152) / max;
      y -= h;
      if (h)
        svg += `<rect x="${x + w * 0.15}" y="${y}" width="${w * 0.7}" height="${h}" rx="2" fill="${colors[k]}"/>`;
    }
    if (i % Math.ceil(n / 6) === 0)
      svg += `<text x="${x + w * 0.5}" y="186" text-anchor="middle">${tick}</text>`;
    svg += g.total ? "</a></g>" : "</g>";
  });
  $("#plot").innerHTML =
    `<svg role="group" aria-label="${groups.reduce((s, g) => s + g.total, 0)} adoption events over ${hours} hours UTC" viewBox="0 0 620 194">${svg}</svg>`;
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
function overview() {
  const migrated = active.filter((r) => r.last.type === "Migrated");
  const stats = [
    ["Active repositories", active.length, "Verified root licenses", "active"],
    ["Migrated", migrated.length, "From another license", "migrations"],
    [
      "Born MITNC",
      active.filter((r) => r.last.type === "Born").length,
      "From the first commit",
      "new",
    ],
    [
      "Unique owners",
      new Set(active.map((r) => r.owner)).size,
      "Users and organizations",
      "rankings?by=owners",
    ],
  ];
  main.innerHTML =
    intro(
      "Adoption overview",
      "Tracking MITNC-1.0 license changes across public GitHub repositories.",
    ) +
    `<div class="stats">${stats.map(([title, v, note, to]) => `<a class="stat box" href="#${to}"><div class="row"><strong>${title}</strong><span class="icon">→</span></div><b>${fmt(v)}</b><small>${note}</small></a>`).join("")}</div>
 <div class="charts"><section class="box chart"><div class="row"><h2>Adoption activity</h2><select id="period" aria-label="Activity period"><option value="24">24 hours</option><option value="168">7 days</option><option value="720">30 days</option></select></div><div id="plot"></div>
 <div class="legend">${Object.entries(colors)
   .slice(0, 4)
   .map(
     ([k, c]) =>
       `<a href="#live?kind=${k}"><i class="dot" style="background:${c}"></i>${label(k)}</a>`,
   )
   .join("")} · UTC</div></section>
 <section class="box chart"><div class="row"><h2>Previous licenses</h2><a href="#migrations">View all →</a></div><small>Active migrations to MITNC</small>${bars(sorted(count(migrated, (r) => r.last.previous)).slice(0, 5))}</section></div>
 <div class="row section"><h2>Recently detected</h2><a href="#live">Full feed →</a></div>${table(events.slice(0, 10))}
 <p class="section">Partial coverage · ${fmt(data.pending)} candidates queued · Forks excluded · <a href="#data">How we verify</a></p>`;
  $("#period").onchange = chart;
  chart();
}
function explore() {
  const live = page === "live";
  const args = params();
  const from = Number(args.get("from")),
    step = Number(args.get("step"));
  const windowed =
    live &&
    from > 0 &&
    from < 8640000000000000 &&
    [3600000, 86400000].includes(step);
  const owner = args.get("owner");
  const activeOnly = ["active", "new", "migrations"].includes(page);
  const description = windowed
    ? `Adoptions from ${new Date(from).toISOString().slice(0, 16).replace("T", " ")} UTC · ${step === 3600000 ? "1 hour" : "1 day"}`
    : owner
      ? "Active repositories owned by " + esc(owner)
      : live
        ? "New discoveries first. Select a time to view the commit on GitHub."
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
          e.type !== "Left" &&
          e.date <= data.updated &&
          Date.parse(e.date) >= from &&
          Date.parse(e.date) < from + step,
      );
    if (live) return r.events;
    if (page === "last-day") {
      const elapsed = Date.parse(data.updated) - Date.parse(r.last.date);
      return r.license === "MITNC" && elapsed >= 0 && elapsed < 86400000
        ? [r.last]
        : [];
    }
    if (custom) {
      const event = r.events.findLast((e) =>
        page === "migrated" ? e.type === "Migrated" : e.target === "MITNC",
      );
      return event ? [event] : [];
    }
    return [r.last];
  }
  const preset = { new: "Born", migrations: "Migrated" }[page];
  main.innerHTML =
    (custom
      ? intro(...custom)
      : intro(live ? "Activity feed" : "Explore repositories", description)) +
    `${live ? `<div class="tools"><span id="checked" aria-live="polite">Snapshot ${new Date(data.updated).toLocaleTimeString()}</span><a href="feed.xml">RSS ↗</a><button id="refresh">↻ Refresh</button></div>` : ""}${page === "migrations" ? migrationMap() : ""}<div class="filters"><input type="search" aria-label="Repository" placeholder="Search owner/repository…"><select id="kind" aria-label="Event">${options(["All events", ...Object.keys(colors)])}</select><select id="lang" aria-label="Language">${options(["All languages", ...new Set(all.map((r) => r.language).sort())])}</select><select id="prev" aria-label="Previous license">${options(["All origins", ...new Set(all.flatMap((r) => r.events.map((e) => e.previous)).sort())])}</select>
 <select id="order" aria-label="Sort by">${options(live && !windowed ? ["Recently detected", "Most stars", "Oldest commit", "Latest commit"] : ["Newest", "Most stars", "Oldest"])}</select></div>
 <div class="row"><div><small id="total"></small> · <a id="reset" href="${live ? "#live" : "#explore"}">Reset</a></div><label><input id="forks" type="checkbox"> Include forks</label></div><div id="results" style="margin-top:12px"></div>`;
  $("#reset").onclick = (e) => {
    if (location.hash === e.currentTarget.hash) {
      e.preventDefault();
      render();
    }
  };
  if (preset) $("#kind").value = preset;
  for (const key of ["prev", "kind", "lang"])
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
        ({ e }) =>
          (!$("#kind").selectedIndex || e.type === $("#kind").value) &&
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
    $("#total").textContent = fmt(view.length) + " results";
    $("#results").innerHTML =
      table(view.slice(0, limit)) +
      (view.length > limit ? '<button id="more">Load more</button>' : "");
    if ($("#more"))
      $("#more").onclick = () => {
        limit += 50;
        filter();
      };
  }
  refreshView = filter;
  main.oninput = () => {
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
  const url = base + "#repo/" + r.name,
    badge = base + "badges/" + r.id + ".svg";
  main.innerHTML = `<a href="#explore">← Explore</a><section class="panel box"><h1>${r.name}</h1>
 <p>${esc(r.language)} · ☆ ${fmt(r.stars)} · ${r.fork ? "Fork · " : ""}Last verified ${date(r.checked)} ${r.stale ? "· Recheck pending" : ""}</p>
 <h2>${r.license === "MITNC" ? "MITNC-1.0 verified" : "No longer verified as MITNC"}</h2>
 <div class="actions"><a class="button" href="${gh + r.name}">GitHub ↗</a>${r.path ? `<a class="button" href="${gh + r.name}/blob/${r.head}/${r.path}">License evidence ↗</a>` : ""}<button id="share">Download share card</button></div>
 <h3>README badge</h3><img src="${badge}" alt="MITNC status"><pre id="markdown">[![MITNC Pulse](${badge})](${url})</pre><button id="copy">Copy Markdown</button></section>
 <h2 class="section">Recorded history</h2>${table([...r.events].reverse().map((e) => ({ r, e })))}`;
  $("#copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText($("#markdown").textContent);
      $("#copy").textContent = "Copied";
    } catch {
      $("#copy").textContent = "Select the Markdown above";
    }
  };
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
function methodology() {
  main.innerHTML =
    intro("Data & API", "Open snapshots of observed MITNC adoption.") +
    `<section class="panel box"><h2>Use the data</h2><div class="actions"><a class="button primary" href="api/v1.json">JSON API ↗</a><a class="button" href="feed.xml">RSS feed ↗</a><a class="button" href="${project}/blob/main/README.md">API guide ↗</a></div>
 <pre>GET ${base}api/v1.json</pre><p>Last run ${date(data.updated)} · ${fmt(data.pending)} queued candidates · ${data.errors} deferred checks in this batch. ${data.processed == null ? "" : fmt(data.processed) + " repositories checked."} Scans are scheduled every 5 minutes. GitHub can delay or skip runs.</p></section>
 <section class="panel box"><h2>How verification works</h2>
 <p>We search public GitHub commits and code, then compare a single root LICENSE, LICENCE or COPYING file to the <a href="${gh}the-shop/mitnc/blob/c60939f0d38bcd3368c16680de33d2cf96adb87a/LICENSE">pinned MITNC-1.0 text</a>, ignoring whitespace and the copyright line. Mentions alone never count.</p>
 <p>${tag("Born")} The file appears in a root commit of the visible history. Imports and history rewrites may obscure earlier terms.</p>
 <p>${tag("Migrated")} The first parent has a recognizable prior license. Prior names are estimates from text patterns.</p>
 <p>${tag("Added")} No supported root file in the parent. This makes no claim about earlier licensing.</p>
 <p>${tag("Unknown")} MITNC is verified but the previous terms are unclear.</p>
 <p>${tag("Left")} A later check found a replacement or removal. An inaccessible repository retains its last known status and is flagged for recheck.</p>
  <h2>Coverage limits</h2><p>Counts reflect last verified states, excluding forks. Owner IDs count accounts, not individuals. The activity feed and RSS use detection time. The chart uses commit time in UTC. If a commit is dated after the snapshot, the list uses detection time for sorting and flags clock skew. Search indexing, result caps, alternate filenames, and changes between checks can leave gaps. Historical discovery starts with the most recent adoption. MITNC is source-available. This tracker provides evidence, not legal advice.</p>
  <h2>Traffic</h2><p>Page visits are counted with Cloudflare Web Analytics, without cookies.</p><a href="${project}/issues/new">Report a correction ↗</a></section>`;
}
$("#submit").onclick = () => {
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
      ? `Already indexed. ${link(r)}`
      : /^[\w-]{1,39}\/[\w.-]{1,100}$/.test(n) && !n.includes("/.")
        ? `<a class="button primary" href="${project}/issues/new?title=${encodeURIComponent("Submit: " + n)}&body=${encodeURIComponent("Please verify " + gh + n)}">Continue to GitHub ↗</a>`
        : "Enter a valid owner and repository.";
  };
  dialog.showModal();
};
function render() {
  if (!data) return;
  dialog.close();
  main.oninput = null;
  refreshView = null;
  limit = 25;
  const [route, ...path] = location.hash.slice(1).split("?")[0].split("/");
  page = route || "overview";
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
              ? "explore"
              : page),
      ),
    );
  if (page === "repo")
    details(
      all.find((r) => r.name.toLowerCase() === path.join("/").toLowerCase()),
    );
  else if (page === "data") methodology();
  else if (page === "rankings") rankings();
  else if (
    [
      "all-time",
      "migrated",
      "last-day",
      "explore",
      "active",
      "live",
      "migrations",
      "new",
    ].includes(page)
  )
    explore();
  else overview();
  window.scrollTo(0, 0);
}
function migrationMap() {
  const sources = sorted(
    count(
      active.filter((r) => r.last.type === "Migrated"),
      (r) => r.last.previous,
    ),
  );
  if (!sources.length) return "";
  const total = sources.reduce((sum, [, n]) => sum + n, 0);
  const h = sources.length * 42 + 18;
  let offset = h * 0.2;
  const flows = sources
    .map(([source, n], i) => {
      const y = 30 + i * 42;
      const height = (n / total) * (h * 0.6);
      const dest = offset + height / 2;
      offset += height;
      const color = ["#108664", "#8364c4", "#4282c8", "#cb8521", "#528477"][
        i % 5
      ];
      return `<a href="${filterLink("prev", source, "migrations")}"><text x="6" y="${y + 5}" font-size="15">${esc(source)}</text>
  <text x="163" y="${y + 5}" text-anchor="end" font-weight="bold" font-size="15">${n}</text>
  <path fill="${color}" opacity=".65" d="M184 ${y - 12} C340 ${y - 12} 350 ${dest - height / 2} 500 ${dest - height / 2} v${height} C350 ${dest + height / 2} 340 ${y + 12} 184 ${y + 12}Z"><title>${esc(source)} → MITNC · ${n}</title></path></a>`;
    })
    .join("");
  return `<section class="panel box"><h2>Active license migrations</h2><svg style="display:block;width:100%;max-width:740px;margin:12px auto" viewBox="0 0 645 ${h}" role="group" aria-label="${total} active migrations to MITNC">${flows}<rect x="500" y="${h * 0.2}" width="7" height="${h * 0.6}" fill="#123e36"/><text x="524" y="${h / 2 + 5}" font-size="17" font-weight="bold">MITNC · ${total}</text></svg></section>`;
}

const filterLink = (key, value, route = "explore") =>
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
    return '<p class="panel box">No matches. <a href="#explore">Clear all filters</a> or submit a repository.</p>';
  const discoveries =
    page === "overview" ||
    (page === "live" &&
      !params().has("from") &&
      $("#order")?.value === "Recently detected");
  const ranked = page === "rankings";
  const heading = discoveries ? "Detected" : "Commit";
  return `<div class="table box"><table><thead><tr><th>${ranked ? "Rank · " : ""}Repository</th><th>Event</th><th class="wide">Previous</th><th class="hide">Language</th><th class="wide">Stars</th><th>${heading} ↗</th></tr></thead><tbody>${items
    .map(({ r, e }, i) => {
      const time = discoveries ? seen(e) : e.date;
      const future =
        !discoveries && Date.parse(time) > Date.parse(data.updated);
      const when = future ? "Clock skew" : age(time);
      const title = `Commit ${date(e.date)} · Detected ${date(seen(e))} · ${e.sha}`;
      return `<tr><td><div class="identity">${ranked ? `<strong class="rank">${i + 1}</strong>` : ""}${repoName(r)}</div>${r.stale ? "<small>Recheck pending</small>" : ""}${r.fork ? "<small>Fork</small>" : ""}</td>
  <td><a href="${filterLink("kind", e.type, "live")}">${tag(e.type)}</a><small class="compact"> ${ranked ? "☆ " + fmt(r.stars) : e.type === "Migrated" ? "from " + esc(e.previous) : ""}</small></td>
  <td class="wide">${e.previous === "None" ? "—" : `<a href="${filterLink("prev", e.previous, "live")}">${esc(e.previous)}</a>`}</td>
  <td class="hide"><a href="${filterLink("lang", r.language)}">${esc(r.language)}</a></td>
  <td class="wide"><a class="stars" href="${gh + r.name}/stargazers">☆ ${fmt(r.stars)}</a></td>
  <td><a href="${gh + r.name}/commit/${e.sha}" title="${title}" aria-label="${title}">${when} ↗</a></td></tr>`;
    })
    .join("")}</tbody></table></div>`;
}
function rankings() {
  const rows = active
    .slice()
    .sort((a, b) => b.stars - a.stars || a.name.localeCompare(b.name));
  const owners = new Map();
  for (const r of rows) {
    if (!owners.has(r.owner)) owners.set(r.owner, { r, n: 0, stars: 0 });
    const o = owners.get(r.owner);
    o.n++;
    o.stars += r.stars;
  }
  const rankedOwners = [...owners.values()].sort(
    (a, b) => b.n - a.n || b.stars - a.stars,
  );
  const byOwner = params().get("by") === "owners";
  main.innerHTML =
    intro(
      "Rankings",
      "Explore active MITNC projects and the people and organizations behind them.",
    ) +
    `<div class="rank-grid">
 <section class="panel box"><div class="row"><h2>Top owners</h2><a href="#rankings?by=owners">All ${fmt(owners.size)} →</a></div>${bars(
   rankedOwners.slice(0, 5).map((o) => [ownerOf(o.r), o.n]),
   "owner",
 )}</section>
 <section class="panel box"><div class="row"><h2>Languages</h2><a href="#active">Explore →</a></div>${bars(sorted(count(rows, (r) => r.language)).slice(0, 5), "lang")}</section></div>
 <div class="row section"><div class="segments"><a href="#rankings" class="${byOwner ? "" : "chosen"}">Repos by stars</a><a href="#rankings?by=owners" class="${byOwner ? "chosen" : ""}">Owners by repos</a></div><span class="muted wide">${fmt(byOwner ? rankedOwners.length : rows.length)} ranked</span></div>
 <div id="ranking-list"></div>`;
  const summaries = $(".rank-grid");
  const toggle = document.createElement("button");
  toggle.className = "summary-toggle";
  toggle.textContent = "Top owners & languages";
  toggle.setAttribute("aria-expanded", "false");
  toggle.onclick = () =>
    toggle.setAttribute(
      "aria-expanded",
      String(summaries.classList.toggle("expanded")),
    );
  summaries.before(toggle);
  function draw() {
    const list = byOwner ? rankedOwners : rows;
    $("#ranking-list").innerHTML =
      (byOwner
        ? `<div class="owner-list box"><div class="owner-row"><strong>Owner</strong><strong>Repos</strong><strong>Stars</strong></div>${rankedOwners
            .slice(0, limit)
            .map(
              ({ r, n, stars }, i) =>
                `<div class="owner-row"><div class="identity"><b class="rank">${i + 1}</b>${avatar(r)}<a href="${filterLink("owner", ownerOf(r), "active")}">${ownerOf(r)}</a><a class="external" aria-label="Open GitHub profile" href="${gh + ownerOf(r)}">↗</a></div><a href="${filterLink("owner", ownerOf(r), "active")}">${fmt(n)}</a><span>${fmt(stars)}</span></div>`,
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
    data = next;
    failed = false;
    all = data.repositories.map((r) => ({ ...r, last: r.events.at(-1) }));
    active = all.filter((r) => !r.fork && r.license === "MITNC");
    events = all
      .filter((r) => !r.fork)
      .flatMap((r) => r.events.map((e) => ({ r, e })))
      .sort(
        (a, b) =>
          seen(b.e).localeCompare(seen(a.e)) ||
          byCommit(b.e).localeCompare(byCommit(a.e)),
      );
    if (first) render();
    else if (page === "overview") {
      const period = $("#period").value;
      overview();
      $("#period").value = period;
      chart();
    } else if (refreshView) refreshView();
    else if (page === "rankings") rankings();
    else if (page === "data") methodology();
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
window.onhashchange = render;
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) load();
});
main.addEventListener("click", (e) => {
  if (e.target.closest("#refresh")) load(true);
  if (!e.target.closest("a,button") && !document.getSelection()?.toString()) {
    const row = e.target.closest("tbody tr,.owner-row");
    row?.querySelector(".repo,.identity a")?.click();
  }
});
load();
setInterval(load, 60000);
