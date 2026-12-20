# MITNC Pulse

A public timeline of GitHub projects adopting, changing, or leaving [MITNC-1.0](https://github.com/the-shop/mitnc).

[Dashboard](https://nagisanzenin.github.io/mitnc-pulse/) · [Activity](https://nagisanzenin.github.io/mitnc-pulse/#live) · [RSS](https://nagisanzenin.github.io/mitnc-pulse/feed.xml) · [JSON](https://nagisanzenin.github.io/mitnc-pulse/api/v1.json)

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

## Activity and rankings

Overview sums the last sampled GitHub star counts of all active non-fork repositories. A person who starred several projects contributes a star to each. Select **Total stars** for the ranked breakdown. In Activity, enable **Latest per repo** to see a single current record for each project. Existing Explore links open that view.

The [activity feed](https://nagisanzenin.github.io/mitnc-pulse/#live) and RSS use discovery time so a backfilled or future-dated commit cannot stay pinned at the top. Choose Latest commit to inspect repository history. The [rankings](https://nagisanzenin.github.io/mitnc-pulse/#rankings) compare active repositories by stars and [owners by project count](https://nagisanzenin.github.io/mitnc-pulse/#rankings?by=owners). See the [design guidelines](DESIGN.md).

## Data API

Fetch [api/v1.json](https://nagisanzenin.github.io/mitnc-pulse/api/v1.json) without authentication. Cache responses and poll at most every 5 minutes. Timestamps are UTC.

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

The [Pulse workflow](https://github.com/nagisanzenin/mitnc-pulse/actions/workflows/pulse.yml) receives a dispatch from the [Cloudflare Worker](scheduler/README.md) every five minutes. Queue times and publication can delay updates. A code push rebuilds Pages without scanning.

Each scan attempts up to 160 projects in batches of eight. The collector fetches repository metadata, root files and recent history via GitHub GraphQL and reuses identical blobs within the scan. REST covers missing evidence, alternate file names and longer histories. Each run stops starting new checks after 205 seconds or 55 core REST calls. Search uses its own quota. Code search is deferred for a cooldown after a successful attempt; an HTTP 429 defers it for at least that cooldown, or GitHub's retry-after window if longer, using state stored in `queue.json` instead of raising a degraded warning. Unfinished candidates stay queued. The scanner runs on standard GitHub-hosted Linux runners and publishes to GitHub Pages. Page visits on the dashboard are counted with cookie-free Cloudflare Web Analytics.

A failed scan or deployment opens one GitHub issue assigned to the maintainer. The same warning applies if a search source fails, the batch collector falls back to REST, or five or more checks are deferred. The next healthy scan and deploy closes the issue. Individual deferrals appear in the scan summary. If GitHub never starts the job, it cannot send an issue notification. The dashboard shows a delay after 15 minutes without a successful search.

After a successful scan and deployment, open issues titled `Submit: owner/repo` are handled automatically: a verified submission gets a confirmation comment and is closed as completed, and a repository that was checked without verifying MITNC is closed as not planned with an explanation. Unchecked or invalid submissions are left open. Only the first 50 open issues are read.

 Open an issue titled `Submit: owner/repo` for priority verification. Never submit secrets. Only public repository names are accepted. The discovery queue contains unverified leads and must not be counted as adoptions.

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

## Trending and appearance

[Trending over 24 hours](https://nagisanzenin.github.io/mitnc-pulse/#trending) and [over 7 days](https://nagisanzenin.github.io/mitnc-pulse/#trending?window=7d) rank active non-fork projects by positive net change in GitHub stars. The baseline is the last observed count at or before the window boundary, or the first available observation for newer histories. A project needs a recent sample. Stale entries are excluded. Initial counts come from the project's existing snapshots. The results capture changes between samples. They cannot reconstruct activity before tracking began.

The collector refreshes up to 150 star counts per scan in three batches, prioritizing the 25 most starred projects and rotating the remaining slots by oldest measurement. In the API, `starsChecked` records the latest sample and `starHistory` stores timestamp/count pairs for the baseline and subsequent changes. No stargazer identities are stored.

The theme follows the operating system until the reader saves a preference using the header button. The Activity feed highlights newly discovered events and honors reduced motion.
