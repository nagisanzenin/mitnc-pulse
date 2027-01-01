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

    def test_prior_license_headings(self):
        cases = {
            "GNU AFFERO GENERAL PUBLIC LICENSE\n Version 3, 19 November 2007": "AGPL-3.0",
            "GNU LESSER GENERAL PUBLIC LICENSE Version 3, 29 June 2007": "LGPL-3.0",
            "GNU Lesser General Public License Version 2.1, February 1999": "LGPL-2.1",
            "GNU Library General Public License Version 2, June 1991": "LGPL-2.0",
            "Mozilla Public License Version 2.0\n====": "MPL-2.0",
            "Mozilla Public License Version 1.1": "MPL-1.1",
            "DO WHAT THE FUCK YOU WANT TO PUBLIC LICENSE Version 2, December 2004": "WTFPL",
            "Creative Commons Legal Code\nCC0 1.0 Universal": "CC0-1.0",
            "# CC0 1.0 Universal": "CC0-1.0",
            "# PolyForm Noncommercial License 1.0.0": "PolyForm-Noncommercial-1.0.0",
            "Attribution 4.0 International": "CC-BY-4.0",
            "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International": "CC-BY-NC-SA-4.0",
            "This is free and unencumbered software released into the public domain.": "Unlicense",
        }
        for text, name in cases.items():
            with self.subTest(name=name):
                self.assertEqual(identify(text), name)
                self.assertEqual(classify(name), "Migrated")
                self.assertEqual(identify(text + "\nMITNC clause"), "Variant")
        self.assertEqual(identify("See Mozilla Public License Version 2.0"), "Other")
        self.assertEqual(
            identify("GNU Lesser General Public License Version 2.10"), "Other"
        )
        self.assertEqual(identify("MIT Non-Commercial License (MIT-NC)"), "Other")

    def test_prior_isc_and_zero_clause(self):
        grant = (
            "Copyright (c) 2026 Example\nPermission to use, copy, modify, "
            "and/or distribute this software for any purpose with or without fee "
            "is hereby granted"
        )
        isc = (
            grant
            + " provided that the above copyright notice and this permission notice appear in all copies."
        )
        zero = (
            grant
            + '. THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES'
        )
        self.assertEqual(identify("ISC License\n" + isc), "ISC")
        self.assertEqual(identify(isc.replace("and/or", "and")), "ISC")
        self.assertEqual(identify("BSD Zero Clause License\n" + zero), "0BSD")
        self.assertEqual(identify(grant), "Other")

    def test_supported_versions_and_mixed_files(self):
        import base64
        import hashlib
        import verify as ver
        from pathlib import Path

        text = "New reference\nCopyright (c) 2026 Example\nExact terms"
        digest = hashlib.sha256(b"New reference Exact terms").hexdigest()
        with patch.object(ver, "REFERENCE_11", digest):
            self.assertEqual(
                ver.identify_versioned(text.replace("Example", "Alice")), "1.1"
            )
            self.assertEqual(ver.identify(text), "MITNC")
            self.assertEqual(ver.identify(text + " MITNC extra terms"), "Variant")
            self.assertEqual(ver.identify("LicenseRef-MITNC-1.1"), "Variant")
            files = [{"size": 120, "sha": str(i)} for i in range(2)]
            blobs = [
                {"content": base64.b64encode(t.encode()).decode()}
                for t in (text, Path("LICENSE").read_text())
            ]
            with patch.object(ver, "api", side_effect=blobs):
                self.assertEqual(
                    ver.inspect_files("org/repo", files), ("Multiple", None)
                )

    @patch("verify.api")
    @patch("verify.tree")
    @patch("verify.read")
    def test_version_history(self, read, tree, api):
        from metrics import metrics
        import verify as ver

        stamp = "2026-12-25T06:00:00Z"
        first = "2026-12-19T06:00:00Z"
        meta = dict(
            private=False,
            id=42,
            full_name="org/repo",
            owner={"id": 2},
            stargazers_count=1,
            language=None,
            fork=False,
        )

        def change(sha, date):
            return dict(
                sha=sha,
                parents=[{"sha": "parent"}],
                commit={"committer": {"date": date}},
            )

        tree.return_value = ("head", [{"path": "LICENSE"}])
        a, b = change("a", first), change("b", stamp)
        read.side_effect = ["1.1", "1.0", "MIT"]
        api.side_effect = [meta, [b, a]]
        row = ver.verify("org/repo")
        self.assertEqual(row["license"], "MITNC")
        self.assertEqual(row["version"], "1.1")
        self.assertEqual([e["type"] for e in row["events"]], ["Migrated", "Upgraded"])
        self.assertEqual(row["events"][-1]["previousVersion"], "1.0")
        totals = metrics({"updated": stamp, "repositories": [row]})
        self.assertEqual(totals["adoptions-24h"], 0)
        self.assertEqual(totals["migrated"], 1)
        self.assertEqual(totals["all-time"], 1)
        self.assertEqual(totals["repositories"], 1)

        # Repair a mistaken departure without duplicating the same SHA.
        old = {**row, "license":"Variant", "events":[row["events"][0],
               dict(row["events"][1], type="Left", target="Variant", seen=stamp)]}
        read.side_effect = ["1.1", "1.0"]
        api.side_effect = [meta, [b]]
        fixed = ver.verify("org/repo", old)
        self.assertEqual([e["type"] for e in fixed["events"]], ["Migrated", "Upgraded"])
        self.assertEqual(fixed["events"][-1]["seen"], stamp)
        read.side_effect = ["1.1"]
        api.side_effect = [meta]
        self.assertEqual(ver.verify("org/repo", fixed)["events"], fixed["events"])
        read.side_effect = ["1.0", "1.1"]
        api.side_effect = [meta, [change("c", stamp)]]
        reverted = ver.verify("org/repo", fixed)
        self.assertEqual(reverted["events"][-1]["type"], "Downgraded")
        self.assertEqual(metrics({"updated": stamp, "repositories":[reverted]})["adoptions-24h"], 0)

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
            self.assertEqual(row.get("version"), row["events"][-1].get("version"))
            for e in row["events"]:
                self.assertEqual(e["target"] == "MITNC", e.get("version") in ("1.0", "1.1"))
                if e["type"] in ("Upgraded", "Downgraded"):
                    self.assertEqual({e["previousVersion"], e["version"]}, {"1.0", "1.1"})
                    self.assertEqual(e["previous"], "MITNC")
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
            for theme in ("dark", "light"):
                for n in (0, 6162, 1234567):
                    image = ET.fromstring(svg(key, n, theme=theme))
                    self.assertIn(f"{n:,}", image.attrib["aria-label"])
                    self.assertEqual(image.attrib["height"], "24")

    def test_analytics_beacon(self):
        html = (DATA.parent.parent / "index.html").read_text()
        self.assertIn("https://static.cloudflareinsights.com/beacon.min.js", html)
        self.assertIn("data-cf-beacon=", html)

    def test_submission_replies(self):
        import submissions

        sha = "a" * 40
        data = {
            "updated": "2026-12-21T12:00:00Z",
            "repositories": [
                {
                    "id": 42,
                    "name": "org/verified",
                    "language": "Python",
                    "stars": 0,
                    "fork": False,
                    "license": "MITNC",
                    "events": [{"type": "Added", "sha": sha}],
                },
                {
                    "id": 99,
                    "name": "org/top-ranked",
                    "language": "Rust",
                    "stars": 500,
                    "fork": False,
                    "license": "MITNC",
                    "starsChecked": "2026-12-21T11:30:00Z",
                    "starHistory": [
                        ["2026-12-20T10:00:00Z", 400],
                        ["2026-12-21T11:30:00Z", 500],
                    ],
                    "events": [{"type": "Born", "sha": sha}],
                },
                {
                    "id": 100,
                    "name": "org/forked",
                    "language": "Go",
                    "stars": 900,
                    "fork": True,
                    "license": "MITNC",
                    "events": [{"type": "Added", "sha": sha}],
                },
                {
                    "name": "org/minimal",
                    "license": "MITNC",
                    "events": [{"type": "Added", "sha": sha}],
                },
            ],
        }
        queue = {"recent": {"org/not-verified": "2026-12-20"}}
        issues = [
            {"number": 1, "title": "Submit: org/verified"},
            {"number": 2, "title": "Submit: org/not-verified"},
            {"number": 3, "title": "Submit: org/waiting"},
            {"number": 4, "title": "not a submission"},
            {"number": 5, "title": "Submit: not a repository"},
            {"number": 6, "title": "Submit: org/verified", "pull_request": {}},
            {"number": 7, "title": "Submit: org/top-ranked"},
            {"number": 8, "title": "Submit: org/forked"},
            {"number": 9, "title": "Submit: org/minimal"},
        ]
        actions = submissions.plan(issues, data, queue)
        self.assertEqual([a["number"] for a in actions], [1, 2, 7, 8, 9])
        self.assertEqual(
            [a["outcome"] for a in actions],
            ["verified", "not-verified", "verified", "verified", "verified"],
        )
        self.assertEqual(
            [a["reason"] for a in actions],
            ["completed", "not planned", "completed", "completed", "completed"],
        )
        by_num = {a["number"]: a["comment"] for a in actions}
        self.assertIn(sha, by_num[1])
        self.assertIn("https://mitncpulse.dev/badges/42.svg", by_num[1])
        self.assertIn("#badges?repo=org/verified", by_num[1])
        self.assertNotIn("<picture>", by_num[1])
        self.assertIn("could not verify", by_num[2])
        self.assertNotIn("badges/", by_num[2])
        self.assertIn("https://mitncpulse.dev/badges/99.svg", by_num[7])
        self.assertIn(
            "https://mitncpulse.dev/badges/trending/99/daily-lang-dark.svg", by_num[7]
        )
        self.assertIn("Daily trending · Rust (#1)", by_num[7])
        self.assertIn("https://mitncpulse.dev/badges/100.svg", by_num[8])
        self.assertNotIn("<picture>", by_num[8])
        self.assertIn("#badges?repo=org/minimal", by_num[9])
        self.assertNotIn("None.svg", by_num[9])

        # Stale recent cache older than a newly opened Submit issue must not close it.
        stale_queue = {"recent": {"org/fixed-later": "2026-12-21T01:00:00Z"}}
        reopen_issue = [
            {
                "number": 10,
                "title": "Submit: org/fixed-later",
                "created_at": "2026-12-21T02:00:00Z",
            }
        ]
        self.assertEqual(submissions.plan(reopen_issue, data, stale_queue), [])
        fresh_queue = {"recent": {"org/fixed-later": "2026-12-21T02:05:00Z"}}
        planned = submissions.plan(reopen_issue, data, fresh_queue)
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned[0]["outcome"], "not-verified")

    def test_resubmission_rechecks_after_stale_recent_and_dual_identical_mitnc(self):
        import base64
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import update
        import verify as ver

        text = "Example title\nCopyright (c) Example\nKeep these terms"
        digest = hashlib.sha256(b"Example title Keep these terms").hexdigest()
        b64 = base64.b64encode(text.encode()).decode()
        other_b64 = base64.b64encode(b"Some other license text").decode()
        with (
            patch.object(ver, "REFERENCE", digest),
            patch.object(
                ver,
                "api",
                side_effect=[{"content": b64}, {"content": b64}],
            ),
        ):
            self.assertEqual(
                ver.read(
                    "org/dual-mitnc",
                    [
                        {"path": "LICENSE.txt", "sha": "1", "size": len(text)},
                        {"path": "LICENSE", "sha": "2", "size": len(text)},
                    ],
                ),
                "MITNC",
            )
            self.assertEqual(
                ver.primary_file(
                    [{"path": "LICENSE.txt"}, {"path": "LICENSE"}]
                ),
                "LICENSE",
            )
        with (
            patch.object(ver, "REFERENCE", digest),
            patch.object(
                ver,
                "api",
                side_effect=[{"content": b64}, {"content": other_b64}],
            ),
        ):
            self.assertEqual(
                ver.read(
                    "org/conflicting",
                    [
                        {"path": "LICENSE", "sha": "1", "size": len(text)},
                        {"path": "LICENSE.md", "sha": "2", "size": 24},
                    ],
                ),
                "Multiple",
            )

        with TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "v1.json"
            queue = root / "queue.json"
            data.write_text(json.dumps({"repositories": []}))
            queue.write_text(
                json.dumps(
                    {
                        "pending": [],
                        "recent": {"org/fixed-later": "2026-12-21T01:00:00Z"},
                    }
                )
            )
            with (
                patch.object(update, "DATA", data),
                patch.object(update, "STATE", queue),
                patch.object(update, "refresh_stars"),
                patch.object(update, "prefetch", return_value={}),
                patch.object(update, "discover", return_value={}),
                patch.object(
                    update,
                    "api",
                    return_value=[
                        {
                            "title": "Submit: org/fixed-later",
                            "created_at": "2026-12-21T02:00:00Z",
                        }
                    ],
                ),
                patch.object(update, "verify", return_value=None) as verifier,
            ):
                update.refresh()
                self.assertEqual(
                    [call.args[0] for call in verifier.call_args_list],
                    ["org/fixed-later"],
                )
                saved = json.loads(queue.read_text())["recent"]["org/fixed-later"]
                self.assertGreater(saved, "2026-12-21T02:00:00Z")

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

    def test_trending_badge_rendering(self):
        import xml.etree.ElementTree as ET

        from badges import PERIODS, THEMES, render_badge, render_license_badge

        for kind, (_, suffix, _) in PERIODS.items():
            for rank in (1, 2, 3, 20):
                for theme in THEMES:
                    for lang in (None, "Python", "C++", "A & B", "Other"):
                        raw = render_badge(kind, rank, language=lang, theme=theme)
                        node = ET.fromstring(raw)
                        self.assertEqual(node.attrib["width"], "250")
                        self.assertEqual(node.attrib["height"], "55")
                        self.assertEqual(node.attrib["viewBox"], "0 0 250 55")
                        self.assertIn(f"#{rank} {suffix}", node.attrib["aria-label"])
                        if lang and lang != "Other":
                            self.assertIn(lang.replace("&", "&amp;"), raw)
                        else:
                            self.assertNotIn(" · Other", raw)

        for status in ("verified", "stale", "inactive"):
            for theme in THEMES:
                lic = ET.fromstring(render_license_badge(status, theme=theme))
                self.assertEqual(lic.attrib["height"], "24")
                self.assertEqual(lic.attrib["aria-label"], f"MITNC {status}")

        for version in ("1.0", "1.1"):
            badge = ET.fromstring(render_license_badge("verified", version=version))
            self.assertEqual(badge.attrib["aria-label"], f"MITNC {version} verified")
        inactive = ET.fromstring(
            render_badge("daily", 1, language="Python", theme="dark", active=False)
        )
        self.assertIn("No longer verified", inactive.attrib["aria-label"])
        rankings_long = render_badge(
            "rankings", 1, language="Common Workflow Language", theme="dark"
        )
        ET.fromstring(rankings_long)
        self.assertIn(" · Common Workflow…", rankings_long)
        rankings_jupyter = render_badge(
            "rankings", 1, language="Jupyter Notebook", theme="dark"
        )
        self.assertIn(" · Jupyter Notebook", rankings_jupyter)
        with self.assertRaises(ValueError):
            render_badge("unknown", 1)
        with self.assertRaises(ValueError):
            render_badge("daily", 0)
        with self.assertRaises(ValueError):
            render_badge("daily", True)
        with self.assertRaises(ValueError):
            render_badge("daily", 1, theme="sepia")

    def test_trending_badge_ranking_and_persistence(self):
        import xml.etree.ElementTree as ET
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from badges import (
            current_ranks,
            merge_achievements,
            publish_trending_badges,
            record_achievements,
        )

        snapshot = {
            "updated": "2026-12-21T12:00:00Z",
            "repositories": [
                {
                    "id": 101,
                    "name": "org/top-py",
                    "language": "Python",
                    "stars": 500,
                    "fork": False,
                    "license": "MITNC",
                    "starsChecked": "2026-12-21T11:30:00Z",
                    "starHistory": [
                        ["2026-12-20T10:00:00Z", 400],
                        ["2026-12-21T11:30:00Z", 500],
                    ],
                },
                {
                    "id": 102,
                    "name": "org/other-lang",
                    "language": "Other",
                    "stars": 1000,
                    "fork": False,
                    "license": "MITNC",
                    "starsChecked": "2026-12-21T11:30:00Z",
                    "starHistory": [
                        ["2026-12-20T10:00:00Z", 950],
                        ["2026-12-21T11:30:00Z", 1000],
                    ],
                },
                {
                    "id": 103,
                    "name": "org/zero-star",
                    "language": "Rust",
                    "stars": 0,
                    "fork": False,
                    "license": "MITNC",
                    "starsChecked": "2026-12-21T11:30:00Z",
                    "starHistory": [["2026-12-21T11:30:00Z", 0]],
                },
                {
                    "id": 104,
                    "name": "org/forked",
                    "language": "Python",
                    "stars": 9999,
                    "fork": True,
                    "license": "MITNC",
                    "starsChecked": "2026-12-21T11:30:00Z",
                    "starHistory": [
                        ["2026-12-20T10:00:00Z", 100],
                        ["2026-12-21T11:30:00Z", 9999],
                    ],
                },
                {
                    "id": 105,
                    "name": "org/departed",
                    "language": "Go",
                    "stars": 300,
                    "fork": False,
                    "license": "MIT",
                    "achievements": {
                        "daily": {"rank": 2, "achieved": "2026-12-20"},
                    },
                },
            ],
        }
        ranks = current_ranks(snapshot)
        self.assertEqual(ranks[101]["daily"]["rank"], 1)
        self.assertEqual(ranks[101]["daily-lang"]["rank"], 1)
        self.assertEqual(ranks[101]["daily-lang"]["language"], "Python")
        self.assertEqual(ranks[101]["rankings"]["rank"], 2)
        self.assertEqual(ranks[102]["daily"]["rank"], 2)
        self.assertNotIn("daily-lang", ranks[102])
        self.assertEqual(ranks[102]["rankings"]["rank"], 1)
        self.assertNotIn(103, ranks)
        self.assertNotIn(104, ranks)
        self.assertNotIn(105, ranks)

        merged = merge_achievements(
            {"daily": {"rank": 3, "achieved": "2026-12-20"}},
            {"daily": {"rank": 5, "achieved": "2026-12-21"}},
        )
        self.assertEqual(merged["daily"]["rank"], 3)
        climbed = merge_achievements(
            {"daily": {"rank": 3, "achieved": "2026-12-20"}},
            {"daily": {"rank": 1, "achieved": "2026-12-21"}},
        )
        self.assertEqual(climbed["daily"]["rank"], 1)

        record_achievements(snapshot)
        self.assertEqual(snapshot["repositories"][0]["achievements"]["daily"]["rank"], 1)

        with TemporaryDirectory() as folder:
            out = Path(folder)
            published = publish_trending_badges(snapshot, directory=out)
            self.assertIn("101", published)
            self.assertNotIn("105", published)
            light = out / "101" / "daily-lang.svg"
            dark = out / "101" / "daily-lang-dark.svg"
            departed = out / "105" / "daily.svg"
            self.assertTrue(light.exists() and dark.exists() and departed.exists())
            self.assertIn("#1 Repository of the Day", light.read_text())
            self.assertIn("Python", light.read_text())
            ET.fromstring(dark.read_text())
            self.assertIn("No Longer on MITNC", departed.read_text())

    def test_achievement_persistence_across_refresh(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import update
        from badges import publish_trending_badges

        old_mitnc = {
            "id": 201,
            "name": "org/stayed-mitnc",
            "owner": 11,
            "language": "Python",
            "stars": 0,
            "fork": False,
            "license": "MITNC",
            "checked": "2020-01-01T00:00:00Z",
            "head": "a" * 40,
            "path": "LICENSE",
            "events": [
                {
                    "type": "Born",
                    "previous": "None",
                    "target": "MITNC",
                    "sha": "a" * 40,
                    "date": "2026-12-19T00:00:00Z",
                    "seen": "2026-12-19T00:00:00Z",
                    "path": "LICENSE",
                }
            ],
            "achievements": {"daily": {"rank": 1, "achieved": "2026-12-20"}},
        }
        old_left = {
            "id": 202,
            "name": "org/left-mitnc",
            "owner": 12,
            "language": "Python",
            "stars": 0,
            "fork": False,
            "license": "MITNC",
            "checked": "2020-01-01T00:00:00Z",
            "head": "b" * 40,
            "path": "LICENSE",
            "events": [
                {
                    "type": "Born",
                    "previous": "None",
                    "target": "MITNC",
                    "sha": "b" * 40,
                    "date": "2026-12-19T00:00:00Z",
                    "seen": "2026-12-19T00:00:00Z",
                    "path": "LICENSE",
                }
            ],
            "achievements": {"daily": {"rank": 1, "achieved": "2026-12-20"}},
        }

        def reverify(name, old):
            # Mirror verify(): returns a brand-new dict without carrying achievements.
            fresh = {k: v for k, v in old.items() if k != "achievements"}
            fresh["checked"] = "2026-12-21T12:00:00Z"
            if name == "org/left-mitnc":
                fresh["license"] = "MIT"
                fresh["events"] = list(old["events"]) + [
                    {
                        "type": "Left",
                        "previous": "MITNC",
                        "target": "MIT",
                        "sha": "c" * 40,
                        "date": "2026-12-21T11:00:00Z",
                        "seen": "2026-12-21T12:00:00Z",
                        "path": "LICENSE",
                    }
                ]
            return fresh

        with TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "v1.json"
            queue = root / "queue.json"
            badges_dir = root / "trending"
            data.write_text(
                json.dumps(
                    {
                        "updated": "2026-12-20T12:00:00Z",
                        "search": "2026-12-20T12:00:00Z",
                        "repositories": [old_mitnc, old_left],
                    }
                )
            )
            queue.write_text(json.dumps({"pending": [], "recent": {}}))
            with (
                patch.object(update, "DATA", data),
                patch.object(update, "STATE", queue),
                patch.object(update, "refresh_stars"),
                patch.object(update, "prefetch", return_value={}),
                patch.object(update, "api", return_value=[]),
                patch.object(update, "discover", return_value={}),
                patch.object(update, "verify", side_effect=reverify),
            ):
                update.refresh()

            after = json.loads(data.read_text())
            by_id = {r["id"]: r for r in after["repositories"]}
            self.assertEqual(by_id[201]["achievements"]["daily"]["rank"], 1)
            self.assertEqual(by_id[202]["achievements"]["daily"]["rank"], 1)

            published = publish_trending_badges(after, directory=badges_dir)
            self.assertIn("201", published)
            self.assertNotIn("202", published)
            stayed_svg = badges_dir / "201" / "daily.svg"
            left_svg = badges_dir / "202" / "daily.svg"
            left_dark_svg = badges_dir / "202" / "daily-dark.svg"
            self.assertTrue(stayed_svg.exists() and left_svg.exists() and left_dark_svg.exists())
            self.assertIn("#1 Repository of the Day", stayed_svg.read_text())
            self.assertIn("No Longer on MITNC", left_svg.read_text())
            self.assertIn("No Longer on MITNC", left_dark_svg.read_text())

    def test_top_25_tie_breaker_and_snapshot_badges(self):
        import subprocess
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import build
        from badges import _name_key, current_ranks

        def make_repo(rid, name, stars, gain):
            return {
                "id": rid,
                "name": name,
                "owner": rid,
                "language": "Python",
                "stars": stars,
                "fork": False,
                "license": "MITNC",
                "checked": "2026-12-21T11:30:00Z",
                "starsChecked": "2026-12-21T11:30:00Z",
                "starHistory": [
                    ["2026-12-20T10:00:00Z", stars - gain],
                    ["2026-12-21T11:30:00Z", stars],
                ],
                "events": [
                    {
                        "type": "Born",
                        "previous": "None",
                        "target": "MITNC",
                        "sha": f"{rid:040x}",
                        "date": "2026-12-20T00:00:00Z",
                        "seen": "2026-12-20T00:00:00Z",
                        "path": "LICENSE",
                    }
                ],
            }

        repos = [
            make_repo(i, f"org/top-{i:02d}", 200 - i, 100 - i)
            for i in range(1, 25)
        ]
        # Place org/a_b before org/a-b in input to verify deterministic sorting.
        repos.append(make_repo(302, "org/a_b", 10, 5))
        repos.append(make_repo(301, "org/a-b", 10, 5))
        snapshot = {
            "updated": "2026-12-21T12:00:00Z",
            "search": "2026-12-21T12:00:00Z",
            "pending": 0,
            "errors": 0,
            "repositories": repos,
        }

        ranks = current_ranks(snapshot)
        for slot in (
            "daily",
            "daily-lang",
            "weekly",
            "weekly-lang",
            "rankings",
            "rankings-lang",
        ):
            self.assertEqual(ranks[301][slot]["rank"], 25)
            self.assertNotIn(302, ranks)

        # Verify docs/app.js cmpName matches Python _name_key on '-' vs '_' and case.
        samples = ["org/a_b", "org/a-b", "org/A-b", "org/a-B", "org/a.b"]
        py_order = [r["name"] for r in sorted(({"name": n} for n in samples), key=_name_key)]
        app_js = Path("docs/app.js").read_text()
        start = app_js.index("const cmpName =")
        end = app_js.index("};\n", start) + 3
        js_fn = app_js[start:end]
        out = subprocess.check_output(
            [
                "node",
                "-e",
                f"{js_fn}\nconsole.log(JSON.stringify({json.dumps(samples)}.map(name => ({{name}})).sort(cmpName).map(r => r.name)));",
            ],
            text=True,
        )
        self.assertEqual(json.loads(out), py_order)
        hb_start = app_js.index("const hasBadge =")
        hb_end = app_js.index("};\n", hb_start) + 3
        hb_fn = app_js[hb_start:hb_end]
        hb_out = subprocess.check_output(
            [
                "node",
                "-e",
                (
                    "const achievementsById = new Map([[1, {'daily-lang': {rank: 1, language: 'Python'}}]]);\n"
                    f"{hb_fn}\n"
                    "console.log(JSON.stringify(["
                    "hasBadge(1, 'daily-lang'),"
                    "hasBadge(1, 'daily-lang', 'Python'),"
                    "hasBadge(1, 'daily-lang', 'TypeScript')"
                    "]));"
                ),
            ],
            text=True,
        )
        self.assertEqual(json.loads(hb_out), [True, True, False])

        with TemporaryDirectory() as folder:
            root = Path(folder)
            docs = root / "docs"
            api_file = docs / "api" / "v1.json"
            api_file.parent.mkdir(parents=True)
            api_file.write_text(json.dumps(snapshot))
            with patch.object(build, "DATA", api_file):
                orig = Path.cwd()
                try:
                    import os

                    os.chdir(root)
                    build.build()
                finally:
                    os.chdir(orig)
            snap_file = api_file.with_name("snapshot-20261221120000.json")
            built = json.loads(snap_file.read_text())
            self.assertIn("301", built["badges"])
            self.assertNotIn("302", built["badges"])
            for rid, slots in built["badges"].items():
                for slot in slots:
                    self.assertTrue((docs / "badges" / "trending" / rid / f"{slot}.svg").exists())
                    self.assertTrue((docs / "badges" / "trending" / rid / f"{slot}-dark.svg").exists())

    def test_copyright_normalization_and_guards(self):
        from pathlib import Path

        canonical = Path("LICENSE").read_text()
        self.assertEqual(identify(canonical), "MITNC")
        line = "Copyright (c) 2026 nagisanzenin"
        self.assertIn(line, canonical)
        for valid_variant in (
            canonical.replace(line, "Copyright (C) 2026  XQ"),
            canonical.replace(line, "Copyright © 2026 Alice"),
            canonical.replace(line, "Copyright ©2026 Alice"),
            canonical.replace(line, "Copyright 2026 lizhian and contributors"),
            canonical.replace(line, "    Copyright (c) 2026 望满天星辰"),
            canonical.replace(
                line,
                "Copyright (c) 2016-2026 Alice\nCopyright (c) 2015 Bob",
            ),
            canonical.replace(
                line,
                "Copyright (c) 2020 Alice\n\nCopyright 2026 Bob",
            ),
            "\ufeff" + canonical,
            canonical.replace("\n", "\r\n"),
        ):
            self.assertEqual(identify(valid_variant), "MITNC")

        # Security guards: never strip appended clauses, lowercase prose, or non-copyright lines.
        self.assertEqual(
            identify(canonical + "\nCopyright (c) 2026 extra clause"),
            "Variant",
        )
        self.assertEqual(
            identify(canonical.replace(line, "Copyright is hereby waived")),
            "Variant",
        )
        self.assertEqual(
            identify(canonical.replace(line, "copyright (c) 2026 lowercase")),
            "Variant",
        )
        self.assertEqual(
            identify(canonical.replace("Anthropic, PBC", "Anthropic Inc.")),
            "Variant",
        )

    def test_code_search_rotates_size_slices_and_preserves_cursor_on_429(self):
        import urllib.parse

        import discover

        self.addCleanup(discover.search_failures.clear)
        self.addCleanup(discover.search_skipped.clear)

        full_page = [
            {"path": "LICENSE", "repository": {"full_name": f"o/r{i}", "id": i, "private": False}}
            for i in range(99)
        ]
        short_page = [
            {"path": "LICENSE", "repository": {"full_name": "o/last", "id": 999, "private": False}}
        ]

        calls = []
        state = {}
        responses = iter([
            {"items": []},
            {"total_count": 250, "items": full_page},
            {"items": []},
            {"total_count": 250, "items": full_page},
            {"items": []},
            {"total_count": 150, "items": short_page},
            {"items": []},
            {"total_count": 200, "items": short_page},
            {"items": []},
            discover.RateLimited("HTTP 429", 60),
        ])

        def fake_api(url):
            calls.append(url)
            res = next(responses)
            if isinstance(res, Exception):
                raise res
            return res

        with (
            patch.object(discover, "api", side_effect=fake_api),
            patch.object(discover.time, "sleep"),
            patch.object(discover.time, "time", side_effect=[1000.0, 1000.0, 2000.0, 2000.0, 3000.0, 3000.0, 4000.0, 4000.0, 5000.0, 5000.0]),
        ):
            discover.discover(state=state)
            self.assertEqual(state["code_slice_11"], 0)
            self.assertEqual(state["code_page_11"], 2)
            discover.discover(state=state)
            self.assertEqual(state["code_page"], 2)
            discover.discover(state=state)
            self.assertEqual(state["code_slice_11"], 1)
            self.assertEqual(state["code_page_11"], 1)
            self.assertEqual(state["code_page"], 2)
            discover.discover(state=state)
            self.assertEqual(state["code_slice"], 1)
            self.assertEqual(state["code_page"], 1)
            # A rate limit must leave both independent cursors intact.
            discover.discover(state=state)
            self.assertEqual(state["next_code_version"], "1.1")
            self.assertEqual(state["code_slice_11"], 1)
            self.assertEqual(state["code_page_11"], 1)
            self.assertEqual(state["code_slice"], 1)
            self.assertEqual(state["code_page"], 1)
            self.assertEqual(discover.search_failures, [])

        code_calls = [urllib.parse.unquote(u) for u in calls if u.startswith("search/code")]
        expected = [
            (discover.CODE_11_SLICES[0], 1),
            (discover.CODE_SLICES[0], 1),
            (discover.CODE_11_SLICES[0], 2),
            (discover.CODE_SLICES[0], 2),
            (discover.CODE_11_SLICES[1], 1),
        ]
        for i, (query, page) in enumerate(expected):
            self.assertIn(query, code_calls[i])
            self.assertIn(f"&page={page}", code_calls[i])

    def test_refresh_stars_batch_300(self):
        import stars

        rows = [
            {
                "id": i,
                "name": f"o/r{i}",
                "license": "MITNC",
                "fork": False,
                "stars": i,
                "checked": f"2026-12-20T00:{i // 60:02d}:{i % 60:02d}Z",
            }
            for i in range(1, 401)
        ]
        seen_chunks = []

        def fake_query(parts):
            seen_chunks.append(len(parts))
            return {}

        with patch.object(stars, "query", side_effect=fake_query):
            stars.refresh_stars(rows, stars.time.monotonic())
        self.assertEqual(sum(seen_chunks), 300)
        self.assertEqual(seen_chunks, [50, 50, 50, 50, 50, 50])

    @patch("verify.api")
    @patch("verify.tree")
    @patch("verify.read")
    def test_force_pushed_departure_records_left_at_head(self, read, tree, api):
        repo = "penjj/force-pushed"
        adopted_sha = "1" * 40
        rewritten_head = "2" * 40
        meta = {
            "private": False,
            "id": 77,
            "full_name": repo,
            "owner": {"id": 32674989},
            "stargazers_count": 3,
            "language": "TypeScript",
            "fork": False,
        }
        old = {
            "id": 77,
            "name": repo,
            "owner": 32674989,
            "stars": 3,
            "language": "TypeScript",
            "fork": False,
            "checked": "2026-12-29T12:51:31Z",
            "head": adopted_sha,
            "license": "MITNC",
            "version": "1.1",
            "path": "LICENSE",
            "events": [
                {
                    "type": "Added",
                    "sha": adopted_sha,
                    "date": "2026-12-29T12:45:58Z",
                    "previous": "None",
                    "target": "MITNC",
                    "version": "1.1",
                    "seen": "2026-12-29T12:51:31Z",
                    "path": "LICENSE",
                }
            ],
        }
        # Rewritten branch has no LICENSE file; commit history only has pre-MITNC commits.
        tree.return_value = (rewritten_head, [])
        read.side_effect = ["None", "None"]
        api.side_effect = [
            meta,
            [
                {
                    "sha": "3" * 40,
                    "parents": [{"sha": "4" * 40}],
                    "commit": {"committer": {"date": "2023-10-31T05:15:16Z"}},
                }
            ],
        ]
        departed = verify(repo, old)
        self.assertEqual(departed["license"], "None")
        self.assertNotIn("version", departed)
        self.assertEqual(len(departed["events"]), 2)
        last = departed["events"][-1]
        self.assertEqual(last["type"], "Left")
        self.assertEqual(last["sha"], rewritten_head)
        self.assertEqual(last["previous"], "MITNC")
        self.assertEqual(last["previousVersion"], "1.1")
        self.assertEqual(last["target"], "None")
        self.assertEqual(last["path"], "LICENSE")
        self.assertRegex(last["sha"], COMMIT_ID)
        self.assertGreaterEqual(last["date"], old["events"][0]["date"])

        # Subsequent recheck is a clean no-op with zero duplicate events.
        read.side_effect = ["None"]
        api.side_effect = [meta]
        again = verify(repo, departed)
        self.assertEqual(again["events"], departed["events"])

        # Never emit a duplicate event SHA if HEAD already appears in history.
        tree.return_value = (adopted_sha, [])
        read.side_effect = ["None"]
        api.side_effect = [meta, []]
        with self.assertRaises(ValueError):
            verify(repo, old)

    def test_per_repo_errors_and_owner_spread_do_not_deadlock_refresh(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import update

        def make_old(rid, owner, name, minute):
            return {
                "id": rid,
                "name": name,
                "owner": owner,
                "stars": 0,
                "language": "Other",
                "fork": False,
                "checked": f"2026-12-29T12:{minute:02d}:00Z",
                "head": f"{rid:040x}",
                "license": "MITNC",
                "version": "1.1",
                "path": "LICENSE",
                "events": [
                    {
                        "type": "Added",
                        "sha": f"{rid:040x}",
                        "date": "2026-12-29T12:00:00Z",
                        "previous": "None",
                        "target": "MITNC",
                        "version": "1.1",
                        "seen": "2026-12-29T12:00:00Z",
                        "path": "LICENSE",
                    }
                ],
            }

        rows = [make_old(i, 1, f"bulk/repo-{i}", i) for i in range(1, 16)]
        rows.append(make_old(100, 2, "alice/good", 20))
        rows.append(make_old(101, 3, "bob/good", 21))

        # Verify owner-fair interleaving starts with one repo per owner.
        ordered = [r["name"] for r in update.spread(rows, 17)]
        self.assertEqual(ordered[:3], ["bulk/repo-1", "alice/good", "bob/good"])

        with TemporaryDirectory() as folder:
            data = Path(folder) / "v1.json"
            queue = Path(folder) / "queue.json"
            data.write_text(json.dumps({"repositories": rows}))
            queue.write_text(json.dumps({"pending": ["carol/new"], "recent": {}}))

            def fake_verify(name, old):
                if name.startswith("bulk/"):
                    raise ValueError("history inconclusive")
                if old:
                    return {**old, "checked": "2027-01-01T15:00:00Z"}
                return None

            with (
                patch.object(update, "DATA", data),
                patch.object(update, "STATE", queue),
                patch.object(update, "refresh_stars"),
                patch.object(update, "prefetch", return_value={}),
                patch.object(update, "api", return_value=[]),
                patch.object(update, "discover", return_value={}),
                patch.object(update, "verify", side_effect=fake_verify),
            ):
                update.refresh()

            after = json.loads(data.read_text())
            by_name = {r["name"]: r for r in after["repositories"]}
            self.assertEqual(by_name["alice/good"]["checked"], "2027-01-01T15:00:00Z")
            self.assertEqual(by_name["bob/good"]["checked"], "2027-01-01T15:00:00Z")
            for i in range(1, 16):
                self.assertTrue(by_name[f"bulk/repo-{i}"]["stale"])
                self.assertIn("attempted", by_name[f"bulk/repo-{i}"])
            self.assertEqual(json.loads(queue.read_text())["pending"], [])

            # Pure transient API failures must still abort without saving corrupt state.
            data.write_text(json.dumps({"repositories": rows}))
            queue.write_text(json.dumps({"pending": [], "recent": {}}))
            with (
                patch.object(update, "DATA", data),
                patch.object(update, "STATE", queue),
                patch.object(update, "refresh_stars"),
                patch.object(update, "prefetch", return_value={}),
                patch.object(update, "api", return_value=[]),
                patch.object(update, "discover", return_value={}),
                patch.object(update, "verify", side_effect=RuntimeError("API down")),
                self.assertRaises(RuntimeError),
            ):
                update.refresh()
            unchanged = json.loads(data.read_text())
            self.assertTrue(all("attempted" not in r for r in unchanged["repositories"]))
