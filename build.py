"""Build RSS and static SVG badges from the same public snapshot."""

import datetime
import email.utils
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from badges import publish_trending_badges, render_license_badge
from metrics import publish
from update import DATA
from verify import VERSIONS, current_version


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
    license_cache = {
        (status, theme, version): render_license_badge(
            status, theme=theme, version=version
        )
        for version in (None, *VERSIONS)
        for status in ("verified", "stale", "inactive")
        for theme in ("dark", "light")
    }
    badge_dir = Path("docs/badges")
    badge_dir.mkdir(exist_ok=True)
    for r in rows:
        if not r["fork"]:
            events.extend((e, r["name"]) for e in r["events"])
        label = "verified" if r["license"] == "MITNC" else "inactive"
        if r.get("stale"):
            label = "stale"
        (badge_dir / f"{r['id']}.svg").write_text(
            license_cache[(label, "dark", current_version(r))]
        )
        (badge_dir / f"{r['id']}-light.svg").write_text(
            license_cache[(label, "light", current_version(r))]
        )
    for e, name in sorted(events, key=lambda pair: pair[0]["seen"], reverse=True)[:100]:
        item = ET.SubElement(channel, "item")
        link = f"https://github.com/{name}/commit/{e['sha']}"
        previous = (
            f"MITNC-{e['previousVersion']}"
            if e.get("previousVersion")
            else e["previous"]
        )
        target = f"MITNC-{e['version']}" if e.get("version") else e["target"]
        field(item, "title", f"{name} · {e['type']} · {previous} → {target}")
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
