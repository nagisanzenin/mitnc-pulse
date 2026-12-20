"""Gather untrusted leads. Only the verifier can promote them."""

import json
import re
import subprocess
import time
import urllib.parse


CODE_SEARCH_COOLDOWN = 480
RATE_LIMIT_MARGIN = 5


class BudgetReached(Exception):
    """Pause on the next candidate, retaining the queue."""


class RateLimited(RuntimeError):
    """GitHub asked us to wait before retrying an API request."""

    def __init__(self, message, retry_after):
        super().__init__(message)
        self.retry_after = retry_after


def retry_after(stderr):
    text = stderr.decode("utf-8", "replace")
    match = re.search(r"try again in ([0-9]+(?:\.[0-9]+)?)s", text)
    return float(match.group(1)) if match else None


rest_calls = 0
search_failures = []
search_skipped = []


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
        if b"429" in p.stderr:
            raise RateLimited(p.stderr.decode()[:160], retry_after(p.stderr))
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


def discover(full=False, state=None):
    search_failures.clear()
    search_skipped.clear()
    state = state if state is not None else {}
    backoff = state.setdefault("search_backoff", {})
    names = {}
    for kind, query, limit in [
        ("commits", "MITNC", 10 if full else 2),
        ("code", '"MITNC-1.0" path:/', 10 if full else 1),
    ]:
        if kind == "code":
            until = float(backoff.get("code") or 0)
            if time.time() < until:
                search_skipped.append(kind)
                print(
                    "Search deferred",
                    kind,
                    "until",
                    time.strftime("%H:%M:%S UTC", time.gmtime(until)),
                    flush=True,
                )
                continue
        completed = True
        for page in range(1, limit + 1):
            extra = "&sort=committer-date&order=desc" if kind == "commits" else ""
            try:
                data = api(
                    f"search/{kind}?q={urllib.parse.quote(query)}&per_page=100&page={page}{extra}"
                )
            except RateLimited as e:
                if kind == "code":
                    delay = (
                        e.retry_after
                        if e.retry_after is not None
                        else CODE_SEARCH_COOLDOWN
                    )
                    backoff["code"] = int(time.time() + delay + RATE_LIMIT_MARGIN)
                    print("Search deferred", kind, e, flush=True)
                else:
                    search_failures.append(kind)
                    print("Search unavailable", kind, e, flush=True)
                completed = False
                break
            except (RuntimeError, subprocess.TimeoutExpired, LookupError) as e:
                search_failures.append(kind)
                print("Search unavailable", kind, e, flush=True)
                completed = False
                break
            for row in data["items"]:
                r = row["repository"]
                if not r["private"] and (kind == "commits" or "/" not in row["path"]):
                    names[r["full_name"]] = r["id"]
            print(kind, page, len(names), flush=True)
            if len(data["items"]) < 100 or page == limit:
                break
            time.sleep(6.2 if kind == "code" else 2.1)
        if kind == "code" and completed:
            backoff["code"] = int(time.time() + CODE_SEARCH_COOLDOWN)
    return names
