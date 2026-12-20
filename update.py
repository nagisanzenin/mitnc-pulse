"""Refresh a bounded batch. Store only verified projects in the public API."""

import datetime
import json
from pathlib import Path

from discover import api, discover, valid
from verify import now, verify

DATA = Path("docs/api/v1.json")
STATE = Path("queue.json")


def save(data, queue):
    data["repositories"].sort(key=lambda r: r["id"])
    for path, obj in [(DATA, data), (STATE, queue)]:
        path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def refresh():
    data = json.loads(DATA.read_text())
    queue = json.loads(STATE.read_text())
    rows = {r["id"]: r for r in data["repositories"]}
    today = now()[:10]
    full = queue.get("sweep") != today
    found = discover(full)
    if found and full:
        queue["sweep"] = today
    if found:
        data["search"] = now()
    # Submissions go through GitHub's issue controls and the same verification path.
    submitted = []
    try:
        for issue in api(
            "repos/nagisanzenin/mitnc-pulse/issues?state=open&per_page=50"
        ):
            name = issue["title"].removeprefix("Submit: ").strip()
            if issue["title"].startswith("Submit: ") and valid(name):
                submitted.append(name)
    except RuntimeError:
        print("Issue search unavailable")
    cutoff = (
        (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=2))
        .date()
        .isoformat()
    )
    recent = {k: v for k, v in queue["recent"].items() if v >= cutoff}
    known = {r["name"] for r in rows.values()}
    pending = list(dict.fromkeys(queue["pending"] + list(found)))
    pending = [n for n in pending if valid(n) and n not in known and n not in recent]
    priority = [n for n in submitted if n not in known and n not in recent][:3]
    oldest = sorted(rows.values(), key=lambda r: r.get("attempted", r["checked"]))
    due = [
        r
        for r in oldest
        if r.get("attempted", r["checked"])
        < (
            datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=22)
        ).isoformat()[:19]
        + "Z"
    ]
    # Reserve capacity for new commits even during the historical backfill.
    fresh = [n for n in found if n not in known and n not in recent][:6]
    slots = min(24, max(10, (len(rows) + 87) // 88, 30 - len(pending) - len(priority)))
    batch = {r["name"]: r for r in due[:slots]}
    for name in priority + fresh + pending:
        if len(batch) >= 30:
            break
        batch[name] = None
    errors = 0
    attempted = set()
    for name, old in batch.items():
        attempted.add(name)
        try:
            row = verify(name, old)
            if row:
                rows[row["id"]] = row
            recent[name] = today
        except (RuntimeError, LookupError, ValueError) as exc:
            print("Deferred", name, type(exc).__name__)
            if old:
                old["stale"] = True
                old["attempted"] = now()
            errors += 1
            if errors >= 5:
                break
    queue.update(
        recent=recent,
        pending=[n for n in pending if n not in attempted]
        + [n for n in pending if n in attempted and n not in recent],
    )
    data.update(
        updated=now(),
        repositories=list(rows.values()),
        pending=len(queue["pending"]),
        errors=errors,
    )
    save(data, queue)


if __name__ == "__main__":
    refresh()
