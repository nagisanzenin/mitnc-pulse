# Delivery plan

> Original proposal. The deployed implementation uses GitHub Pages, Actions and versioned JSON snapshots at no additional hosting cost. See the [README](README.md) for operations and current scope. Submissions use GitHub issues. The Added label checks the immediate parent, not every historical revision.

## Scope and success criteria

Start with public GitHub repositories and the default branch. Aim to search every 15 minutes and recheck tracked projects daily, subject to indexing and API limits. Show the last successful scan and the age of each verification. Coverage will be partial.

The first release should let a visitor answer three questions in one visit.

1. Which projects switched to MITNC this week?
2. Which projects had it in their first visible commit?
3. Can I inspect the evidence and see if the project still uses it?

## Milestones

Estimates are engineering days for one developer. Each phase includes tests.

| Phase | Work | Ready when | Effort |
| --- | --- | --- | --- |
| 1. Verify | Compare root license files against a pinned upstream version. Inspect history and record evidence. | The three README examples and negative cases below pass review. | 2–3 days |
| 2. Collect | Schedule discovery, backfill candidates, deduplicate events, and recheck active projects. | Replaying a batch creates zero duplicate events. A failed scan resumes from its checkpoint. | 2–3 days |
| 3. Launch | Build a mobile-friendly feed, trend chart, search, filters, owner breakdown, and repo history. Publish static JSON and RSS. | Counts match exported records. Every verified event links to a commit. Stale data is visibly marked. | 2–4 days |
| 4. Extend | Add URL submissions, a read-only API, badges, share cards, rankings, and a migration diagram. | Submissions are rate limited and verified. Badges reflect removals. API schema and usage limits are documented. | 3–5 days |

**MVP estimate: 6–10 days. Full tracker estimate: 9–15 days.** Package registries, a CLI, and dependency scanning are separate projects.

## Evidence rules

Search commit messages and code for MITNC-1.0, LicenseRef-MITNC-1.0 and the license title. Treat hits and community submissions as leads. Verify root LICENSE, LICENCE, COPYING and common text or Markdown extensions against the [upstream text](https://github.com/the-shop/mitnc/blob/c60939f0d38bcd3368c16680de33d2cf96adb87a/LICENSE). Normalize whitespace and copyright attribution only. Keep wording changes, conflicting licenses, and subdirectory-only matches out of verified totals pending review.

| Classification | Required evidence |
| --- | --- |
| Born | MITNC in the first visible root commit. Mark imports or rewritten histories as uncertain when detected. |
| Migrated | A recognized earlier license replaced by MITNC on the default branch. Record the previous license and parent commit. |
| Added | Existing history with no earlier root license found after checking alternate names and renames. |
| Left | A previously verified project replaces or removes MITNC. Record a return to the previous license separately. |
| Unknown | History is incomplete or ambiguous. A verified current match can still count toward active projects. |

Track forks separately. Exclude inherited copies from default totals. A missing repository or failed request means verification is stale, not that the license changed. Count unique repository IDs and owner IDs separately. An owner account can represent an organization.

Test README-only mentions, vendored files, modified exclusions, renamed files, forks, removals, re-adoption, and temporary API failures. Audit a sample of 30 candidates before launch. Publish errors and corrections with the methodology.

## Implementation proposal

- Run a Python collector on standard GitHub Actions runners. Use overlapping search windows, pagination, and smaller time windows for saturated commit queries. Respect retry headers and record gaps. [GitHub Search limits](https://docs.github.com/en/rest/search/search) constrain discovery.
- Store repositories by GitHub ID, events by repository ID and commit SHA with event type, and scan checkpoints in Cloudflare D1. Keep commit time, discovery time, and last verification time distinct. Store file paths and before/after SHAs.
- Serve a static frontend with Cloudflare Workers Static Assets. Cache precomputed summaries and feeds. Use Workers for dynamic endpoints. Restrict submissions to validated GitHub owner/repository pairs. Keep credentials in CI secrets and never execute scanned code.
- Export daily snapshots and test recovery before launch. Track failed jobs, queue age, database usage, and API quotas. Keep the last good snapshot available during outages.

## Operating budget

Planning estimates in USD, excluding labor, tax, premium domains and overages. Prices checked on 20 December 2026. Domain availability is unconfirmed.

| Component | Launch assumption | Monthly cost |
| --- | --- | --- |
| [GitHub Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions) | Public repository, standard hosted runners | $0 |
| [Cloudflare Workers](https://developers.cloudflare.com/workers/platform/pricing/) | Static assets plus up to 100,000 dynamic requests/day within free CPU limits | $0 |
| [Cloudflare D1](https://developers.cloudflare.com/d1/platform/pricing/) | Up to 5M rows read and 100k rows written daily within free storage limits | $0 |
| Optional paid Workers plan | Includes D1 allowances. Upgrade if usage warrants it. | From $5 |

Use the provider subdomain for a free launch. A standard [.fyi domain](https://porkbun.com/tld/fyi) at $5.66/year brings the annual estimate to **$5.66 on free infrastructure** or **$65.66 with twelve months of Workers Paid** within included usage. Review usage after the first week before upgrading.
