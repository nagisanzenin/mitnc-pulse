"""Generate compact README badges from one timestamped Pulse snapshot."""

import datetime
import json
from pathlib import Path

LABELS = {
    "all-time": ("all-time adopters", 120, "#08785b"),
    "migrated": ("migrated", 74, "#38649b"),
    "repositories": ("MITNC repos", 94, "#08785b"),
    "owners": ("unique owners", 103, "#aa5700"),
    "adoptions-24h": ("adoptions / 24h", 110, "#6953aa"),
}


def metrics(snapshot):
    end = datetime.datetime.fromisoformat(snapshot["updated"])
    start = end - datetime.timedelta(hours=24)
    tracked = [r for r in snapshot["repositories"] if not r["fork"]]
    active = [row for row in tracked if row["license"] == "MITNC"]
    return {
        "all-time": sum(
            any(e["target"] == "MITNC" for e in r["events"]) for r in tracked
        ),
        "migrated": sum(
            any(e["type"] == "Migrated" for e in r["events"]) for r in tracked
        ),
        "repositories": len(active),
        "owners": len({row["owner"] for row in active}),
        "adoptions-24h": sum(
            start < datetime.datetime.fromisoformat(row["events"][-1]["date"]) <= end
            for row in active
        ),
    }


def svg(key, value):
    label, left, color = LABELS[key]
    text = f"{value:,}"
    right = max(34, len(text) * 8 + 14)
    width = left + right
    title = f"{label} {text}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" role="img" aria-label="{title}">
<title>{title}</title>
<clipPath id="round"><rect width="{width}" height="20" rx="3"/></clipPath>
<g clip-path="url(#round)"><rect width="{left}" height="20" fill="#555"/><rect x="{left}" width="{right}" height="20" fill="{color}"/></g>
<g font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" fill="#fff" text-anchor="middle">
<text x="{left / 2}" y="14">{label}</text><text x="{left + right / 2}" y="14">{text}</text>
</g></svg>"""


def publish(snapshot, directory=Path("docs/badges")):
    directory.mkdir(exist_ok=True)
    counts = metrics(snapshot)
    for key, value in counts.items():
        (directory / f"{key}.svg").write_text(svg(key, value))
    (directory / "metrics.json").write_text(
        json.dumps({"updated": snapshot["updated"], **counts}, indent=2) + "\n"
    )
