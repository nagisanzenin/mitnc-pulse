"""Refresh a bounded batch. Store only verified projects in the public API."""

import datetime
import json
import os
import subprocess
import time
from pathlib import Path

import discover as source
from badges import carry_achievements, record_achievements
from batch import prefetch
from discover import api, discover, valid
from stars import carry_history, refresh_stars
from verify import CACHE, now, verify

DATA = Path("docs/api/v1.json")
STATE = Path("queue.json")


def save(data, queue):
    data["repositories"].sort(key=lambda r: r["id"])
    for path, obj in [(DATA, data), (STATE, queue)]:
        path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


LIMIT = 160
GROUP = 8


def spread(items, limit):
    """Interleave due rechecks across owners so one bulk account cannot hog a batch."""
    by_owner = {}
    for row in items:
        by_owner.setdefault(row.get("owner", row["name"].split("/")[0]), []).append(row)
    picked = []
    while by_owner and len(picked) < limit:
        for owner in list(by_owner):
            picked.append(by_owner[owner].pop(0))
            if not by_owner[owner]:
                del by_owner[owner]
            if len(picked) >= limit:
                break
    return picked


def refresh():
    started = time.monotonic()
    source.rest_calls = 0
    CACHE.clear()
    data = json.loads(DATA.read_text())
    queue = json.loads(STATE.read_text())
    rows = {r["id"]: r for r in data["repositories"]}
    today = now()[:10]
    full = queue.get("sweep") != today
    found = discover(full, queue)
    if len(source.search_failures) == 2:
        raise RuntimeError("Both discovery searches failed")
    if found and full and not source.search_failures and not source.search_skipped:
        queue["sweep"] = today
    if found:
        data["search"] = now()
    # Submissions go through GitHub's issue controls and the same verification path.
    submitted = {}
    try:
        for issue in api(
            "repos/nagisanzenin/mitnc-pulse/issues?state=open&per_page=50"
        ):
            if "pull_request" in issue:
                continue
            name = issue["title"].removeprefix("Submit: ").strip()
            if issue["title"].startswith("Submit: ") and valid(name):
                created = issue.get("created_at", "")
                if name not in submitted or created > submitted[name]:
                    submitted[name] = created
    except (RuntimeError, LookupError, subprocess.TimeoutExpired):
        source.search_failures.append("issues")
        print("Issue search unavailable")
    cutoff = (
        (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=2))
        .date()
        .isoformat()
    )
    recent = {k: v for k, v in queue["recent"].items() if v[:10] >= cutoff}
    known = {r["name"] for r in rows.values()}
    pending = list(dict.fromkeys(queue["pending"] + list(found)))
    pending = [n for n in pending if valid(n) and n not in known and n not in recent]
    # Re-check submitted repos whenever a newer issue opens after the cached check.
    priority = [
        n
        for n, created in submitted.items()
        if n not in known and (n not in recent or (created and created > recent[n]))
    ][:6]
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
    fresh = [n for n in found if n not in known and n not in recent][:20]
    slots = min(
        72, max(16, (len(rows) + 239) // 240, LIMIT - len(pending) - len(priority))
    )
    batch = {r["name"]: r for r in spread(due, slots)}
    for name in priority + fresh + pending:
        if len(batch) >= LIMIT:
            break
        batch[name] = None
    errors = 0
    transient = 0
    attempted = set()
    names = list(batch)
    contents = {}
    fallback = False
    for i, (name, old) in enumerate(batch.items()):
        if time.monotonic() - started > 205 or source.rest_calls >= 55:
            break
        if i % GROUP == 0:
            CACHE.clear()
            if not fallback:
                try:
                    CACHE.update(prefetch(names[i : i + GROUP], contents))
                except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                    print("GraphQL fallback", type(exc).__name__)
                    fallback = True
        attempted.add(name)
        try:
            row = verify(name, old)
            if row:
                previous = rows.get(row["id"])
                carry_history(row, previous)
                carry_achievements(row, previous)
                rows[row["id"]] = row
            recent[name] = now()
        except source.BudgetReached:
            attempted.discard(name)
            break
        except (LookupError, ValueError) as exc:
            print("Deferred", name, type(exc).__name__)
            if old:
                old["stale"] = True
                old["attempted"] = now()
            errors += 1
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            print("Deferred", name, type(exc).__name__)
            if old:
                old["stale"] = True
                old["attempted"] = now()
            errors += 1
            transient += 1
            if transient >= 12:
                break
    CACHE.clear()
    if batch and attempted and len(attempted) == transient:
        raise RuntimeError("No repository checks succeeded")
    warnings = source.search_failures.copy()
    if fallback:
        warnings.append("GraphQL fallback")
    if transient >= 5 or errors >= 12:
        warnings.append("multiple deferred checks")
    if not fallback:
        refresh_stars(rows.values(), started)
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
        processed=len(attempted),
        warnings=warnings,
    )
    record_achievements(data)
    save(data, queue)
    summary = f"Checked {len(attempted)} repositories, {errors} deferred, {len(queue['pending'])} queued, {source.rest_calls} core REST calls."
    print(summary)
    if warnings:
        print("::warning::" + ", ".join(warnings))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(summary, file=out)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print(f"degraded={str(bool(warnings)).lower()}", file=out)


if __name__ == "__main__":
    refresh()
