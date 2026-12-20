#!/usr/bin/env bash
# Only act on incidents created by GitHub Actions in this repository.
set -euo pipefail
repo="nagisanzenin/mitnc-pulse"
title="[Pulse] Scan or publication needs attention"
url="https://github.com/$repo/actions/runs/$GITHUB_RUN_ID"
incident=$(gh api -X GET "repos/$repo/issues" -f state=open -f creator='github-actions[bot]' -f per_page=100 --jq '.[] | select(.user.login=="github-actions[bot]" and .title=="[Pulse] Scan or publication needs attention" and (.pull_request|not)) | .number' | head -1)
if [[ "$SNAPSHOT" != success || "$DEPLOY" != success || "$DEGRADED" == true ]]; then
  if [[ -z "$incident" ]]; then
    gh issue create -R "$repo" --title "$title" --assignee nagisanzenin \
      --body "The Pulse workflow reported a problem. Snapshot job $SNAPSHOT, Pages job $DEPLOY, degraded scan ${DEGRADED:-unknown}. [Inspect this run]($url). This issue closes automatically after the next healthy scan and publication."
  else
    echo "Incident #$incident is already open."
  fi
elif [[ -n "$incident" && "$GITHUB_EVENT_NAME" != push ]]; then
  gh issue close "$incident" -R "$repo" --comment "A [new scan and publication]($url) succeeded."
fi
