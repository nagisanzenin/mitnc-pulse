"""Reply to and close repository submission issues after a successful scan."""

import json
import subprocess
from pathlib import Path

from badges import PERIODS, SLOT_ORDER, current_ranks, merge_achievements, slot_kind
from discover import valid


REPO = "nagisanzenin/mitnc-pulse"
SITE = "https://mitncpulse.dev/"
DATA = Path(__file__).resolve().parent / "docs/api/v1.json"
QUEUE = Path(__file__).resolve().parent / "queue.json"
BADGE_LABELS = {
    "daily": "Daily trending",
    "weekly": "Weekly trending",
    "monthly": "Monthly trending",
    "yearly": "Yearly trending",
    "rankings": "Top starred",
}


def name_from_title(title):
    if not title.startswith("Submit: "):
        return None
    name = title.removeprefix("Submit: ").strip()
    return name if valid(name) else None


def featured_achievement(row, fresh_ranks=None):
    if (
        not row
        or row.get("id") is None
        or row.get("fork")
        or row.get("license") != "MITNC"
    ):
        return None
    fresh = fresh_ranks.get(row["id"]) if fresh_ranks else None
    slots = merge_achievements(row.get("achievements"), fresh)
    for slot in SLOT_ORDER:
        if slot in slots and slot_kind(slot) in PERIODS:
            return slot, slots[slot]
    return None


def _badge_section(name, row, achievement=None):
    if not row or row.get("id") is None:
        return ""
    repo_id = row["id"]
    repo_url = f"{SITE}#repo/{name}"
    status_svg = f"{SITE}badges/{repo_id}.svg"
    parts = [
        "\n\n### README badge\n\n"
        "```markdown\n"
        f"[![MITNC Pulse]({status_svg})]({repo_url})\n"
        "```"
    ]
    if achievement:
        slot, entry = achievement
        kind = slot_kind(slot)
        scope = entry.get("language") if slot.endswith("-lang") else "All languages"
        label = f"{BADGE_LABELS[kind]} · {scope} (#{entry['rank']})"
        light_svg = f"{SITE}badges/trending/{repo_id}/{slot}.svg"
        dark_svg = f"{SITE}badges/trending/{repo_id}/{slot}-dark.svg"
        parts.append(
            f"\n\n**Achievement badge** ({label} — updates automatically if you climb higher):\n\n"
            "```html\n"
            f'<a href="{repo_url}" target="_blank" rel="noopener noreferrer">\n'
            "  <picture>\n"
            f'    <source media="(prefers-color-scheme: dark)" srcset="{dark_svg}"/>\n'
            f'    <img src="{light_svg}" alt="{name} | MITNC Pulse" width="250" height="55"/>\n'
            "  </picture>\n"
            "</a>\n"
            "```"
        )
    return "".join(parts)


def comment_for(outcome, name, row=None, achievement=None):
    if outcome == "verified":
        last = (row.get("events") or [{}])[-1]
        sha = last.get("sha", "")
        evidence = (
            f"\n- Evidence: [{last.get('type', 'MITNC')}]"
            f"(https://github.com/{name}/commit/{sha})"
            if sha
            else ""
        )
        badges = _badge_section(name, row, achievement)
        return (
            "✅ **Verified — added to Pulse.**\n\n"
            f"[{name}](https://github.com/{name}) is recorded as using MITNC-{row.get('version', '1.0')}."
            f"{evidence}{badges}\n\n"
            f"[Pulse entry]({SITE}#repo/{name}) · "
            f"[Get badges]({SITE}#badges?repo={name}) · "
            f"[Verification method]({SITE}#data)\n\n"
            "Closing this issue. Thanks for the submission!"
        )
    return (
        f"We checked `{name}` but could not verify MITNC-1.0 or MITNC-1.1 "
        "in a supported root LICENSE, LICENCE or COPYING file, so it was not "
        f"added to Pulse. See the [verification method]({SITE}#data).\n\n"
        "If the repository adopts MITNC later, please open a new issue."
    )


def plan(issues, data, queue):
    rows = {row["name"]: row for row in data.get("repositories", [])}
    recent = queue.get("recent", {})
    fresh_ranks = current_ranks(data) if data.get("updated") else {}
    actions = []
    for issue in issues:
        if "pull_request" in issue:
            continue
        name = name_from_title(issue.get("title", ""))
        if not name:
            continue
        row = rows.get(name)
        checked_at = recent.get(name, "")
        created_at = issue.get("created_at", "")
        if row and row.get("license") == "MITNC":
            outcome, reason = "verified", "completed"
            achievement = featured_achievement(row, fresh_ranks)
        elif checked_at and (not created_at or checked_at >= created_at):
            outcome, reason = "not-verified", "not planned"
            achievement = None
        else:
            continue
        actions.append(
            {
                "number": issue["number"],
                "name": name,
                "outcome": outcome,
                "reason": reason,
                "comment": comment_for(outcome, name, row, achievement),
            }
        )
    return actions


def main():
    data = json.loads(DATA.read_text())
    queue = json.loads(QUEUE.read_text())
    out = subprocess.run(
        ["gh", "api", f"repos/{REPO}/issues?state=open&per_page=50"],
        check=True,
        capture_output=True,
        text=True,
    )
    actions = plan(json.loads(out.stdout), data, queue)
    for action in actions:
        subprocess.run(
            [
                "gh",
                "issue",
                "close",
                str(action["number"]),
                "--repo",
                REPO,
                "--comment",
                action["comment"],
                "--reason",
                action["reason"],
            ],
            check=True,
        )
        print(f"#{action['number']} {action['name']}: {action['outcome']} -> closed")
    print(f"Handled {len(actions)} submission issue(s).")


if __name__ == "__main__":
    main()
