"""Classify root license files without executing repository code."""

import base64
import datetime
import hashlib
import re

from discover import api as rest
from discover import valid

CACHE = {}


def api(path):
    if path in CACHE:
        return CACHE[path]
    return rest(path)


REFERENCE = "bc8d0643b011cede4a1d27c413a438071597829b7492bf761d0a4c99ba44c8e9"
# the-shop/mitnc v1.1, commit 8dea197056e82416279401cd7223d6ff8ad0f198
REFERENCE_11 = "5161ef4cde7a013c601238faf822eada12c1dc8276441cb0122e58f1fac119bb"
VERSIONS = ("1.0", "1.1")
VERSION_EVENTS = ("Upgraded", "Downgraded")
ROOT = re.compile(r"(?:licen[cs]e|copying)(?:\.(?:md|txt|rst))?", re.IGNORECASE)
_COPYRIGHT_LINE = (
    r"[ \t]*(?:Copyright|COPYRIGHT)[ \t]+(?:(?:\([cC]\)|©)[ \t]*[^\n]+|\d[^\n]+)"
)
COPYRIGHT_BLOCK = re.compile(
    rf"^{_COPYRIGHT_LINE}(?:\r?\n(?:[ \t]*\r?\n)*{_COPYRIGHT_LINE})*$",
    re.MULTILINE,
)


def now():
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


PRIOR_HEADINGS = (
    ("gnu affero general public license version 3", "AGPL-3.0"),
    ("gnu lesser general public license version 3", "LGPL-3.0"),
    ("gnu lesser general public license version 2.1", "LGPL-2.1"),
    ("gnu library general public license version 2", "LGPL-2.0"),
    ("mozilla public license version 2.0", "MPL-2.0"),
    ("mozilla public license version 1.1", "MPL-1.1"),
    ("do what the fuck you want to public license version 2", "WTFPL"),
    ("creative commons legal code cc0 1.0 universal", "CC0-1.0"),
    ("cc0 1.0 universal", "CC0-1.0"),
    ("polyform noncommercial license 1.0.0", "PolyForm-Noncommercial-1.0.0"),
)


def identify(text):
    label = identify_versioned(text)
    return "MITNC" if label in VERSIONS else label


def identify_versioned(text):
    cleaned = text.lstrip("\ufeff")
    normal = " ".join(COPYRIGHT_BLOCK.sub("", cleaned, count=1).split())
    digest = hashlib.sha256(normal.encode()).hexdigest()
    if digest == REFERENCE:
        return "1.0"
    if digest == REFERENCE_11:
        return "1.1"
    if re.search(r"MITNC|NO CLAUDE", text, re.IGNORECASE):
        return "Variant"
    # Match distinctive headings at the start. An embedded license name in
    # a notice or exception is weak evidence for a project's previous terms.
    title = normal.lstrip("# ").casefold()
    for heading, label in PRIOR_HEADINGS:
        if title.startswith(heading) and (
            len(title) == len(heading) or title[len(heading)] in " ,:("
        ):
            return label
    cc = re.match(
        r"(?:creative commons )?attribution(-noncommercial)?(-sharealike|-noderivatives)? 4\.0 international\b",
        title,
    )
    if cc:
        nc = "-NC" if cc[1] else ""
        suffix = {None: "", "-sharealike": "-SA", "-noderivatives": "-ND"}[cc[2]]
        return f"CC-BY{nc}{suffix}-4.0"
    if title.startswith(
        "this is free and unencumbered software released into the public domain."
    ):
        return "Unlicense"
    # ISC and 0BSD share the grant. Only ISC requires keeping the notice.
    grant = re.match(
        r"(?:isc license(?: \(isc\))? |bsd zero clause license )?"
        r"permission to use, copy, modify, and(?:/or)? distribute "
        r"this software for any purpose with or without fee is hereby granted",
        title,
    )
    if grant:
        terms = title[grant.end() :].lstrip(", ")
        if (
            terms.startswith("provided that ")
            and "permission notice appear in all copies" in terms
        ):
            return "ISC"
        if terms.startswith(
            '. the software is provided "as is" and the author disclaims'
        ):
            return "0BSD"
    if (
        "Permission is hereby granted, free of charge" in normal
        and "THE SOFTWARE IS PROVIDED" in normal
        and "restriction" in normal
    ):
        return "MIT"
    if "Apache License Version 2.0" in normal:
        return "Apache-2.0"
    if "GNU GENERAL PUBLIC LICENSE Version 3" in normal:
        return "GPL-3.0"
    if "GNU GENERAL PUBLIC LICENSE Version 2" in normal:
        return "GPL-2.0"
    if "Redistribution and use in source and binary forms" in normal:
        return "BSD family"
    return "Other"


def classify(before, root=False):
    if root:
        return "Born"
    if before == "None":
        return "Added"
    if before in ("Other", "Variant", "Multiple"):
        return "Unknown"
    return "Migrated"


def tree(repo, ref):
    t = api(f"repos/{repo}/git/trees/{ref}")
    if t["truncated"]:
        raise ValueError("truncated tree")
    return t["sha"], [
        f for f in t["tree"] if ROOT.fullmatch(f["path"]) and f["type"] == "blob"
    ]


def primary_file(files):
    if not files:
        return None
    return min(
        files,
        key=lambda f: (f["path"].lower() != "license", len(f["path"]), f["path"]),
    )["path"]


def read(repo, files, *, versioned=False):
    if not files:
        return "None"
    if len(files) > 4:
        return "Multiple"
    labels = []
    for f in files:
        if f["size"] > 150000:
            return "Multiple" if len(files) > 1 else "Other"
        b = api(f"repos/{repo}/git/blobs/{f['sha']}")
        labels.append(
            identify_versioned(base64.b64decode(b["content"]).decode("utf8", "replace"))
        )
    if len(files) > 1 and (labels[0] not in VERSIONS or len(set(labels)) != 1):
        return "Multiple"
    return labels[0] if versioned or labels[0] not in VERSIONS else "MITNC"


def current_version(row):
    # The legacy snapshot contains only verified 1.0 matches.
    return row.get("version", "1.0") if row["license"] == "MITNC" else None


def inspect_files(repo, files):
    label = read(repo, files, versioned=True)
    if label in VERSIONS:
        return "MITNC", label
    return label, "1.0" if label == "MITNC" else None


def verify(repo, old=None):
    if not valid(repo):
        raise ValueError("invalid repo")
    head, files = tree(repo, "HEAD")
    current, version = inspect_files(repo, files)
    if current != "MITNC" and not old:
        return None
    meta = api("repos/" + repo)
    if meta["private"]:
        raise ValueError("private")
    if old and old["id"] != meta["id"]:
        raise ValueError("identity changed")
    row = {
        "id": meta["id"],
        "name": meta["full_name"],
        "owner": meta["owner"]["id"],
        "stars": meta["stargazers_count"],
        "language": meta["language"] or "Other",
        "fork": meta["fork"],
        "checked": now(),
        "head": head,
        "license": current,
        "path": primary_file(files),
        "events": list(old["events"]) if old else [],
    }
    if version:
        row["version"] = version
    old_version = current_version(old) if old else None
    if old and old["license"] == current and old_version == version:
        return row
    if not version and not old_version:
        return row

    path = row["path"] if version else old["path"]
    paths = [path] + (
        [f["path"] for f in files if f["path"] != path] if version else []
    )
    for candidate in paths:
        key = f"repos/{repo}/commits?sha={head}&path={candidate}&per_page=12"
        history = api(key)
        changes = []
        target, target_version = current, version
        for c in history:
            parents = c["parents"]
            before, prior = (
                inspect_files(repo, tree(repo, parents[0]["sha"])[1])
                if parents
                else ("None", None)
            )
            if not target_version and not prior:
                break
            if target_version != prior:
                if prior and target_version:
                    kind = "Upgraded" if target_version > prior else "Downgraded"
                else:
                    kind = classify(before, not parents) if target_version else "Left"
                event = {
                    "type": kind,
                    "sha": c["sha"],
                    "date": c["commit"]["committer"]["date"],
                    "previous": before,
                    "target": target,
                    "seen": now(),
                    "path": candidate,
                }
                if target_version:
                    event["version"] = target_version
                if prior:
                    event["previousVersion"] = prior
                changes.append(event)

                # The 1.0-only verifier mistook some upgrades for exits.
                # Replace only the same commit after verifying both versions.
                last = row["events"][-1] if row["events"] else None
                if (
                    last
                    and last["sha"] == event["sha"]
                    and last["type"] == "Left"
                    and last["target"] == "Variant"
                    and prior
                    and target_version
                ):
                    event["seen"] = last["seen"]
                    row["events"].pop()
                    old_version = prior

                # First discovery may be several versions after adoption.
                # Continue back to the original transition, not the upgrade.
                if not prior or not target_version or prior == old_version:
                    known = {e["sha"] for e in row["events"]}
                    row["events"].extend(
                        e for e in reversed(changes) if e["sha"] not in known
                    )
                    return row
                target, target_version = before, prior
            if key in CACHE:
                CACHE.pop(key)
                history.extend(api(key)[1:])
    # Rewritten history (e.g. force-push) can erase the MITNC commit from HEAD's ancestry.
    # Record departure at HEAD once the current tree is verified non-MITNC.
    if old and old_version and not version and path and ROOT.fullmatch(path):
        known = {e["sha"] for e in row["events"]}
        if head not in known:
            stamp = now()
            row["events"].append(
                {
                    "type": "Left",
                    "sha": head,
                    "date": stamp,
                    "previous": "MITNC",
                    "previousVersion": old_version,
                    "target": current,
                    "seen": stamp,
                    "path": path,
                }
            )
            return row
    raise ValueError("history inconclusive")
