"""Rolling star history. Only aggregate counts are stored, never user identities."""

import datetime
import subprocess
import time

from batch import fragment, query
from verify import now


def record(row, count, stamp):
    history = row.setdefault("starHistory", [[row["checked"], row["stars"]]])
    if stamp < row.get("starsChecked", history[-1][0]):
        return
    if history[-1][1] != count:
        history.append([stamp, count])
    cutoff = (
        datetime.datetime.fromisoformat(stamp) - datetime.timedelta(days=8)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Keep the last observation before the window as a baseline.
    while len(history) > 1 and history[1][0] <= cutoff:
        history.pop(0)
    row["starsChecked"] = stamp
    row["stars"] = count


def carry_history(row, old):
    if old:
        row["starHistory"] = old.get("starHistory", [[old["checked"], old["stars"]]])
    record(row, row["stars"], row["checked"])


def refresh_stars(rows, started):
    current = [r for r in rows if r["license"] == "MITNC" and not r["fork"]]
    # Prioritize popular projects, then rotate through the rest by sample age.
    oldest = sorted(current, key=lambda r: r.get("starsChecked", r["checked"]))
    popular = sorted(current, key=lambda r: -r["stars"])[:25]
    selected = {r["id"]: r for r in popular + oldest[:150]}
    targets = list(selected.values())[:150]
    for i in range(0, len(targets), 50):
        if time.monotonic() - started > 208:
            break
        group = targets[i : i + 50]
        try:
            data = query(
                [
                    fragment(j, r["name"], "databaseId stargazerCount isPrivate")
                    for j, r in enumerate(group)
                ]
            )
        except (ValueError, RuntimeError, subprocess.TimeoutExpired):
            print("::warning::Star refresh deferred. Keeping previous measurements.")
            return
        stamp = now()
        for j, r in enumerate(group):
            info = data.get(f"r{j}")
            if (
                info
                and info.get("databaseId") == r["id"]
                and info.get("isPrivate") is False
                and isinstance(info.get("stargazerCount"), int)
            ):
                record(r, info["stargazerCount"], stamp)
