"""Gather untrusted leads. Only the verifier can promote them."""

import json
import re
import subprocess
import time
import urllib.parse


CODE_SEARCH_COOLDOWN = 480
RATE_LIMIT_MARGIN = 5
# Independent size-sliced cursors keep neither 1.0 nor 1.1 behind GitHub's 1,000-result cap.
CODE_11_SLICES = (
    '"LicenseRef-MITNC-1.1" path:/ size:7911..7920',
    '"LicenseRef-MITNC-1.1" path:/ size:7921..7930',
    '"LicenseRef-MITNC-1.1" path:/ size:7931..7945',
    '"LicenseRef-MITNC-1.1" path:/ size:7946..8000',
    '"LicenseRef-MITNC-1.1" path:/ size:8001..8500',
    '"LicenseRef-MITNC-1.1" path:/ size:7800..7910',
)
CODE_11 = CODE_11_SLICES[0]
CODE_SLICES = (
    '"LicenseRef-MITNC-1.0" path:/ size:5165..5168',
    '"LicenseRef-MITNC-1.0" path:/ size:5169..5171',
    '"LicenseRef-MITNC-1.0" path:/ size:5172..5175',
    '"LicenseRef-MITNC-1.0" path:/ size:5176..5180',
    '"LicenseRef-MITNC-1.0" path:/ size:5181..5200',
    '"LicenseRef-MITNC-1.0" path:/ size:5201..5270',
    '"LicenseRef-MITNC-1.0" path:/ size:5000..5164',
    '"LicenseRef-MITNC-1.0" path:/ size:5271..5600',
)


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
    commit_limit = 10 if full else 2
    for page in range(1, commit_limit + 1):
        try:
            data = api(
                f"search/commits?q={urllib.parse.quote('MITNC')}&per_page=100&page={page}&sort=committer-date&order=desc"
            )
        except (RateLimited, RuntimeError, subprocess.TimeoutExpired, LookupError) as e:
            search_failures.append("commits")
            print("Search unavailable", "commits", e, flush=True)
            break
        for row in data["items"]:
            r = row["repository"]
            if not r["private"]:
                names[r["full_name"]] = r["id"]
        print("commits", page, len(names), flush=True)
        if len(data["items"]) < 100 or page == commit_limit:
            break
        time.sleep(2.5)

    until = float(backoff.get("code") or 0)
    if time.time() < until:
        search_skipped.append("code")
        print(
            "Search deferred",
            "code",
            "until",
            time.strftime("%H:%M:%S UTC", time.gmtime(until)),
            flush=True,
        )
        return names

    code_limit = 10 if full else 1
    new_version = state.get("next_code_version", "1.1") == "1.1"
    slice_idx = int(state.get("code_slice") or 0) % len(CODE_SLICES)
    code_page = max(1, min(10, int(state.get("code_page") or 1)))
    slice11 = int(state.get("code_slice_11") or 0) % len(CODE_11_SLICES)
    page11 = max(1, min(10, int(state.get("code_page_11") or 1)))
    seen_cursors = set()
    completed = True
    for step in range(code_limit):
        query, cursor = (
            (CODE_11_SLICES[slice11], page11)
            if new_version
            else (CODE_SLICES[slice_idx], code_page)
        )
        if (query, cursor) in seen_cursors:
            break
        seen_cursors.add((query, cursor))
        try:
            data = api(
                f"search/code?q={urllib.parse.quote(query)}&per_page=100&page={cursor}"
            )
        except RateLimited as e:
            delay = max(e.retry_after or 0, CODE_SEARCH_COOLDOWN)
            backoff["code"] = int(time.time() + delay + RATE_LIMIT_MARGIN)
            print("Search deferred", "code", e, flush=True)
            completed = False
            break
        except (RuntimeError, subprocess.TimeoutExpired, LookupError) as e:
            search_failures.append("code")
            print("Search unavailable", "code", e, flush=True)
            completed = False
            break
        for row in data["items"]:
            r = row["repository"]
            if not r["private"] and "/" not in row["path"]:
                names[r["full_name"]] = r["id"]
        print(
            "code",
            f"v1.1s{slice11}:p{cursor}" if new_version else f"s{slice_idx}:p{cursor}",
            len(names),
            flush=True,
        )
        total = data.get("total_count")
        exhausted = (
            not data["items"]
            or cursor >= 10
            or (total is not None and cursor * 100 >= total)
            or (total is None and len(data["items"]) < 100)
        )
        if new_version:
            if exhausted:
                slice11 = (slice11 + 1) % len(CODE_11_SLICES)
                page11 = 1
            else:
                page11 += 1
            state["code_slice_11"] = slice11
            state["code_page_11"] = page11
        elif exhausted:
            slice_idx = (slice_idx + 1) % len(CODE_SLICES)
            code_page = 1
        else:
            code_page += 1
        new_version = not new_version
        state["next_code_version"] = "1.1" if new_version else "1.0"
        state["code_slice"] = slice_idx
        state["code_page"] = code_page
        if step + 1 < code_limit:
            time.sleep(6.2)
    if completed:
        backoff["code"] = int(time.time() + CODE_SEARCH_COOLDOWN)
    return names
