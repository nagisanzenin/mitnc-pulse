"""Generate Midnight Rain horological telemetry SVG badges from a Pulse snapshot."""

import datetime
import html
import math
import shutil
from collections import defaultdict
from pathlib import Path

TOP_N = 25

PERIODS = {
    "rankings": ("MITNC RANKINGS", "Most Starred Repo", "wreath"),
    "daily": ("MITNC PULSE", "Repository of the Day", "dial"),
    "weekly": ("MITNC PULSE", "Repository of the Week", "octagon"),
    "monthly": ("MITNC PULSE", "Repository of the Month", "compass"),
    "yearly": ("MITNC PULSE", "Repository of the Year", "sovereign"),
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

# Shared Midnight Rain (dark) <-> Silver Overcast Daylight (light) polarity tokens.
THEMES = {
    "dark": {
        "bg_top": "#121c28",
        "bg_mid": "#0c131d",
        "bg_bot": "#070b11",
        "border": "#263a4b",
        "border_hi": "#4d768d",
        "rim": "#9cd8e8",
        "rim_opacity": "0.28",
        "divider": "#62e7e4",
        "divider_opacity": "0.18",
        "grid": "#7dd9e8",
        "grid_opacity": "0.06",
        "icon": "#ffef30",
        "eyebrow": "#62e7e4",
        "lang": "#d4e3f2",
        "headline": "#f3f6fa",
        "core_bg": "#080e16",
        "core_bg2": "#101a27",
        "shadow_opacity": "0.52",
        "aura_opacity": "0.24",
        "muted_bg_top": "#111720",
        "muted_bg_bot": "#090d13",
        "muted_border": "#2d3946",
        "muted_eyebrow": "#9cb0c4",
        "muted_text": "#b0becb",
        "muted_seal": "#42505f",
    },
    "light": {
        "bg_top": "#f8fafc",
        "bg_mid": "#eef2f7",
        "bg_bot": "#e3e9f1",
        "border": "#9eb0c4",
        "border_hi": "#6e88a3",
        "rim": "#ffffff",
        "rim_opacity": "0.88",
        "divider": "#1d354d",
        "divider_opacity": "0.14",
        "grid": "#1b3a52",
        "grid_opacity": "0.06",
        "icon": "#9e7a00",
        "eyebrow": "#0a6b7a",
        "lang": "#34485c",
        "headline": "#0d1520",
        "core_bg": "#111a26",
        "core_bg2": "#1c2838",
        "shadow_opacity": "0.18",
        "aura_opacity": "0.16",
        "muted_bg_top": "#f3f5f8",
        "muted_bg_bot": "#e7ecf2",
        "muted_border": "#b5c1ce",
        "muted_eyebrow": "#607080",
        "muted_text": "#4c5c6c",
        "muted_seal": "#8b99a8",
    },
}

# Brushed 4-stop metallic palettes calibrated per rank tier and polarity.
TIERS = {
    (1, "dark"): {
        "stops": ("#fff7b2", "#ffdf55", "#d9a21b", "#8a5f08"),
        "stroke": "#fff2a6",
        "bevel": "#5b3d05",
        "sheen": "#fffbe0",
        "aura": "#ffef30",
        "chamfer": "#ffef30",
        "rank_text": "#ffef30",
        "headline_rank": "#ffef30",
        "wreath": "#f5cf47",
        "wreath_hi": "#fff3a8",
    },
    (1, "light"): {
        "stops": ("#fae282", "#dfb02e", "#b58112", "#754f06"),
        "stroke": "#8f650b",
        "bevel": "#543804",
        "sheen": "#fff6cc",
        "aura": "#c89514",
        "chamfer": "#b8860b",
        "rank_text": "#ffe77a",
        "headline_rank": "#8c6500",
        "wreath": "#a6780e",
        "wreath_hi": "#d4a226",
    },
    (2, "dark"): {
        "stops": ("#f5f8fc", "#d4dfec", "#9aabbf", "#5e6d80"),
        "stroke": "#eef4fa",
        "bevel": "#384454",
        "sheen": "#ffffff",
        "aura": "#d4e2f2",
        "chamfer": "#cfdbe8",
        "rank_text": "#eef4fa",
        "headline_rank": "#dce6f2",
        "wreath": "#c5d3e3",
        "wreath_hi": "#f0f5fb",
    },
    (2, "light"): {
        "stops": ("#e5ecf4", "#bac7d6", "#8393a6", "#505f70"),
        "stroke": "#5f6f82",
        "bevel": "#364250",
        "sheen": "#f7fafd",
        "aura": "#778ba1",
        "chamfer": "#687a8f",
        "rank_text": "#eef4fa",
        "headline_rank": "#415266",
        "wreath": "#5d6f82",
        "wreath_hi": "#8a9cb0",
    },
    (3, "dark"): {
        "stops": ("#f5c59c", "#d68c54", "#a35b2a", "#5f3011"),
        "stroke": "#f2bc91",
        "bevel": "#45210a",
        "sheen": "#ffe5cf",
        "aura": "#e3955a",
        "chamfer": "#e3955a",
        "rank_text": "#ffcca3",
        "headline_rank": "#eba26b",
        "wreath": "#d98f57",
        "wreath_hi": "#f5c79e",
    },
    (3, "light"): {
        "stops": ("#e3ab7e", "#bc723c", "#8c4a1d", "#572a0d"),
        "stroke": "#7d4117",
        "bevel": "#421f09",
        "sheen": "#f7d6ba",
        "aura": "#b56934",
        "chamfer": "#9c5422",
        "rank_text": "#ffd7b5",
        "headline_rank": "#8f491a",
        "wreath": "#9a5422",
        "wreath_hi": "#c97c44",
    },
    ("default", "dark"): {
        "stops": ("#aef9f8", "#62e7e4", "#1ea3b0", "#0b5262"),
        "stroke": "#8ff4f2",
        "bevel": "#063642",
        "sheen": "#e3ffff",
        "aura": "#62e7e4",
        "chamfer": "#62e7e4",
        "rank_text": "#7ef5f2",
        "headline_rank": "#62e7e4",
        "wreath": "#52dfe0",
        "wreath_hi": "#a6faf9",
    },
    ("default", "light"): {
        "stops": ("#72dce0", "#1c98a6", "#0d6c7a", "#07424d"),
        "stroke": "#0b6270",
        "bevel": "#052f38",
        "sheen": "#ccf6f8",
        "aura": "#0e7f8f",
        "chamfer": "#0a6b7a",
        "rank_text": "#a6f6f7",
        "headline_rank": "#0a6b7a",
        "wreath": "#0d7382",
        "wreath_hi": "#2aa4b3",
    },
}

# Chamfered 250x55 plate path: crisp 2px corners + 9px 45-deg top-right chamfer (--edge).
PLATE_PATH = (
    "M2.5,0.5 H240.5 L249.5,9.5 V52.5 Q249.5,54.5 247.5,54.5 "
    "H2.5 Q0.5,54.5 0.5,52.5 V2.5 Q0.5,0.5 2.5,0.5 Z"
)
PLATE_CLIP = (
    "M2.5,0.5 H240.5 L249.5,9.5 V52.5 Q249.5,54.5 247.5,54.5 "
    "H2.5 Q0.5,54.5 0.5,52.5 V2.5 Q0.5,0.5 2.5,0.5 Z"
)

MICRO_CHAMFER = 6

LICENSE_STATUS_STYLES = {
    ("verified", "dark"): ("#0c2a31", "#62e7e4", "#62e7e4"),
    ("verified", "light"): ("#d7eff2", "#085d6b", "#0a7485"),
    ("stale", "dark"): ("#2c220c", "#ffd25a", "#ffd25a"),
    ("stale", "light"): ("#f6ead0", "#7d5100", "#a66d00"),
    ("inactive", "dark"): ("#171e27", "#9aa8b8", "#6f7f90"),
    ("inactive", "light"): ("#e5eaf0", "#4d5d6e", "#768798"),
}


def _tier(rank, theme):
    key = rank if rank in (1, 2, 3) else "default"
    return TIERS[(key, theme)], str(key)


def _poly(points):
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def _regular_polygon(cx, cy, radius, sides, offset_deg=-90.0):
    pts = []
    for i in range(sides):
        a = math.radians(offset_deg + i * (360.0 / sides))
        pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    return _poly(pts)


def _compass_star_path(cx, cy, r_major=16.5, r_minor=12.6, r_valley=9.4):
    """8-point architectural compass rose with alternating major/minor facets."""
    pts = []
    for i in range(16):
        ang = math.radians(-90.0 + i * 22.5)
        if i % 4 == 0:
            r = r_major
        elif i % 4 == 2:
            r = r_minor
        else:
            r = r_valley
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return _poly(pts)


def _sovereign_burst_path(cx, cy, points=16, r_out=16.0, r_in=13.3):
    """16-facet architectural guilloche sunburst medallion."""
    pts = []
    for i in range(points * 2):
        ang = math.radians(-90.0 + i * (180.0 / points))
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return _poly(pts)


def _dial_ticks(cx, cy, r_in=13.6, r_out=16.2, stroke="#fff", accent="#fff"):
    parts = []
    for i in range(12):
        ang = math.radians(-90.0 + i * 30.0)
        cardinal = i % 3 == 0
        ri = r_in - (0.7 if cardinal else 0.0)
        ro = r_out + (0.6 if cardinal else 0.0)
        x1, y1 = cx + ri * math.cos(ang), cy + ri * math.sin(ang)
        x2, y2 = cx + ro * math.cos(ang), cy + ro * math.sin(ang)
        sw = "1.2" if cardinal else "0.7"
        col = accent if cardinal else stroke
        op = "0.95" if cardinal else "0.62"
        parts.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{col}" stroke-width="{sw}" stroke-opacity="{op}" stroke-linecap="round"/>'
        )
    return "".join(parts)


def _laurel_wreath(cx, cy, color, highlight):
    """Symmetric tapered olive laurel wreath framing a recessed metallic core."""
    parts = []
    rx, ry = 14.9, 13.4
    leaf_angles = (146, 125, 104, 83, 62, 41)
    for side in (-1, 1):
        stem_pts = []
        for deg in (160, 144, 125, 104, 83, 62, 41, 28):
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
            tx = -side * rx * math.cos(rad)
            ty = -ry * math.sin(rad)
            tlen = math.hypot(tx, ty)
            ux, uy = tx / tlen, ty / tlen
            nx, ny = side * (-uy), side * ux
            tangent_deg = math.degrees(math.atan2(uy, ux))
            scale = 1.02 - idx * 0.055
            for sign, spread, push, fill in (
                (1, 29, 2.2, highlight),
                (-1, -31, 1.95, color),
            ):
                lx = x + nx * sign * push + ux * 1.1
                ly = y + ny * sign * push + uy * 1.1
                rot = tangent_deg + side * spread
                parts.append(
                    f'<path d="M-2.7,0 Q0,-1.35 2.7,0 Q0,1.35 -2.7,0 Z" '
                    f'transform="translate({lx:.2f} {ly:.2f}) rotate({rot:.1f}) scale({scale:.2f})" '
                    f'fill="{fill}"/>'
                )
        rad = math.radians(25)
        x = cx + side * rx * math.sin(rad)
        y = cy - ry * math.cos(rad)
        rot = -90 + side * (-52)
        parts.append(
            f'<path d="M-2.4,0 Q0,-1.2 2.4,0 Q0,1.2 -2.4,0 Z" '
            f'transform="translate({x:.2f} {y:.2f}) rotate({rot:.1f})" fill="{highlight}"/>'
        )
    parts.append(
        f'<path d="M{cx - 4.4:.1f},{cy + 13.0:.1f} Q{cx:.1f},{cy + 11.4:.1f} {cx + 4.4:.1f},{cy + 13.0:.1f}" '
        f'fill="none" stroke="{highlight}" stroke-width="1.15" stroke-linecap="round"/>'
    )
    return "".join(parts)


def _emblem(shape, rank, grad_id, core_id, tier, palette):
    cx, cy = 28.0, 27.5
    stroke = tier["stroke"]
    bevel = tier["bevel"]
    sheen = tier["sheen"]
    shadow_op = palette["shadow_opacity"]
    rank_size = "13.5" if rank < 10 else "11.5" if rank < 100 else "9.4"
    rank_y = "32.1" if rank < 10 else "31.5" if rank < 100 else "30.8"

    shadow = f'<circle cx="{cx:.1f}" cy="{cy + 1.4:.1f}" r="15.8" fill="#000000" fill-opacity="{shadow_op}"/>'

    if shape == "dial":
        # Daily (24h): Milled Chronometer Disc with 12-hour watch dial ticks.
        body = (
            shadow
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="16.8" fill="none" stroke="{stroke}" stroke-width="0.9" stroke-opacity="0.45"/>'
            + _dial_ticks(cx, cy, 13.4, 16.4, stroke=stroke, accent=sheen)
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="13.2" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.9"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11.2" fill="none" stroke="{bevel}" stroke-width="0.7" stroke-opacity="0.55"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="9.7" fill="url(#{core_id})" stroke="{stroke}" stroke-width="0.65" stroke-opacity="0.75"/>'
            + f'<path d="M{cx - 7.4:.1f},{cy - 5.2:.1f} A9.2,9.2 0 0 1 {cx + 7.4:.1f},{cy - 5.2:.1f}" fill="none" stroke="{sheen}" stroke-width="0.8" stroke-opacity="0.45" stroke-linecap="round"/>'
        )
    elif shape == "octagon":
        # Weekly (7d): Faceted Octagonal Telemetry Shield + top diamond apex pip.
        outer_oct = _regular_polygon(cx, cy + 0.8, 15.3, 8, offset_deg=-67.5)
        mid_oct = _regular_polygon(cx, cy + 0.8, 12.7, 8, offset_deg=-67.5)
        inner_oct = _regular_polygon(cx, cy + 0.8, 10.1, 8, offset_deg=-67.5)
        body = (
            f'<polygon points="{outer_oct}" transform="translate(0 1.4)" fill="#000000" fill-opacity="{shadow_op}"/>'
            + f'<polygon points="{outer_oct}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.95" stroke-linejoin="miter"/>'
            + f'<polygon points="{mid_oct}" fill="none" stroke="{bevel}" stroke-width="0.75" stroke-opacity="0.55"/>'
            + f'<polygon points="{inner_oct}" fill="url(#{core_id})" stroke="{stroke}" stroke-width="0.7" stroke-opacity="0.8"/>'
            + f'<polygon points="{cx:.1f},9.2 {cx + 2.2:.1f},11.6 {cx:.1f},14.0 {cx - 2.2:.1f},11.6" fill="{sheen}" stroke="{bevel}" stroke-width="0.55"/>'
        )
        rank_y = "32.8" if rank < 10 else "32.2" if rank < 100 else "31.5"
    elif shape == "compass":
        # Monthly (30d): 8-Point Architectural Compass Starburst framing recessed core.
        star_pts = _compass_star_path(cx, cy)
        body = (
            f'<polygon points="{star_pts}" transform="translate(0 1.3)" fill="#000000" fill-opacity="{shadow_op}"/>'
            + f'<polygon points="{star_pts}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.85" stroke-linejoin="miter"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10.4" fill="none" stroke="{bevel}" stroke-width="0.75" stroke-opacity="0.55"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="9.3" fill="url(#{core_id})" stroke="{stroke}" stroke-width="0.7" stroke-opacity="0.85"/>'
            + f'<path d="M{cx - 6.6:.1f},{cy - 5.1:.1f} A8.4,8.4 0 0 1 {cx + 6.6:.1f},{cy - 5.1:.1f}" fill="none" stroke="{sheen}" stroke-width="0.75" stroke-opacity="0.45" stroke-linecap="round"/>'
        )
    elif shape == "sovereign":
        # Yearly (365d): 16-Facet Guilloche Sunburst Seal + triple geometric diamond crest.
        burst_pts = _sovereign_burst_path(cx, cy + 1.0)
        body = (
            f'<polygon points="{burst_pts}" transform="translate(0 1.3)" fill="#000000" fill-opacity="{shadow_op}"/>'
            + f'<polygon points="{burst_pts}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.85" stroke-linejoin="round"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy + 1.0:.1f}" r="11.8" fill="none" stroke="{bevel}" stroke-width="0.8" stroke-opacity="0.55"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy + 1.0:.1f}" r="9.6" fill="url(#{core_id})" stroke="{stroke}" stroke-width="0.8" stroke-opacity="0.9"/>'
            + f'<polygon points="{cx:.1f},7.6 {cx + 2.0:.1f},9.8 {cx:.1f},12.0 {cx - 2.0:.1f},9.8" fill="{sheen}" stroke="{bevel}" stroke-width="0.5"/>'
            + f'<polygon points="{cx - 5.4:.1f},9.4 {cx - 4.0:.1f},10.8 {cx - 5.4:.1f},12.2 {cx - 6.8:.1f},10.8" fill="{sheen}" stroke="{bevel}" stroke-width="0.45"/>'
            + f'<polygon points="{cx + 5.4:.1f},9.4 {cx + 6.8:.1f},10.8 {cx + 5.4:.1f},12.2 {cx + 4.0:.1f},10.8" fill="{sheen}" stroke="{bevel}" stroke-width="0.45"/>'
        )
        rank_y = "33.0" if rank < 10 else "32.4" if rank < 100 else "31.6"
    else:
        # Rankings (Top Starred): Tier-colored Laurel Wreath enclosing machined core disc.
        body = (
            _laurel_wreath(cx, cy, tier["wreath"], tier["wreath_hi"])
            + f'<circle cx="{cx:.1f}" cy="{cy + 0.5:.1f}" r="10.4" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="0.75"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy + 0.5:.1f}" r="8.9" fill="url(#{core_id})" stroke="{bevel}" stroke-width="0.6" stroke-opacity="0.65"/>'
            + f'<path d="M{cx - 6.4:.1f},{cy - 4.8:.1f} A8.1,8.1 0 0 1 {cx + 6.4:.1f},{cy - 4.8:.1f}" fill="none" stroke="{sheen}" stroke-width="0.7" stroke-opacity="0.45" stroke-linecap="round"/>'
        )
        rank_y = "32.5" if rank < 10 else "31.9" if rank < 100 else "31.2"

    numeral = (
        f'<text x="{cx:.1f}" y="{rank_y}" text-anchor="middle" '
        f'font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',Helvetica,Arial,sans-serif" '
        f'font-size="{rank_size}" font-weight="800" fill="{tier["rank_text"]}">{rank}</text>'
    )
    return body + numeral


def _eyebrow_icon(color, x=63, y=12.4, w=12, h=9):
    return (
        f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 16 12" aria-hidden="true">'
        f'<path d="M1,6.5 H4.4 L6.9,1.5 L9.1,10.5 L11.4,4.2 L12.7,6.5 H15" '
        f'fill="none" stroke="{color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"/>'
        f"</svg>"
    )


def _trim_language(language, limit=18):
    if not language:
        return ""
    return language if len(language) <= limit else language[: limit - 1].rstrip() + "…"


def render_micro_plate(
    left_text,
    right_text,
    *,
    right_bg,
    right_fg,
    accent,
    theme="dark",
    aria_label=None,
    left_width=None,
    right_width=None,
):
    """Render a 24px Midnight Rain chamfered telemetry micro-plate (Family 1 & 2)."""
    if theme not in THEMES:
        raise ValueError(f"Unsupported badge theme: {theme}")
    dark = theme == "dark"
    bg_l0 = "#131c28" if dark else "#f6f8fb"
    bg_l1 = "#0a0f17" if dark else "#e7edf4"
    border = "#2c4154" if dark else "#a2b3c5"
    rim = "#a8deed" if dark else "#ffffff"
    rim_op = "0.26" if dark else "0.85"
    left_fg = "#dde6f0" if dark else "#14202e"
    icon_col = "#ffef30" if dark else "#9a7600"

    # Measure generous widths for uppercase monospace/sans labels so text never clips.
    lw = left_width if left_width is not None else max(60, int(math.ceil(len(left_text) * 6.5)) + 32)
    rw = right_width if right_width is not None else max(52, int(math.ceil(len(right_text) * 7.6)) + 22)
    w = lw + rw
    h = 24
    c = MICRO_CHAMFER

    plate = (
        f"M2,0.5 H{w - c - 0.5:.1f} L{w - 0.5:.1f},{c + 0.5:.1f} V{h - 2.5:.1f} "
        f"Q{w - 0.5:.1f},{h - 0.5:.1f} {w - 2.5:.1f},{h - 0.5:.1f} "
        f"H2.5 Q0.5,{h - 0.5:.1f} 0.5,{h - 2.5:.1f} V2.5 Q0.5,0.5 2,0.5 Z"
    )
    esc_left = html.escape(left_text)
    esc_right = html.escape(right_text)
    title = html.escape(aria_label or f"{left_text} {right_text}")

    left_text_x = 22 + (lw - 22) / 2.0
    right_text_x = lw + rw / 2.0

    uid = f"{theme}-{w}-{lw}"
    mc_id = f"mp-mc-{uid}"
    ml_id = f"mp-ml-{uid}"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{title}"><title>{title}</title>'
        f"<defs>"
        f'<clipPath id="{mc_id}"><path d="{plate}"/></clipPath>'
        f'<linearGradient id="{ml_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{bg_l0}"/><stop offset="100%" stop-color="{bg_l1}"/>'
        f"</linearGradient>"
        f"</defs>"
        f'<g clip-path="url(#{mc_id})">'
        f'<rect width="{lw}" height="{h}" fill="url(#{ml_id})"/>'
        f'<rect x="{lw}" width="{rw}" height="{h}" fill="{right_bg}"/>'
        f'<line x1="{lw}" y1="0" x2="{lw}" y2="{h}" stroke="{accent}" stroke-opacity="0.38" stroke-width="1"/>'
        f'<line x1="2" y1="1.2" x2="{w - c - 1:.1f}" y2="1.2" stroke="{rim}" stroke-opacity="{rim_op}" stroke-width="0.8"/>'
        f'<polygon points="{w - c - 0.5:.1f},0.5 {w - 0.5:.1f},0.5 {w - 0.5:.1f},{c + 0.5:.1f}" fill="{accent}" fill-opacity="0.22"/>'
        f"</g>"
        f'<path d="{plate}" fill="none" stroke="{border}" stroke-width="1"/>'
        f'<path d="M{w - c - 0.5:.1f},0.5 L{w - 0.5:.1f},{c + 0.5:.1f}" fill="none" stroke="{accent}" stroke-width="1.15" stroke-opacity="0.85"/>'
        f'{_eyebrow_icon(icon_col, x=7, y=7.6, w=11, h=8.5)}'
        f'<text x="{left_text_x:.1f}" y="15.3" text-anchor="middle" '
        f'font-family="\'SF Mono\',ui-monospace,Menlo,Consolas,monospace" font-size="9.5" font-weight="700" '
        f'letter-spacing="0.45" fill="{left_fg}">{esc_left}</text>'
        f'<text x="{right_text_x:.1f}" y="15.5" text-anchor="middle" '
        f'font-family="\'SF Mono\',ui-monospace,Menlo,Consolas,monospace" font-size="10.2" font-weight="700" '
        f'fill="{right_fg}">{esc_right}</text></svg>'
    )


def render_license_badge(status, *, theme="dark", version=None):
    """Render a 24px Midnight Rain MITNC license status micro-plate."""
    if status not in ("verified", "stale", "inactive"):
        raise ValueError(f"Unsupported license status: {status}")
    if theme not in THEMES:
        raise ValueError(f"Unsupported badge theme: {theme}")
    right_bg, right_fg, accent = LICENSE_STATUS_STYLES[(status, theme)]
    label = f"MITNC {version}" if version else "MITNC"
    return render_micro_plate(
        label,
        status.upper(),
        right_bg=right_bg,
        right_fg=right_fg,
        accent=accent,
        theme=theme,
        aria_label=f"{label} {status}",
        left_width=82 if version else 66,
        right_width=72,
    )


def render_badge(kind, rank, *, language=None, theme="light", active=True):
    """Render a 250x55 Midnight Rain horological SVG achievement badge."""
    if kind not in PERIODS:
        raise ValueError(f"Unsupported badge kind: {kind}")
    if theme not in THEMES:
        raise ValueError(f"Unsupported badge theme: {theme}")
    if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
        raise ValueError(f"Rank must be a positive integer: {rank}")

    palette = THEMES[theme]
    eyebrow, headline_suffix, shape = PERIODS[kind]
    lang_limit = 16 if kind == "rankings" else 19
    lang = (
        _trim_language(language, limit=lang_limit)
        if language and language != "Other"
        else ""
    )
    esc_lang = html.escape(lang)
    clip_id = f"mp-clip-{kind}-{theme}"

    if not active:
        title = "MITNC Pulse · No longer verified as MITNC"
        seal_oct = _regular_polygon(28.0, 27.5, 13.8, 8, offset_deg=-67.5)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="250" height="55" viewBox="0 0 250 55" '
            f'role="img" aria-label="{title}"><title>{title}</title>'
            f"<defs>"
            f'<clipPath id="{clip_id}"><path d="{PLATE_CLIP}"/></clipPath>'
            f'<linearGradient id="mp-mb-{theme}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{palette["muted_bg_top"]}"/>'
            f'<stop offset="100%" stop-color="{palette["muted_bg_bot"]}"/>'
            f"</linearGradient>"
            f"</defs>"
            f'<g clip-path="url(#{clip_id})">'
            f'<rect width="250" height="55" fill="url(#mp-mb-{theme})"/>'
            f'<line x1="54" y1="12" x2="54" y2="43" stroke="{palette["muted_seal"]}" stroke-opacity="0.35" stroke-width="1"/>'
            f"</g>"
            f'<path d="{PLATE_PATH}" fill="none" stroke="{palette["muted_border"]}" stroke-width="1"/>'
            f'<polygon points="{seal_oct}" fill="none" stroke="{palette["muted_seal"]}" stroke-width="1.3" stroke-dasharray="3.5 2"/>'
            f'<line x1="21.5" y1="34.0" x2="34.5" y2="21.0" stroke="{palette["muted_seal"]}" stroke-width="1.4" stroke-linecap="round"/>'
            f'{_eyebrow_icon(palette["muted_eyebrow"])}'
            f'<text x="79" y="19.5" font-family="\'SF Mono\',ui-monospace,Menlo,Consolas,monospace" '
            f'font-size="7.6" font-weight="700" letter-spacing="0.9" fill="{palette["muted_eyebrow"]}">MITNC PULSE · ARCHIVED</text>'
            f'<text x="63" y="38.5" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',Helvetica,Arial,sans-serif" '
            f'font-size="13.2" font-weight="700" fill="{palette["muted_text"]}">No Longer on MITNC</text></svg>'
        )

    tier, tier_key = _tier(rank, theme)
    headline_plain = f"#{rank} {headline_suffix}"
    headline_size = "12.6" if len(headline_plain) >= 25 else "13.4"
    title_scope = f" · {lang}" if lang else ""
    title = html.escape(f"{eyebrow}{title_scope} — {headline_plain}")

    lang_span = (
        f'<tspan fill="{palette["lang"]}" font-weight="600" letter-spacing="0"> · {esc_lang}</tspan>'
        if lang
        else ""
    )

    bg_id = f"mp-bg-{kind}-{tier_key}-{theme}"
    aura_id = f"mp-au-{kind}-{tier_key}-{theme}"
    grad_id = f"mp-g-{kind}-{tier_key}-{theme}"
    core_id = f"mp-c-{kind}-{tier_key}-{theme}"
    border_id = f"mp-bd-{kind}-{tier_key}-{theme}"
    s0, s1, s2, s3 = tier["stops"]

    defs = (
        f"<defs>"
        f'<clipPath id="{clip_id}"><path d="{PLATE_CLIP}"/></clipPath>'
        f'<linearGradient id="{bg_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{palette["bg_top"]}"/>'
        f'<stop offset="56%" stop-color="{palette["bg_mid"]}"/>'
        f'<stop offset="100%" stop-color="{palette["bg_bot"]}"/>'
        f"</linearGradient>"
        f'<radialGradient id="{aura_id}" cx="0.12" cy="0.5" r="0.34">'
        f'<stop offset="0%" stop-color="{tier["aura"]}" stop-opacity="{palette["aura_opacity"]}"/>'
        f'<stop offset="65%" stop-color="{tier["aura"]}" stop-opacity="0.04"/>'
        f'<stop offset="100%" stop-color="{tier["aura"]}" stop-opacity="0"/>'
        f"</radialGradient>"
        f'<linearGradient id="{grad_id}" x1="0.14" y1="0" x2="0.86" y2="1">'
        f'<stop offset="0%" stop-color="{s0}"/>'
        f'<stop offset="32%" stop-color="{s1}"/>'
        f'<stop offset="72%" stop-color="{s2}"/>'
        f'<stop offset="100%" stop-color="{s3}"/>'
        f"</linearGradient>"
        f'<linearGradient id="{core_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{palette["core_bg2"]}"/>'
        f'<stop offset="100%" stop-color="{palette["core_bg"]}"/>'
        f"</linearGradient>"
        f'<linearGradient id="{border_id}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{palette["border_hi"]}"/>'
        f'<stop offset="45%" stop-color="{palette["border"]}"/>'
        f'<stop offset="100%" stop-color="{tier["chamfer"]}" stop-opacity="0.55"/>'
        f"</linearGradient>"
        f"</defs>"
    )

    atmosphere = (
        f'<g clip-path="url(#{clip_id})">'
        f'<rect width="250" height="55" fill="url(#{bg_id})"/>'
        f'<rect width="250" height="55" fill="url(#{aura_id})"/>'
        # Faint Midnight Rain atmospheric rainlines on right margin.
        f'<g stroke="{palette["grid"]}" stroke-opacity="{palette["grid_opacity"]}" stroke-width="1">'
        f'<line x1="226" y1="0" x2="212" y2="55"/>'
        f'<line x1="236" y1="0" x2="222" y2="55"/>'
        f'<line x1="246" y1="0" x2="232" y2="55"/>'
        f"</g>"
        # Top wet-specular rim + emblem/text vertical telemetry hairline.
        f'<line x1="3" y1="1.35" x2="239.5" y2="1.35" stroke="{palette["rim"]}" stroke-opacity="{palette["rim_opacity"]}" stroke-width="0.85"/>'
        f'<line x1="54" y1="11.5" x2="54" y2="43.5" stroke="{palette["divider"]}" stroke-opacity="{palette["divider_opacity"]}" stroke-width="1"/>'
        # Subtle registration tick at bottom-left corner.
        f'<path d="M5,49.5 H11" stroke="{tier["chamfer"]}" stroke-opacity="0.45" stroke-width="1"/>'
        f"</g>"
        f'<path d="{PLATE_PATH}" fill="none" stroke="url(#{border_id})" stroke-width="1"/>'
        # Voltage chamfer highlight along the 45-degree cut.
        f'<path d="M240.5,0.5 L249.5,9.5" fill="none" stroke="{tier["chamfer"]}" stroke-width="1.4" stroke-opacity="0.9"/>'
    )

    emblem = _emblem(shape, rank, grad_id, core_id, tier, palette)
    text_block = (
        f'<g clip-path="url(#{clip_id})">'
        f'{_eyebrow_icon(palette["icon"])}'
        f'<text x="79" y="19.5" font-family="\'SF Mono\',ui-monospace,Menlo,Consolas,monospace" '
        f'font-size="7.6" font-weight="700" letter-spacing="0.85" fill="{palette["eyebrow"]}">{eyebrow}{lang_span}</text>'
        f'<text x="63" y="38.5" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',Helvetica,Arial,sans-serif" '
        f'font-size="{headline_size}" letter-spacing="-0.15">'
        f'<tspan fill="{tier["headline_rank"]}" font-weight="800">#{rank}</tspan>'
        f'<tspan fill="{palette["headline"]}" font-weight="700"> {headline_suffix}</tspan>'
        f"</text></g>"
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="250" height="55" viewBox="0 0 250 55" '
        f'role="img" aria-label="{title}"><title>{title}</title>{defs}'
        f"{atmosphere}{emblem}{text_block}</svg>"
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
