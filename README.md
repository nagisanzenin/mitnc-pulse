# MITNC Pulse

A public timeline of GitHub projects adopting, changing, or leaving [MITNC-1.0](https://github.com/the-shop/mitnc).

[Dashboard](https://nagisanzenin.github.io/mitnc-pulse/) · [Explore](https://nagisanzenin.github.io/mitnc-pulse/#explore) · [RSS](https://nagisanzenin.github.io/mitnc-pulse/feed.xml) · [JSON](https://nagisanzenin.github.io/mitnc-pulse/api/v1.json)

Independent community project. Coverage is partial. Scheduled scans run in batches, with possible delays from GitHub indexing and Actions.

## What can I do?

- **Follow adoption.** See projects that started with MITNC separately from existing projects that switched. Filter by date, previous license, language, and stars.
- **Check a repository.** Paste a GitHub URL to see the last verified license, its history, and links to the exact changes. Submit a missing project for verification.
- **Understand the numbers.** Compare active repositories, distinct owner accounts, and changes per day. Spot bulk migrations by one owner and exclude inherited forks by default.
- **Reuse the data.** Subscribe via RSS, download JSON, or embed a badge linking to the evidence.

[awesome-mitnc](https://github.com/manuelpaulo/awesome-mitnc) already maintains an adoption list. Pulse focuses on **when the change happened, what came before it, and whether it still holds**.

## Three examples from GitHub

| Example | Evidence |
| --- | --- |
| Started with MITNC | [the-shop/mitnc](https://github.com/the-shop/mitnc/commit/c60939f0d38bcd3368c16680de33d2cf96adb87a) includes MITNC in the root commit. |
| Switched from MIT | [ledmaster/arxiv-sanidade](https://github.com/ledmaster/arxiv-sanidade/commit/09a0ef063ceda1d69bf94a214d73015fad24515f) replaced the MIT text. |
| Added a license file | [ledmaster/TutorialEnsemble](https://github.com/ledmaster/TutorialEnsemble/commit/7668dc5fe2bf9e0af38be3582b05347d416c0121) added LICENSE to an existing history. Earlier terms need a separate check. |

These examples describe specific commits. A project's current license may differ. MITNC is a source-available license. Pulse will report observed files and leave legal interpretation to users.

See the [delivery plan and operating budget](PLAN.md). To suggest a test case, open an issue with a public repository URL, commit link, and the classification you expect.

## Data API

Fetch [api/v1.json](https://nagisanzenin.github.io/mitnc-pulse/api/v1.json) without authentication. Cache responses and poll at most every 15 minutes. Timestamps are UTC.

- `updated` records the last batch and `search` the most recent successful discovery. `pending` counts unverified leads and `errors` counts deferred checks in that batch.
- Each entry in `repositories` has a numeric GitHub ID, name, owner ID, language, stars, fork flag, last checked time, head SHA, root file path, and current license classification. If `stale` is true, the last recheck failed.
- Each `events` item records a type, previous and target licenses, commit SHA, commit date, path and discovery time. The last event describes the most recently observed transition. Build evidence links as `https://github.com/{name}/commit/{sha}`.
- Use `/mitnc-pulse/badges/{id}.svg` for a project's last known status. Copy the complete Markdown from its detail page.

## Run locally

With Python 3.11+ and a recent Node.js version, run the following commands from the repository root.

```sh
python3 -m unittest -v
node --check docs/app.js
python3 build.py
python3 -m http.server 8000 --directory docs
```

Visit http://localhost:8000. The committed snapshot works offline except for GitHub avatars and external links. To refresh, authenticate GitHub CLI and run `python3 update.py` before rebuilding. The crawler reads public repository metadata and license blobs. It never executes discovered code.

## Operations

GitHub Actions refreshes up to 30 projects per run, then builds and publishes GitHub Pages. The schedule targets minutes 07, 22, 37 and 52 UTC each hour. Open an issue titled `Submit: owner/repo` for priority verification. Never submit secrets. Only public repository names are accepted. The discovery queue contains unverified leads and must not be counted as adoptions.

The [methodology](https://nagisanzenin.github.io/mitnc-pulse/#data) explains evidence and limitations. To recover a snapshot, restore both `queue.json` and `docs/api/v1.json` from the same known-good commit, run tests, and push to main. Use the Pulse workflow's manual run to resume scanning.

## Adoption badges

[![All-time MITNC repository adopters](https://nagisanzenin.github.io/mitnc-pulse/badges/all-time.svg)](https://nagisanzenin.github.io/mitnc-pulse/#all-time)
[![Repositories that migrated to MITNC](https://nagisanzenin.github.io/mitnc-pulse/badges/migrated.svg)](https://nagisanzenin.github.io/mitnc-pulse/#migrated)
[![Adoptions in the past 24 hours](https://nagisanzenin.github.io/mitnc-pulse/badges/adoptions-24h.svg)](https://nagisanzenin.github.io/mitnc-pulse/#last-day)
[![Distinct owners of active repositories](https://nagisanzenin.github.io/mitnc-pulse/badges/owners.svg)](https://nagisanzenin.github.io/mitnc-pulse/#rankings)

[Timestamped metrics](https://nagisanzenin.github.io/mitnc-pulse/badges/metrics.json) exclude forks. Coverage is partial and starts with the adoption history Pulse can verify. Each repository ID counts at most once per metric.

- **All-time adopters** includes every repository observed using MITNC, even if it later leaves or returns.
- **Migrated** counts the subset with a recorded switch from a recognized prior license.
- **Adoptions / 24h** counts active repositories whose latest adoption commit falls in the 24 hours ending at the snapshot timestamp. Discovery time does not affect eligibility.
- **Unique owners** counts distinct GitHub account IDs, including organizations, among active projects.

The [active repository badge](https://nagisanzenin.github.io/mitnc-pulse/badges/repositories.svg) remains available separately. Backfills, delayed scans and GitHub image caching can affect the values shown.
