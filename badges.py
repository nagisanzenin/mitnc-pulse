"""Generate Trendshift-style SVG achievement badges from a Pulse snapshot."""

import datetime
import html
import math
import shutil
from collections import defaultdict
from pathlib import Path

TOP_N = 25

PERIODS = {
    "rankings": ("MITNC RANKINGS", "Most Starred Repo", "wreath"),
    "daily": ("MITNC PULSE", "Repository Of The Day", "circle"),
    "weekly": ("MITNC PULSE", "Repository Of The Week", "hexagon"),
    "monthly": ("MITNC PULSE", "Repository Of The Month", "shield"),
    "yearly": ("MITNC PULSE", "Repository Of The Year", "rosette"),
}

SLOT_ORDER = (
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
)

THEMES = {
    "light": {
        "bg": "#FFFFFF",
        "border": "#006951",
        "icon": "#007657",
        "eyebrow": "#007657",
        "lang": "#103F35",
        "headline": "#103F35",
        "ribbon": "#0B6E57",
        "ribbon_stroke": "#074E3E",
        "ribbon_stripe": "#E0F7ED",
        "wreath": "#006951",
        "wreath_rank": "#103F35",
        "muted_bg": "#F4F7F6",
        "muted_border": "#B8C7C3",
        "muted_text": "#526762",
    },
    "dark": {
        "bg": "#0E151B",
        "border": "#2D4B55",
        "icon": "#FCEE0A",
        "eyebrow": "#49E9F1",
        "lang": "#B8F6FA",
        "headline": "#ECEEF2",
        "ribbon": "#116670",
        "ribbon_stroke": "#37BAC4",
        "ribbon_stripe": "#D4FBFF",
        "wreath": "#49E9F1",
        "wreath_rank": "#FCEE0A",
        "muted_bg": "#11171D",
        "muted_border": "#303D45",
        "muted_text": "#8FA1A8",
    },
}

TIERS = {
    1: {
        "stops": ("#FBE48E", "#EFC247", "#C28E26"),
        "highlight": "#FBE48E",
        "stroke": "#A6781A",
        "inner": "#8A6418",
        "crest": "#EFC247",
        "finial": "#FBE48E",
        "text": "#5A3D05",
    },
    2: {
        "stops": ("#EDF1F6", "#CDD5E0", "#97A1B1"),
        "highlight": "#EDF1F6",
        "stroke": "#6B7484",
        "inner": "#5E6878",
        "crest": "#CDD5E0",
        "finial": "#EDF1F6",
        "text": "#333A46",
    },
    3: {
        "stops": ("#D29A66", "#AE6736", "#7A481F"),
        "highlight": "#E6BA90",
        "stroke": "#693C1A",
        "inner": "#542E12",
        "crest": "#AE6736",
        "finial": "#D29A66",
        "text": "#FBEBDD",
    },
    "default_light": {
        "stops": ("#26A688", "#08785B", "#044D3B"),
        "highlight": "#6FE3C7",
        "stroke": "#043A2C",
        "inner": "#02261D",
        "crest": "#08785B",
        "finial": "#26A688",
        "text": "#FFFFFF",
    },
    "default_dark": {
        "stops": ("#5CECF4", "#179AA8", "#0B5866"),
        "highlight": "#A8FAFF",
        "stroke": "#72F3FA",
        "inner": "#073E49",
        "crest": "#179AA8",
        "finial": "#5CECF4",
        "text": "#FFFFFF",
    },
}


def _tier(rank, theme):
    if rank in (1, 2, 3):
        return TIERS[rank], str(rank)
    return TIERS[f"default_{theme}"], "default"


def _rosette_path(cx, cy, lobes=8, outer=10.3, inner=8.5, ctrl=11.0):
    parts = []
    step = 2 * math.pi / lobes
    for i in range(lobes):
        a0 = -math.pi / 2 + i * step
        am = a0 + step / 2
        a1 = a0 + step
        x0, y0 = cx + inner * math.cos(a0), cy + inner * math.sin(a0)
        xm, ym = cx + ctrl * math.cos(am), cy + ctrl * math.sin(am)
        x1, y1 = cx + inner * math.cos(a1), cy + inner * math.sin(a1)
        if i == 0:
            parts.append(f"M{x0:.2f},{y0:.2f}")
        parts.append(f"Q{xm:.2f},{ym:.2f} {x1:.2f},{y1:.2f}")
    return " ".join(parts) + " Z"


def _star_points(cx, cy, outer=3.35, inner=1.42, points=5):
    coords = []
    for i in range(points * 2):
        r = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / points
        coords.append(f"{cx + r * math.cos(angle):.2f},{cy + r * math.sin(angle):.2f}")
    return " ".join(coords)


def _laurel_wreath(color):
    """Build a symmetric olive laurel wreath framing the rank number around (29, 27)."""
    parts = []
    cx, cy = 29.0, 27.0
    rx, ry = 13.6, 12.2
    # Sweep cleanly from bottom knot (156 deg) through widest flank (90 deg) to open top (34 deg).
    leaf_angles = (146, 125, 104, 83, 62, 41)
    for side in (-1, 1):
        stem_pts = []
        for deg in (162, 146, 126, 105, 84, 63, 42, 30):
            rad = math.radians(deg)
            x = cx + side * rx * math.sin(rad)
            y = cy - ry * math.cos(rad)
            stem_pts.append(f"{x:.2f},{y:.2f}")
        parts.append(
            f'<polyline points="{" ".join(stem_pts)}" fill="none" stroke="{color}" '
            f'stroke-width="1.05" stroke-linecap="round" stroke-linejoin="round"/>'
        )
        for idx, deg in enumerate(leaf_angles):
            rad = math.radians(deg)
            x = cx + side * rx * math.sin(rad)
            y = cy - ry * math.cos(rad)
            # Tangent vector pointing upward along the branch (decreasing deg).
            tx = -side * rx * math.cos(rad)
            ty = -ry * math.sin(rad)
            tlen = math.hypot(tx, ty)
            ux, uy = tx / tlen, ty / tlen
            # Outward normal perpendicular to tangent.
            nx, ny = side * (-uy), side * ux
            tangent_deg = math.degrees(math.atan2(uy, ux))
            scale = 1.0 - idx * 0.055
            # Draw paired outer and inner pointed olive leaves branching forward.
            for sign, spread, push in ((1, 30, 2.15), (-1, -32, 1.9)):
                lx = x + nx * sign * push + ux * 1.05
                ly = y + ny * sign * push + uy * 1.05
                rot = tangent_deg + side * spread
                parts.append(
                    f'<path d="M-2.6,0 Q0,-1.4 2.6,0 Q0,1.4 -2.6,0 Z" '
                    f'transform="translate({lx:.2f} {ly:.2f}) rotate({rot:.1f}) scale({scale:.2f})" '
                    f'fill="{color}"/>'
                )
        # Crown tip leaf at the very top of each branch.
        rad = math.radians(27)
        x = cx + side * rx * math.sin(rad)
        y = cy - ry * math.cos(rad)
        rot = -90 + side * (-52)
        parts.append(
            f'<path d="M-2.3,0 Q0,-1.2 2.3,0 Q0,1.2 -2.3,0 Z" '
            f'transform="translate({x:.2f} {y:.2f}) rotate({rot:.1f})" fill="{color}"/>'
        )
    # Crossed stem tie beneath the wreath.
    parts.append(
        f'<path d="M24.8,39.0 Q29,37.4 33.2,39.0 M25.8,40.4 Q29,38.7 32.2,40.4" '
        f'fill="none" stroke="{color}" stroke-width="1.1" stroke-linecap="round"/>'
    )
    return "".join(parts)


ROSETTE_D = _rosette_path(30.0, 31.2)
STAR_PTS = _star_points(30.0, 10.7, outer=3.45, inner=1.45)


def _medal_body(shape, grad_id, sheen_id, tier):
    stroke = tier["stroke"]
    inner = tier["inner"]
    hi = tier["highlight"]
    if shape == "circle":
        outer_el = (
            f'<circle cx="30" cy="31.2" r="9.3" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="1"/>'
            f'<circle cx="30" cy="31.2" r="9.3" fill="url(#{sheen_id})"/>'
            f'<circle cx="30" cy="31.2" r="7.7" fill="none" stroke="{inner}" stroke-width="0.7" stroke-opacity="0.32"/>'
        )
    elif shape == "hexagon":
        pts = "30,21.7 38.23,26.45 38.23,35.95 30,40.7 21.77,35.95 21.77,26.45"
        in_pts = "30,23.3 36.84,27.25 36.84,35.15 30,39.1 23.16,35.15 23.16,27.25"
        outer_el = (
            f'<polygon points="{pts}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="1" stroke-linejoin="round"/>'
            f'<polygon points="{pts}" fill="url(#{sheen_id})"/>'
            f'<polygon points="{in_pts}" fill="none" stroke="{inner}" stroke-width="0.7" stroke-opacity="0.32" stroke-linejoin="round"/>'
        )
    elif shape == "shield":
        d = "M20.9,22.0 H39.1 V32.2 Q39.1,39.3 30,40.7 Q20.9,39.3 20.9,32.2 Z"
        in_d = "M22.4,23.5 H37.6 V32.0 Q37.6,37.8 30,39.0 Q22.4,37.8 22.4,32.0 Z"
        outer_el = (
            f'<path d="{d}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="1" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="url(#{sheen_id})"/>'
            f'<path d="{in_d}" fill="none" stroke="{inner}" stroke-width="0.7" stroke-opacity="0.32"/>'
        )
    else:  # rosette
        outer_el = (
            f'<path d="{ROSETTE_D}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.95" stroke-linejoin="round"/>'
            f'<path d="{ROSETTE_D}" fill="url(#{sheen_id})"/>'
            f'<circle cx="30" cy="31.2" r="7.4" fill="none" stroke="{inner}" stroke-width="0.7" stroke-opacity="0.32"/>'
        )
    sheen = f'<ellipse cx="30" cy="27.8" rx="5.1" ry="2.8" fill="{hi}" fill-opacity="0.38"/>'
    return outer_el + sheen


def _finial(shape, tier):
    fill = tier["finial"]
    stroke = tier["stroke"]
    crest = tier["crest"]
    if shape == "hexagon":
        return f'<polygon points="{STAR_PTS}" fill="{fill}" stroke="{stroke}" stroke-width="0.65" stroke-linejoin="round"/>'
    if shape == "shield":
        return (
            f'<path d="M25.4,15.2 Q30,12.7 34.6,15.2" fill="none" stroke="{stroke}" stroke-width="1.05" stroke-linecap="round"/>'
            f'<circle cx="30" cy="11.2" r="1.45" fill="{fill}" stroke="{stroke}" stroke-width="0.6"/>'
            f'<circle cx="26.3" cy="12.7" r="1.05" fill="{fill}" stroke="{stroke}" stroke-width="0.6"/>'
            f'<circle cx="33.7" cy="12.7" r="1.05" fill="{fill}" stroke="{stroke}" stroke-width="0.6"/>'
        )
    if shape == "rosette":
        return (
            f'<path d="M25.0,15.1 L24.2,10.0 L27.5,12.4 L30,8.7 L32.5,12.4 L35.8,10.0 L35.0,15.1 Z" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="0.65" stroke-linejoin="round"/>'
            f'<circle cx="24.2" cy="9.4" r="0.9" fill="{crest}" stroke="{stroke}" stroke-width="0.5"/>'
            f'<circle cx="30" cy="8.1" r="1.1" fill="{crest}" stroke="{stroke}" stroke-width="0.5"/>'
            f'<circle cx="35.8" cy="9.4" r="0.9" fill="{crest}" stroke="{stroke}" stroke-width="0.5"/>'
        )
    return ""


def _pulse_clasp(tier):
    """Original MITNC Pulse metallic clasp carrying the heartbeat motif."""
    fill = tier["crest"]
    hi = tier["highlight"]
    stroke = tier["stroke"]
    bolt = tier["text"]
    return (
        f'<path d="M24.2,16.1 L25.6,15.2 H34.4 L35.8,16.1 L35.0,21.5 H25.0 Z" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="0.75" stroke-linejoin="round"/>'
        f'<path d="M25.8,15.9 H34.2 L33.8,17.4 H26.2 Z" fill="{hi}" fill-opacity="0.35"/>'
        f'<path d="M25.6,18.7 H27.7 L29.0,16.7 L30.2,20.4 L31.6,17.4 L32.5,18.7 H34.4" '
        f'fill="none" stroke="{bolt}" stroke-width="1.05" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def _ribbon(palette):
    r, s, st = palette["ribbon"], palette["ribbon_stroke"], palette["ribbon_stripe"]
    return (
        f'<path d="M18.2,13.6 L23.5,13.6 L29.1,23.2 L24.5,23.2 Z" fill="{r}" stroke="{s}" stroke-width="0.65" stroke-linejoin="round"/>'
        f'<path d="M20.3,13.6 L21.5,13.6 L27.0,23.2 L25.8,23.2 Z" fill="{st}" fill-opacity="0.9"/>'
        f'<path d="M41.8,13.6 L36.5,13.6 L30.9,23.2 L35.5,23.2 Z" fill="{r}" stroke="{s}" stroke-width="0.65" stroke-linejoin="round"/>'
        f'<path d="M39.7,13.6 L38.5,13.6 L33.0,23.2 L34.2,23.2 Z" fill="{st}" fill-opacity="0.9"/>'
    )


def _eyebrow_icon(color):
    return (
        f'<svg x="52" y="11.5" width="13" height="10" viewBox="0 0 16 12" aria-hidden="true">'
        f'<path d="M1,6.5 H4.4 L6.9,1.6 L9.1,10.4 L11.4,4.2 L12.7,6.5 H15" '
        f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        f"</svg>"
    )


def _trim_language(language, limit=20):
    if not language:
        return ""
    return language if len(language) <= limit else language[: limit - 1].rstrip() + "…"


def render_badge(kind, rank, *, language=None, theme="light", active=True):
    """Render a 250x55 Trendshift-style SVG achievement badge for MITNC Pulse."""
    if kind not in PERIODS:
        raise ValueError(f"Unsupported badge kind: {kind}")
    if theme not in THEMES:
        raise ValueError(f"Unsupported badge theme: {theme}")
    if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
        raise ValueError(f"Rank must be a positive integer: {rank}")

    palette = THEMES[theme]
    eyebrow, headline_suffix, shape = PERIODS[kind]
    lang_limit = 16 if kind == "rankings" else 20
    lang = (
        _trim_language(language, limit=lang_limit)
        if language and language != "Other"
        else ""
    )
    esc_lang = html.escape(lang)

    if not active:
        title = "MITNC Pulse · No longer verified as MITNC"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="250" height="55" viewBox="0 0 250 53" '
            f'role="img" aria-label="{title}"><title>{title}</title>'
            f'<rect x="0.5" y="0.5" width="249" height="52" rx="10" fill="{palette["muted_bg"]}" '
            f'stroke="{palette["muted_border"]}" stroke-width="1"/>'
            f'<circle cx="30" cy="26.5" r="11" fill="none" stroke="{palette["muted_border"]}" stroke-width="1.5"/>'
            f'<text x="30" y="31.5" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" '
            f'font-size="14" font-weight="700" fill="{palette["muted_text"]}">—</text>'
            f'{_eyebrow_icon(palette["muted_text"])}'
            f'<text x="68" y="19" font-family="Arial,Helvetica,sans-serif" font-size="8" font-weight="700" '
            f'letter-spacing="1" fill="{palette["muted_text"]}">MITNC PULSE</text>'
            f'<text x="52" y="37" font-family="Arial,Helvetica,sans-serif" font-size="13.5" font-weight="700" '
            f'fill="{palette["muted_text"]}">No Longer On MITNC</text></svg>'
        )

    headline = f"#{rank} {headline_suffix}"
    headline_size = "13.2" if len(headline) >= 26 else "14"
    title_scope = f" · {lang}" if lang else ""
    title = html.escape(f"{eyebrow}{title_scope} — {headline}")

    lang_span = (
        f'<tspan fill="{palette["lang"]}" font-weight="600" letter-spacing="0"> · {esc_lang}</tspan>'
        if lang
        else ""
    )

    if shape == "wreath":
        rank_size = "15.5" if rank < 10 else "13" if rank < 100 else "10.5"
        rank_y = "31.8" if rank < 10 else "31.0"
        emblem = (
            _laurel_wreath(palette["wreath"])
            + f'<text x="29" y="{rank_y}" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" '
            f'font-size="{rank_size}" font-weight="800" fill="{palette["wreath_rank"]}">{rank}</text>'
        )
        defs = ""
    else:
        tier, tier_key = _tier(rank, theme)
        grad_id = f"mp-g-{kind}-{tier_key}-{theme}"
        sheen_id = f"mp-h-{kind}-{tier_key}-{theme}"
        s0, s1, s2 = tier["stops"]
        hi = tier["highlight"]
        defs = (
            f"<defs>"
            f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{s0}"/>'
            f'<stop offset="50%" stop-color="{s1}"/>'
            f'<stop offset="100%" stop-color="{s2}"/>'
            f"</linearGradient>"
            f'<radialGradient id="{sheen_id}" cx="0.5" cy="0.28" r="0.58">'
            f'<stop offset="0%" stop-color="{hi}" stop-opacity="0.85"/>'
            f'<stop offset="65%" stop-color="{hi}" stop-opacity="0"/>'
            f"</radialGradient>"
            f"</defs>"
        )
        rank_size = "14.5" if rank < 10 else "12.5" if rank < 100 else "10"
        rank_y = "35.8" if rank < 10 else "35.2"
        emblem = (
            _ribbon(palette)
            + _medal_body(shape, grad_id, sheen_id, tier)
            + _finial(shape, tier)
            + _pulse_clasp(tier)
            + f'<text x="30" y="{rank_y}" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" '
            f'font-size="{rank_size}" font-weight="800" fill="{tier["text"]}">{rank}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="250" height="55" viewBox="0 0 250 53" '
        f'role="img" aria-label="{title}"><title>{title}</title>{defs}'
        f'<rect x="0.5" y="0.5" width="249" height="52" rx="10" fill="{palette["bg"]}" '
        f'stroke="{palette["border"]}" stroke-width="1"/>'
        f"{emblem}"
        f'{_eyebrow_icon(palette["icon"])}'
        f'<text x="68" y="19" font-family="Arial,Helvetica,sans-serif" font-size="8" font-weight="700" '
        f'letter-spacing="1" fill="{palette["eyebrow"]}">{eyebrow}{lang_span}</text>'
        f'<text x="52" y="37" font-family="Arial,Helvetica,sans-serif" font-size="{headline_size}" '
        f'font-weight="700" fill="{palette["headline"]}">{headline}</text></svg>'
    )


def _name_key(row):
    name = row["name"]
    return (name.lower(), name)


def _movers(snapshot, hours):
    end = datetime.datetime.fromisoformat(snapshot["updated"])
    start = end - datetime.timedelta(hours=hours)
    rows = []
    for r in snapshot["repositories"]:
        if r.get("fork") or r.get("license") != "MITNC" or r.get("stale"):
            continue
        history = r.get("starHistory")
        sample_raw = r.get("starsChecked")
        if not history or not sample_raw:
            continue
        sample = datetime.datetime.fromisoformat(sample_raw)
        if not (start < sample <= end):
            continue
        base = next(
            (p for p in reversed(history) if datetime.datetime.fromisoformat(p[0]) <= start),
            history[0],
        )
        gain = r["stars"] - base[1]
        if gain > 0:
            rows.append((r, gain))
    rows.sort(key=lambda pair: (-pair[1], -pair[0]["stars"], *_name_key(pair[0])))
    return [r for r, _ in rows]


def _ranked_by_stars(snapshot):
    rows = [
        r
        for r in snapshot["repositories"]
        if not r.get("fork") and r.get("license") == "MITNC" and r.get("stars", 0) > 0
    ]
    rows.sort(key=lambda r: (-r["stars"], *_name_key(r)))
    return rows


def current_ranks(snapshot, top=TOP_N):
    """Compute current Top-N overall and per-language slots keyed by repo ID."""
    achieved = snapshot["updated"][:10]
    earned = defaultdict(dict)
    boards = (
        ("daily", _movers(snapshot, 24)),
        ("weekly", _movers(snapshot, 168)),
        ("rankings", _ranked_by_stars(snapshot)),
    )
    for kind, ordered in boards:
        for idx, r in enumerate(ordered[:top], start=1):
            earned[r["id"]][kind] = {"rank": idx, "achieved": achieved}
        lang_counts = defaultdict(int)
        for r in ordered:
            lang = r.get("language")
            if not lang or lang == "Other":
                continue
            if lang_counts[lang] >= top:
                continue
            lang_counts[lang] += 1
            earned[r["id"]][f"{kind}-lang"] = {
                "rank": lang_counts[lang],
                "language": lang,
                "achieved": achieved,
            }
    return earned


def merge_achievements(existing, fresh):
    """Keep the best (lowest) rank per slot while refreshing changed languages."""
    merged = {k: dict(v) for k, v in (existing or {}).items()}
    for slot, entry in (fresh or {}).items():
        prev = merged.get(slot)
        if not prev:
            merged[slot] = dict(entry)
        elif slot.endswith("-lang") and prev.get("language") != entry.get("language"):
            merged[slot] = dict(entry)
        elif entry["rank"] < prev["rank"]:
            merged[slot] = dict(entry)
    return merged


def carry_achievements(row, old):
    """Preserve earned achievements across verification, including license changes."""
    if old and old.get("achievements"):
        row["achievements"] = {k: dict(v) for k, v in old["achievements"].items()}


def record_achievements(snapshot, top=TOP_N):
    """Update best-ever Top-N achievements in place on snapshot repositories."""
    fresh_by_id = current_ranks(snapshot, top=top)
    for r in snapshot["repositories"]:
        if r.get("fork") or r.get("license") != "MITNC":
            continue
        fresh = fresh_by_id.get(r["id"])
        if not fresh:
            continue
        r["achievements"] = merge_achievements(r.get("achievements"), fresh)


def slot_kind(slot):
    return slot.removesuffix("-lang")


def publish_trending_badges(snapshot, directory=Path("docs/badges/trending"), top=TOP_N):
    """Write Light and Dark SVG badges and return the exact published slot map."""
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True, exist_ok=True)
    fresh_by_id = current_ranks(snapshot, top=top)
    published = {}
    for r in snapshot["repositories"]:
        is_active = not r.get("fork") and r.get("license") == "MITNC"
        existing = r.get("achievements")
        fresh = fresh_by_id.get(r["id"]) if is_active else None
        slots = merge_achievements(existing, fresh)
        if not slots:
            continue
        repo_slots = {}
        repo_dir = directory / str(r["id"])
        for slot, entry in slots.items():
            kind = slot_kind(slot)
            if kind not in PERIODS:
                continue
            repo_dir.mkdir(exist_ok=True)
            lang = entry.get("language") if slot.endswith("-lang") else None
            rank = entry["rank"]
            (repo_dir / f"{slot}.svg").write_text(
                render_badge(kind, rank, language=lang, theme="light", active=is_active)
            )
            (repo_dir / f"{slot}-dark.svg").write_text(
                render_badge(kind, rank, language=lang, theme="dark", active=is_active)
            )
            if is_active:
                repo_slots[slot] = dict(entry)
        if repo_slots:
            published[str(r["id"])] = repo_slots
    return published
