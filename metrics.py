"""Generate compact Midnight Rain telemetry README badges from one snapshot."""

import datetime
import json
from pathlib import Path

from badges import render_micro_plate
from verify import VERSION_EVENTS, VERSIONS, current_version

# Semantic Midnight Rain channels (zero rogue purple / legacy emerald).
# Each entry: (label, dark=(bg, fg, accent), light=(bg, fg, accent))
LABELS = {
    "all-time": (
        "ALL-TIME ADOPTERS",
        ("#0f2730", "#7cf0ee", "#62e7e4"),
        ("#d9eff2", "#085d6b", "#0a7485"),
    ),
    "migrated": (
        "MIGRATED",
        ("#18203c", "#a5b6ff", "#99a9ff"),
        ("#e1e6f7", "#364682", "#47599e"),
    ),
    "repositories": (
        "MITNC REPOS",
        ("#0c2b33", "#62e7e4", "#62e7e4"),
        ("#d7eff2", "#085d6b", "#0a7485"),
    ),
    "owners": (
        "UNIQUE OWNERS",
        ("#2e1818", "#ff9582", "#ff816e"),
        ("#f7e3df", "#9e3729", "#ba4636"),
    ),
    "adoptions-24h": (
        "ADOPTIONS / 24H",
        ("#28240c", "#ffef30", "#ffef30"),
        ("#f5edd2", "#7d5d00", "#9e7800"),
    ),
}


def last_adoption(row):
    return next(e for e in reversed(row["events"]) if e["type"] not in VERSION_EVENTS)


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
            start < datetime.datetime.fromisoformat(last_adoption(row)["date"]) <= end
            for row in active
        ),
    }


def svg(key, value, *, theme="dark"):
    label, dark_style, light_style = LABELS[key]
    right_bg, right_fg, accent = dark_style if theme == "dark" else light_style
    text = f"{value:,}"
    return render_micro_plate(
        label,
        text,
        right_bg=right_bg,
        right_fg=right_fg,
        accent=accent,
        theme=theme,
        aria_label=f"{label.lower()} {text}",
    )


def publish(snapshot, directory=Path("docs/badges")):
    directory.mkdir(exist_ok=True)
    counts = metrics(snapshot)
    for key, value in counts.items():
        (directory / f"{key}.svg").write_text(svg(key, value, theme="dark"))
        (directory / f"{key}-light.svg").write_text(svg(key, value, theme="light"))
    versions = {
        version: sum(
            not r["fork"] and current_version(r) == version
            for r in snapshot["repositories"]
        )
        for version in VERSIONS
    }
    (directory / "metrics.json").write_text(
        json.dumps(
            {"updated": snapshot["updated"], **counts, "versions": versions}, indent=2
        )
        + "\n"
    )
