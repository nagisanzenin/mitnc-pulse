"""Gather untrusted leads. Only the verifier can promote them."""

import json
import re
import subprocess
import time
import urllib.parse


class BudgetReached(Exception):
    """Pause on the next candidate, retaining the queue."""


rest_calls = 0
search_failures = []


def api(endpoint, *args):
    global rest_calls
    for attempt in range(3):
        if not endpoint.startswith("search/"):
            if rest_calls >= 55:
                raise BudgetReached
            rest_calls += 1
        p = subprocess.run(
            ["gh", "api", endpoint, *args], check=False, capture_output=True, timeout=25
        )
        if not p.returncode:
            return json.loads(p.stdout)
        if b"404" in p.stderr or b"409" in p.stderr or b"451" in p.stderr:
            raise LookupError(endpoint)
        if b"403" in p.stderr and b"rate limit" not in p.stderr.lower():
            raise RuntimeError(p.stderr.decode()[:160])
        if attempt == 2:
            raise RuntimeError(p.stderr.decode()[:160])
        time.sleep(10 * (attempt + 1))


def valid(name):
    return re.fullmatch(
        r"[a-zA-Z0-9-]{1,39}/[a-zA-Z0-9_.-]{1,100}", name
    ) and name.split("/")[1] not in (".", "..")


def discover(full=False):
    search_failures.clear()
    names = {}
    for kind, query, limit in [
        ("commits", "MITNC", 10 if full else 2),
        ("code", '"MITNC-1.0" path:/', 10 if full else 1),
    ]:
        for page in range(1, limit + 1):
            extra = "&sort=committer-date&order=desc" if kind == "commits" else ""
            try:
                data = api(
                    f"search/{kind}?q={urllib.parse.quote(query)}&per_page=100&page={page}{extra}"
                )
            except (RuntimeError, subprocess.TimeoutExpired, LookupError) as e:
                search_failures.append(kind)
                print("Search unavailable", kind, e, flush=True)
                break
            for row in data["items"]:
                r = row["repository"]
                if not r["private"] and (kind == "commits" or "/" not in row["path"]):
                    names[r["full_name"]] = r["id"]
            print(kind, page, len(names), flush=True)
            if len(data["items"]) < 100 or page == limit:
                break
            time.sleep(6.2 if kind == "code" else 2.1)
    return names
