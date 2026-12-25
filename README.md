# MITNC Pulse

A public timeline of GitHub projects adopting, changing, or leaving [MITNC](https://github.com/the-shop/mitnc). Pulse verifies both [1.0 · MIT + No Claude](https://github.com/the-shop/mitnc/blob/v1.0/LICENSE) and [1.1 · MIT + No Capture](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE).

[Dashboard](https://mitncpulse.dev/) · [Activity](https://mitncpulse.dev/#live) · [RSS](https://mitncpulse.dev/feed.xml) · [JSON](https://mitncpulse.dev/api/v1.json)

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

The [activity feed](https://mitncpulse.dev/#live) and RSS use discovery time so a backfilled or future-dated commit cannot stay pinned at the top. Choose Latest commit to inspect repository history. The [rankings](https://mitncpulse.dev/#rankings) compare active repositories by stars and owners by [project count](https://mitncpulse.dev/#rankings?by=owners) or [total stars](https://mitncpulse.dev/#rankings?by=owners&sort=stars). Owner totals sum the latest star counts across active non-fork MITNC repositories grouped by GitHub account ID. Select Repos or Stars to sort the owner list, then select the same column again to reverse it. See the [design guidelines](DESIGN.md).

### License versions

[MITNC 1.0](https://mitncpulse.dev/#active?version=1.0) and [MITNC 1.1](https://mitncpulse.dev/#active?version=1.1) share one set of adopters. A verified 1.0 → 1.1 switch appears in [upgrade history](https://mitncpulse.dev/#live?kind=Upgraded). Version changes preserve the original adoption date and origin. They do not add a project to the rolling count. Pulse compares normalized text with two pinned references and rejects mentions, modified terms and conflicting license files.

### Adoption origins

The chart counts each active, non-fork repository once using its latest transition. The four categories sum to the headline number.

- **Migrated** groups projects by the recognized license in the first parent of the adoption commit. Select the extra licenses row for the smaller groups.
- **Added** means the parent had no supported root license file. Other licensing evidence may exist elsewhere.
- **Born MITNC** means MITNC appeared in a root commit of the visible history.
- **Unknown** appears as **Unidentified** when prior terms are unclear, including unrecognized text, variants and multiple files.

Previous names are estimates from text patterns. Improving recognition can reclassify historical events without changing their commit or discovery dates. The all-time migration badge also includes projects that subsequently left MITNC.

## Data API

Fetch [api/v1.json](https://mitncpulse.dev/api/v1.json) without authentication. Cache responses and poll at most every 5 minutes. Timestamps are UTC.

- `updated` records the last batch and `search` the most recent successful discovery. `pending` counts unverified leads and `errors` counts deferred checks in that batch.
- Each entry in `repositories` has a numeric GitHub ID, name, owner ID, language, stars, fork flag, last checked time, head SHA, root file path, and current license classification. If `stale` is true, the last recheck failed.
- Each `events` item records a type, previous and target licenses, commit SHA, commit date, path and discovery time. The last event describes the most recently observed transition. Active rows keep `license: "MITNC"` and expose a `version` string. Events use `version` for MITNC targets and `previousVersion` for MITNC sources. Skip `Upgraded` and `Downgraded` when computing adoption dates. The `versions` map in [metrics.json](https://mitncpulse.dev/badges/metrics.json) counts active non-fork repositories by version. Build evidence links as `https://github.com/{name}/commit/{sha}`.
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

The [methodology](https://mitncpulse.dev/#data) explains evidence and limitations. To recover a snapshot, restore both `queue.json` and `docs/api/v1.json` from the same known-good commit, run tests, and push to main. Use the Pulse workflow's manual run to resume scanning.

## Adoption badges

[![All-time MITNC repository adopters](https://mitncpulse.dev/badges/all-time.svg)](https://mitncpulse.dev/#all-time)
[![Repositories that migrated to MITNC](https://mitncpulse.dev/badges/migrated.svg)](https://mitncpulse.dev/#migrated)
[![Adoptions in the past 24 hours](https://mitncpulse.dev/badges/adoptions-24h.svg)](https://mitncpulse.dev/#last-day)
[![Distinct owners of active repositories](https://mitncpulse.dev/badges/owners.svg)](https://mitncpulse.dev/#rankings)

[Timestamped metrics](https://mitncpulse.dev/badges/metrics.json) exclude forks. Coverage is partial and starts with the adoption history Pulse can verify. Each repository ID counts at most once per metric.

- **All-time adopters** includes every repository observed using MITNC, even if it later leaves or returns.
- **Migrated** counts the subset with a recorded switch from a recognized prior license.
- **Adoptions / 24h** counts active repositories whose latest adoption commit falls in the 24 hours ending at the snapshot timestamp. Discovery time does not affect eligibility.
- **Unique owners** counts distinct GitHub account IDs, including organizations, among active projects.

The [active repository badge](https://mitncpulse.dev/badges/repositories.svg) remains available separately. Backfills, delayed scans and GitHub image caching can affect the values shown.

## Trending and appearance

[Trending over 24 hours](https://mitncpulse.dev/#trending) and [over 7 days](https://mitncpulse.dev/#trending?window=7d) rank active non-fork projects by positive net change in GitHub stars. The baseline is the last observed count at or before the window boundary, or the first available observation for newer histories. A project needs a recent sample. Stale entries are excluded. Initial counts come from the project's existing snapshots. The results capture changes between samples. They cannot reconstruct activity before tracking began.

The collector refreshes up to 150 star counts per scan in three batches, prioritizing the 25 most starred projects and rotating the remaining slots by oldest measurement. In the API, `starsChecked` records the latest sample and `starHistory` stores timestamp/count pairs for the baseline and subsequent changes. No stargazer identities are stored.

Pulse uses a dark theme. Choose Enter with sound to load the inline player. Light sync follows the playback clock at an estimated 90 BPM. The Activity feed highlights newly discovered events and honors reduced motion.

## Trending and ranking badges

Active non-fork repositories that reach the Top 25 on [Trending (24h)](https://mitncpulse.dev/#trending), [Trending (7d)](https://mitncpulse.dev/#trending?window=7d), or [Rankings](https://mitncpulse.dev/#rankings) — either across all languages or within their primary language — receive static `250×55` SVG achievement badges in both light and dark themes:

- **Paths:** `/badges/trending/{id}/{slot}.svg` (light) and `/badges/trending/{id}/{slot}-dark.svg` (dark), where `{slot}` is one of `daily`, `daily-lang`, `weekly`, `weekly-lang`, `rankings`, or `rankings-lang` (with `monthly` and `yearly` styles also supported in `badges.py`).
- **Tiers & shapes:** Gold (`#1`), Silver (`#2`), Bronze (`#3`), and MITNC Pulse cyan (`#4–#25`) horological medals — Chronometer dial (`daily`), Octagonal shield (`weekly`), Compass medallion (`monthly`), Sunburst seal (`yearly`), and tier-colored Laurel wreath (`rankings`), paired with chamfered dual-polarity license status (`{id}.svg` / `{id}-light.svg`) and live site metric plates.
- **Embed modal & badge lookup:** Open [Get a badge](https://mitncpulse.dev/#badges) to look up any repository's license status badge and earned achievement badges in one step, click **Badge** on any Top 25 row in Trending or Rankings, or visit `#repo/{owner}/{repo}` to preview **Light**, **Dark**, and **System** (`<picture>` `prefers-color-scheme: dark`) embeds and copy HTML or Markdown snippets. Verified repository submissions also receive their ready-to-paste badge snippets in the automated confirmation reply.
- **Persistence & removals:** Recorded best ranks persist in `achievements` and automatically refresh if a project climbs higher. If a project leaves MITNC, its badge URL renders a muted `No Longer On MITNC` notice instead of breaking.
