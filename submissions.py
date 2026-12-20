"""Reply to and close repository submission issues after a successful scan."""

import json
import subprocess
from pathlib import Path

from discover import valid


REPO = "nagisanzenin/mitnc-pulse"
SITE = "https://nagisanzenin.github.io/mitnc-pulse/"
DATA = Path(__file__).resolve().parent / "docs/api/v1.json"
QUEUE = Path(__file__).resolve().parent / "queue.json"


def name_from_title(title):
    if not title.startswith("Submit: "):
        return None
    name = title.removeprefix("Submit: ").strip()
    return name if valid(name) else None


def comment_for(outcome, name, row=None):
    if outcome == "verified":
        last = (row.get("events") or [{}])[-1]
        sha = last.get("sha", "")
        evidence = (
            f"\n- Evidence: [{last.get('type', 'MITNC')}]"
            f"(https://github.com/{name}/commit/{sha})"
            if sha
            else ""
        )
        return (
            "✅ **Verified — added to Pulse.**\n\n"
            f"[{name}](https://github.com/{name}) is recorded as using MITNC-1.0."
            f"{evidence}\n\n"
            f"[Pulse entry]({SITE}#repo/{name}) · "
            f"[Verification method]({SITE}#data)\n\n"
            "Closing this issue. Thanks for the submission!"
        )
    return (
        f"We checked `{name}` but could not verify the pinned MITNC-1.0 license "
        "in a supported root LICENSE, LICENCE or COPYING file, so it was not "
        f"added to Pulse. See the [verification method]({SITE}#data).\n\n"
        "If the repository adopts MITNC later, please open a new issue."
    )


def plan(issues, data, queue):
    rows = {row["name"]: row for row in data.get("repositories", [])}
    recent = queue.get("recent", {})
    actions = []
    for issue in issues:
        if "pull_request" in issue:
            continue
        name = name_from_title(issue.get("title", ""))
        if not name:
            continue
        row = rows.get(name)
        if row and row.get("license") == "MITNC":
            outcome, reason = "verified", "completed"
        elif name in recent:
            outcome, reason = "not-verified", "not planned"
        else:
            continue
        actions.append(
            {
                "number": issue["number"],
                "name": name,
                "outcome": outcome,
                "reason": reason,
                "comment": comment_for(outcome, name, row),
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
