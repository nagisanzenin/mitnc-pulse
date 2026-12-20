import json
import unittest
from unittest.mock import patch

from update import DATA
from verify import ROOT, classify, identify, valid, verify

# Git repositories can use 40- or 64-character object IDs.
COMMIT_ID = r"^[0-9a-f]{40}(?:[0-9a-f]{24})?\Z"


class Tests(unittest.TestCase):
    def test_commit_id_formats(self):
        for length in (40, 64):
            self.assertRegex("a" * length, COMMIT_ID)
        for invalid in (
            "a" * 39,
            "a" * 41,
            "a" * 63,
            "a" * 65,
            "z" * 64,
            "a" * 40 + "\n",
        ):
            self.assertNotRegex(invalid, COMMIT_ID)

    def test_names(self):
        self.assertTrue(valid("a/b.c"))
        for n in ["../a", "owner/..", "foo/b?ref=123", "x/y/z", "x/a\n", "foo/--\nbar"]:
            self.assertFalse(valid(n))

    def test_root(self):
        for name in ["LICENSE.md", "Licence", "copying.txt"]:
            self.assertTrue(ROOT.fullmatch(name))
        for name in ["vendor/LICENSE", "README.md", "LICENSE-MIT"]:
            self.assertFalse(ROOT.fullmatch(name))

    def test_mention(self):
        self.assertNotEqual(identify("MITNC-1.0"), "MITNC")
        self.assertNotEqual(
            identify("MIT + NO CLAUDE License (MITNC-1.0)\nModified terms"), "MITNC"
        )

    def test_types(self):
        self.assertEqual(classify("None", True), "Born")
        self.assertEqual(classify("None"), "Added")
        self.assertEqual(classify("MIT"), "Migrated")
        self.assertEqual(classify("Multiple"), "Unknown")

    def test_snapshot(self):
        rows = json.loads(DATA.read_text())["repositories"]
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        for row in rows:
            self.assertTrue(valid(row["name"]))
            self.assertEqual(len(row["events"]), len({e["sha"] for e in row["events"]}))
            self.assertEqual(
                row["license"] == "MITNC", row["events"][-1]["type"] != "Left"
            )
            for e in row["events"]:
                self.assertRegex(e["sha"], COMMIT_ID)
                self.assertTrue(ROOT.fullmatch(e["path"]))

    @patch("verify.api")
    @patch("verify.tree")
    @patch("verify.read")
    def test_replay_removal_and_return(self, read, tree, api):
        repo = "org/project"
        meta = {
            "private": False,
            "id": 1,
            "full_name": repo,
            "owner": {"id": 2},
            "stargazers_count": 0,
            "language": None,
            "fork": True,
        }

        def change(current, prior, sha, old=None):
            files = [] if current == "None" else [{"path": "LICENSE"}]
            tree.return_value = ("abc", files)
            read.side_effect = [current, prior]
            api.side_effect = [
                meta,
                [
                    {
                        "sha": sha,
                        "parents": [{"sha": "old"}],
                        "commit": {"committer": {"date": "2026-12-20T00:00:00Z"}},
                    }
                ],
            ]
            return verify(repo, old)

        first = change("MITNC", "MIT", "a")
        self.assertTrue(first["fork"])
        same = change("MITNC", "MIT", "a", first)
        removed = change("None", "MITNC", "b", same)
        restored = change("MITNC", "None", "c", removed)
        self.assertEqual(
            [e["type"] for e in restored["events"]], ["Migrated", "Left", "Added"]
        )

    def test_refresh_checkpoint(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import update

        with TemporaryDirectory() as folder:
            data = Path(folder) / "data.json"
            queue = Path(folder) / "queue.json"
            row = json.loads(DATA.read_text())["repositories"][0]
            row.pop("attempted", None)
            row["checked"] = "2020-01-01T00:00:00Z"
            data.write_text(json.dumps({"repositories": [row]}))
            queue.write_text(json.dumps({"pending": ["org/older"], "recent": {}}))

            def check(name, old):
                if old:
                    raise LookupError(name)

            with (
                patch.object(update, "DATA", data),
                patch.object(update, "refresh_stars"),
                patch.object(update, "prefetch", return_value={}),
                patch.object(update, "STATE", queue),
                patch.object(
                    update,
                    "api",
                    return_value=[
                        {"title": "Submit: org/manual"},
                        {"title": "Submit: ../invalid"},
                    ],
                ),
                patch.object(update, "discover", return_value={"org/new": 777}),
                patch.object(update, "verify", side_effect=check) as verifier,
            ):
                update.refresh()
                self.assertEqual(
                    [call.args[0] for call in verifier.call_args_list],
                    [row["name"], "org/manual", "org/new", "org/older"],
                )
                verifier.reset_mock()
                update.refresh()
                verifier.assert_not_called()
                after = json.loads(data.read_text())
                self.assertTrue(after["repositories"][0]["stale"])
                self.assertEqual(after["repositories"][0]["events"], row["events"])
                self.assertEqual(after["pending"], 0)

    def test_pinned_text_normalization(self):
        import hashlib

        text = "Example title\nCopyright (c) Example\nKeep these terms"
        digest = hashlib.sha256(b"Example title Keep these terms").hexdigest()
        with patch("verify.REFERENCE", digest):
            self.assertEqual(identify(text.replace("Example\n", "Jane\n")), "MITNC")
            self.assertEqual(identify(text.replace("these", "   these")), "MITNC")
            self.assertNotEqual(identify(text + " plus another restriction"), "MITNC")

    def test_adoption_window(self):
        from metrics import metrics

        def repo(day, owner=1, fork=False, license_name="MITNC"):
            return {
                "events": [
                    {
                        "date": f"2026-12-{day}T12:00:00Z",
                        "type": "Born",
                        "target": "MITNC",
                    }
                ],
                "owner": owner,
                "fork": fork,
                "license": license_name,
            }

        sample = {
            "updated": "2026-12-20T12:00:00Z",
            "repositories": [
                repo(19),
                repo(20),
                repo(21, 2),
                repo(20, 3, True),
                repo(20, 4, False, "MIT"),
            ],
        }
        self.assertEqual(
            metrics(sample),
            {
                "repositories": 3,
                "owners": 2,
                "adoptions-24h": 1,
                "all-time": 4,
                "migrated": 0,
            },
        )

    def test_metric_badges(self):
        import xml.etree.ElementTree as ET

        from metrics import LABELS, svg

        for key in LABELS:
            for n in (0, 1234567):
                image = ET.fromstring(svg(key, n))
                self.assertIn(f"{n:,}", image.attrib["aria-label"])

    def test_analytics_beacon(self):
        html = (DATA.parent.parent / "index.html").read_text()
        self.assertIn("https://static.cloudflareinsights.com/beacon.min.js", html)
        self.assertIn("data-cf-beacon=", html)

    def test_submission_replies(self):
        import submissions

        sha = "a" * 40
        data = {
            "repositories": [
                {
                    "name": "org/verified",
                    "license": "MITNC",
                    "events": [{"type": "Added", "sha": sha}],
                }
            ]
        }
        queue = {"recent": {"org/not-verified": "2026-12-20"}}
        issues = [
            {"number": 1, "title": "Submit: org/verified"},
            {"number": 2, "title": "Submit: org/not-verified"},
            {"number": 3, "title": "Submit: org/waiting"},
            {"number": 4, "title": "not a submission"},
            {"number": 5, "title": "Submit: not a repository"},
            {"number": 6, "title": "Submit: org/verified", "pull_request": {}},
        ]
        actions = submissions.plan(issues, data, queue)
        self.assertEqual([a["number"] for a in actions], [1, 2])
        self.assertEqual([a["outcome"] for a in actions], ["verified", "not-verified"])
        self.assertEqual([a["reason"] for a in actions], ["completed", "not planned"])
        self.assertIn(sha, actions[0]["comment"])
        self.assertIn("could not verify", actions[1]["comment"])

    def test_lifetime_counts(self):
        from metrics import metrics

        stamp = "2026-12-20T12:00:00Z"
        adoption = {"type": "Migrated", "target": "MITNC", "date": stamp}
        departure = {"type": "Left", "target": "MIT", "date": stamp}

        def row(events, fork=False):
            return {
                "fork": fork,
                "events": events,
                "license": events[-1]["target"],
                "owner": 1,
            }

        snapshot = {
            "updated": stamp,
            "repositories": [
                row([adoption, departure]),
                row([adoption, departure, adoption]),
                row([adoption], True),
                row([dict(adoption, type="Added")]),
            ],
        }
        self.assertEqual(
            metrics(snapshot),
            {
                "all-time": 3,
                "migrated": 2,
                "adoptions-24h": 2,
                "repositories": 2,
                "owners": 1,
            },
        )

    def test_blob_reuse(self):
        import batch

        node = {
            "oid": "head",
            "history": {"nodes": []},
            "tree": {
                "entries": [
                    {"name": "LICENSE", "type": "blob", "oid": "blob", "size": 3}
                ]
            },
        }
        info = {
            "nameWithOwner": "org/repo",
            "databaseId": 7,
            "owner": {"databaseId": 1},
            "stargazerCount": 0,
            "primaryLanguage": None,
            "isPrivate": False,
            "isFork": False,
            "defaultBranchRef": {"target": node},
        }
        blob = {"oid": "blob", "isTruncated": False, "text": "abc", "byteSize": 3}
        contents = {}
        with patch.object(
            batch,
            "query",
            side_effect=[{"r0": info}, {"r0": {"object": blob}}, {"r0": info}],
        ) as query:
            first = batch.prefetch(["org/repo"], contents)
            second = batch.prefetch(["org/repo"], contents)
        self.assertEqual(query.call_count, 3)
        self.assertEqual(first, second)
        self.assertEqual(first["repos/org/repo/git/blobs/blob"]["content"], "YWJj")

    def test_budget_preserves_queue(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import update

        with TemporaryDirectory() as folder:
            data = Path(folder) / "data.json"
            queue = Path(folder) / "state.json"
            data.write_text(json.dumps({"repositories": []}))
            queue.write_text(
                json.dumps({"pending": ["a/b", "c/d", "e/f"], "recent": {}})
            )
            with (
                patch.object(update, "DATA", data),
                patch.object(update, "refresh_stars"),
                patch.object(update, "STATE", queue),
                patch.object(update, "discover", return_value={}),
                patch.object(update, "api", return_value=[]),
                patch.object(update, "prefetch", return_value={}),
                patch.object(
                    update, "verify", side_effect=[None, update.source.BudgetReached()]
                ),
            ):
                update.refresh()
            self.assertEqual(json.loads(queue.read_text())["pending"], ["c/d", "e/f"])

    def test_code_search_429_uses_cooldown_and_retry_after(self):
        import discover

        self.addCleanup(discover.search_failures.clear)
        self.addCleanup(discover.search_skipped.clear)
        state = {}
        with (
            patch.object(
                discover,
                "api",
                side_effect=[
                    {"items": []},
                    discover.RateLimited("HTTP 429", 374.7),
                ],
            ),
            patch.object(discover.time, "time", return_value=1000.0),
        ):
            discover.discover(state=state)
        self.assertEqual(state["search_backoff"]["code"], 1485)
        self.assertEqual(discover.search_failures, [])
        self.assertEqual(discover.search_skipped, [])
        self.assertEqual(
            discover.retry_after(b"gh: try again in 374.777737698s (HTTP 429)\n"),
            374.777737698,
        )

        state = {}
        with (
            patch.object(
                discover,
                "api",
                side_effect=[{"items": []}, discover.RateLimited("HTTP 429", 900)],
            ),
            patch.object(discover.time, "time", return_value=2000.0),
        ):
            discover.discover(state=state)
        self.assertEqual(state["search_backoff"]["code"], 2905)

    def test_code_search_backoff_skips_without_warning(self):
        import discover

        self.addCleanup(discover.search_failures.clear)
        self.addCleanup(discover.search_skipped.clear)
        state = {}
        with (
            patch.object(discover, "api", side_effect=[{"items": []}, {"items": []}]),
            patch.object(discover.time, "time", return_value=1000.0),
        ):
            discover.discover(state=state)
        self.assertEqual(state["search_backoff"]["code"], 1480)

        calls = []
        with (
            patch.object(
                discover,
                "api",
                side_effect=lambda url: calls.append(url) or {"items": []},
            ),
            patch.object(discover.time, "time", return_value=1200.0),
        ):
            discover.discover(state=state)
        self.assertEqual(len(calls), 1)
        self.assertIn("search/commits", calls[0])
        self.assertEqual(discover.search_skipped, ["code"])
        self.assertEqual(discover.search_failures, [])

    def test_star_baseline(self):
        from stars import carry_history, record

        row = {"checked": "2026-12-01T00:00:00Z", "stars": 20}
        record(row, 20, "2026-12-02T00:00:00Z")
        self.assertEqual(len(row["starHistory"]), 1)
        record(row, 19, "2026-12-03T00:00:00Z")
        record(row, 31, "2026-12-12T00:00:00Z")
        record(row, 110, "2026-12-11T00:00:00Z")
        self.assertEqual(row["stars"], 31)
        fresh = {"checked": "2026-12-13T00:00:00Z", "stars": 32}
        carry_history(fresh, row)
        self.assertEqual([n for t, n in fresh["starHistory"]], [19, 31, 32])
