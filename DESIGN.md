# MITNC Pulse design guidelines

## Make every number inspectable

A reader should be able to move from a count to the projects behind it, then open a specific GitHub commit. Prefer a small set of verifiable measures over extra summary tiles.

| Surface | Primary question | Interaction |
| --- | --- | --- |
| [Overview](https://nagisanzenin.github.io/mitnc-pulse/) | How many projects use MITNC now? | Select a metric, previous license or time bucket to inspect its records. |
| [Activity](https://nagisanzenin.github.io/mitnc-pulse/#live) | What did Pulse find recently? | Search and filter the feed, or choose Latest per repo. Sort by detection or commit time. Open the timestamp for evidence. |
| [Rankings](https://nagisanzenin.github.io/mitnc-pulse/#rankings) | Which projects have the most stars? Which owners have the most projects? | Switch between repositories and owners. Drill into an owner's projects. |
| [Data](https://nagisanzenin.github.io/mitnc-pulse/#data) | How was a record verified? | Inspect the method, JSON snapshot and RSS feed. |

## Visual system

- Put the verified active count over the shadowed side of the skyline. Use acid yellow for the primary number and action, cyan for links and scan status. Keep illustration out of the tables.
- Use locally hosted Barlow Condensed ExtraBold Italic for titles and headline numbers, monospace for short labels and system sans-serif for rows and controls.
- Use a 4 px spacing scale. Keep content within 1,180 px and leave 16 px between panels. Use thin borders and a visible keyboard focus ring. Give each control enough space to be targeted independently.
- Pair each state with text. Cyan means migrated, pink means born with MITNC, violet means added, gray means unknown and red means left. Reserve amber for delayed or incomplete scans.

## Navigation and time

1. Keep internal views linkable. Use arrows pointing right for internal navigation and diagonal arrows for GitHub and other external links. Keep a visible text alternative for each chart.
2. In a table, the owner opens their projects, the project opens its history and the external arrow opens GitHub. The timestamp links directly to the commit. Provide native anchors so keyboard navigation and opening a new tab work.
3. Show the latest successful search separately from snapshot publication. Default Activity to detection time. A newly indexed old commit belongs near the top of Activity and in its historical time bucket on the chart. Preserve the raw timestamp and label future-dated commits when sorting by commit time.
4. Keep filters, sorting and the number of loaded rows on refresh. Surface partial results, failed requests and delays over 15 minutes. Retain the last good snapshot.
5. Rank projects by GitHub stars. Rank owners by active repository count, breaking ties by aggregate stars. Keep these dimensions separate. Exclude forks by default.

## Mobile and release checks

At 900 px and below, collapse ranking summaries so the ranking switch remains easy to reach. Below 620 px, keep repository identity, event and evidence visible. Use compact rows with stars on the rankings page. Test real long names and narrow screens at 390 px.

Before shipping, compare the counts on tiles, bars and filtered lists. Test a new snapshot arriving on an open filtered feed and test a future-dated commit. Check desktop and mobile layouts, keyboard focus, empty filters, delayed scans and recovery.

## Color modes and incoming activity

Default to dark mode and remember the reader’s choice. Use #08090D for the canvas, #111319 for panels and #ECEEF2 for text. Keep event labels readable without color.

On Activity and Overview, compare repository ID plus commit SHA with the previous snapshot. Animate only incoming events, then fade the highlight. Preserve the reader's current filters and loaded history. With reduced motion, announce the count without animating rows. Opening a page or sorting existing records never simulates activity.

## Trending

Use net increases in observed GitHub star counts over rolling 24-hour and seven-day windows. Keep total stars next to the change. Show the comparison start and identify shorter histories. Let readers filter by language and follow a project to its measurement details. Rankings remains the home for absolute totals.
