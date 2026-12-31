#!/usr/bin/env bash
# Save the deployed US build and push it to main.
# Fetch leaves updated data files unstaged. Those must be committed, or stashed,
# before git pull --rebase, or the snapshot step exits 128.
set -euo pipefail

python3 usclock/last_good.py save --site _site
git config user.name "debtclock-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add last-good-site usclock/last-good.json data/us_clock.json data/us-debt-daily.csv data/us-debt-daily.json data/us_validation_log.csv
if [ -f cache/us_penny_recent.json ]; then
  git add cache/us_penny_recent.json
fi
if git diff --cached --quiet; then
  echo "Last-good snapshot unchanged."
  exit 0
fi
git commit -m "Save last-good US production snapshot"

# Anything still unstaged is stashed across the rebase, then restored.
git pull --rebase --autostash origin main

pushed=0
for attempt in 1 2 3 4; do
  if git push origin HEAD:main; then
    pushed=1
    break
  fi
  echo "Push failed on attempt ${attempt}. Rebasing and retrying."
  git pull --rebase --autostash origin main
  sleep $((attempt * 2))
done
if [ "$pushed" != 1 ]; then
  echo "Could not push the last-good snapshot."
  exit 1
fi
