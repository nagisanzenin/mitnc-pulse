"""Prefetch GitHub evidence in small GraphQL batches for the REST verifier."""

import base64
import json
import subprocess

from verify import ROOT

FIELDS = """
databaseId nameWithOwner isPrivate isFork stargazerCount
owner{... on User{databaseId} ... on Organization{databaseId}}
primaryLanguage{name}
defaultBranchRef {target{...on Commit{
  oid tree {entries{name type oid size}}
  history(first:1,path:"LICENSE"){nodes{
    oid committedDate parents(first:1){nodes{oid tree {entries{name type oid size}}}}
  }}
}}}
"""


def query(parts):
    # All arguments are serialized values, never interpolated GraphQL syntax.
    body = "query {rateLimit {cost remaining} " + " ".join(parts) + "}"
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps({"query": body}),
        text=True,
        check=False,
        capture_output=True,
        timeout=32,
    )
    data = json.loads(result.stdout or "{}").get("data")
    if not data or not data.get("rateLimit"):
        raise RuntimeError("GraphQL unavailable")
    if data["rateLimit"]["remaining"] < 30:
        raise RuntimeError("GraphQL reserve reached")
    return data


def fragment(alias, repo, fields):
    owner, name = repo.split("/")
    return f"r{alias}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{{fields}}}"


def evidence(repo, info, cache, blobs):
    """Cache only complete fields. Missing responses fall back to REST."""
    if not info or info["isPrivate"] or not info["defaultBranchRef"]:
        return
    root = "repos/" + repo
    head = info["defaultBranchRef"]["target"]
    if info["databaseId"] and info["owner"]["databaseId"]:
        cache[root] = {
            "full_name": info["nameWithOwner"],
            "id": info["databaseId"],
            "owner": {"id": info["owner"]["databaseId"]},
            "language": (info["primaryLanguage"] or {}).get("name"),
            "private": False,
            "fork": info["isFork"],
            "stargazers_count": info["stargazerCount"],
        }

    def store_tree(node, ref):
        entries = node["tree"]["entries"]
        if entries is None or len(entries) >= 1000:
            return
        files = [
            {"type": "blob", "path": e["name"], "sha": e["oid"], "size": e["size"]}
            for e in entries
            if e["type"] == "blob" and ROOT.fullmatch(e["name"])
        ]
        cache[root + "/git/trees/" + ref] = {
            "sha": node["oid"],
            "tree": files,
            "truncated": False,
        }
        if 1 <= len(files) <= 4:
            for f in files:
                if f["size"] <= 150000:
                    blobs.setdefault(f["sha"], repo)

    store_tree(head, "HEAD")
    for change in head["history"]["nodes"]:
        parents = change["parents"]["nodes"]
        for parent in parents:
            store_tree(parent, parent["oid"])
        cache[f"{root}/commits?sha={head['oid']}&path=LICENSE&per_page=12"] = [
            {
                "sha": change["oid"],
                "commit": {"committer": {"date": change["committedDate"]}},
                "parents": [{"sha": p["oid"]} for p in parents],
            }
        ]


def prefetch(names, contents):
    cache, blobs = {}, {}
    data = query([fragment(i, n, FIELDS) for i, n in enumerate(names)])
    for i, name in enumerate(names):
        info = data.get(f"r{i}")
        try:
            evidence(name, info, cache, blobs)
        except (TypeError, KeyError):
            # Do not interpret a partial GraphQL response as a missing license.
            cache = {
                k: v
                for k, v in cache.items()
                if not k.startswith("repos/" + name + "/")
            }
    missing = [oid for oid in blobs if oid not in contents]
    if missing:
        data = query(
            [
                fragment(
                    i,
                    blobs[oid],
                    f"object(oid:{json.dumps(oid)}){{... on Blob{{oid text isTruncated byteSize}}}}",
                )
                for i, oid in enumerate(missing)
            ]
        )
        for i, oid in enumerate(missing):
            obj = (data.get(f"r{i}") or {}).get("object")
            if (
                obj
                and obj.get("oid") == oid
                and not obj["isTruncated"]
                and obj["text"] is not None
            ):
                raw = obj["text"].encode()
                if len(raw) == obj["byteSize"]:
                    contents[oid] = {"content": base64.b64encode(raw).decode()}
    for repo in names:
        for oid in blobs:
            if oid in contents:
                cache[f"repos/{repo}/git/blobs/{oid}"] = contents[oid]
    return cache
