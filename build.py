"""Build RSS and static SVG badges from the same public snapshot."""

import datetime
import email.utils
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from badges import publish_trending_badges
from metrics import publish
from update import DATA


def build():
    snapshot = json.loads(DATA.read_text())
    publish(snapshot)
    published_badges = publish_trending_badges(snapshot)
    # Give each deployment a unique path so an older cached v1.json
    # cannot mask a new metrics timestamp. Keep v1.json for API clients.
    stamp = datetime.datetime.fromisoformat(snapshot["updated"]).strftime(
        "%Y%m%d%H%M%S"
    )
    DATA.with_name(f"snapshot-{stamp}.json").write_text(
        json.dumps({**snapshot, "badges": published_badges}, separators=(",", ":"))
    )
    rows = snapshot["repositories"]
    channel = ET.Element("channel")

    def field(node, key, text):
        ET.SubElement(node, key).text = text

    field(channel, "title", "MITNC Pulse")
    field(channel, "link", "https://mitncpulse.dev/")
    field(channel, "description", "Observed license changes on GitHub")
    events = []
    for r in rows:
        if not r["fork"]:
            events.extend((e, r["name"]) for e in r["events"])
        label, color = (
            ("verified", "#07835e")
            if r["license"] == "MITNC"
            else ("inactive", "#606977")
        )
        if r.get("stale"):
            label, color = "stale", "#9b6508"
        badge = Path(f"docs/badges/{r['id']}.svg")
        badge.parent.mkdir(exist_ok=True)
        badge.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="118" height="22" role="img" aria-label="MITNC {label}"><rect width="118" height="22" rx="4" fill="#202632"/><path fill="{color}" d="M55 0H114Q118 0 118 4V18Q118 22 114 22H55Z"/><g font-family="Verdana,sans-serif" font-size="11" fill="white" text-anchor="middle"><text x="28" y="15">MITNC</text><text x="86" y="15">{label}</text></g></svg>'
        )
    for e, name in sorted(events, key=lambda pair: pair[0]["seen"], reverse=True)[:100]:
        item = ET.SubElement(channel, "item")
        link = f"https://github.com/{name}/commit/{e['sha']}"
        field(item, "title", f"{name} · {e['type']} · {e['previous']} → {e['target']}")
        field(item, "link", link)
        field(item, "guid", link)
        field(
            item,
            "pubDate",
            email.utils.format_datetime(datetime.datetime.fromisoformat(e["seen"])),
        )
    rss = ET.Element("rss", version="2.0")
    rss.append(channel)
    ET.ElementTree(rss).write("docs/feed.xml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    build()
