#!/usr/bin/env bash
# Save the deployed US build and push it to main.
# A concurrent snapshot commit must not block this save. On any conflict or
# rejected push, reset onto the latest main and write this run's build again.
# The newest successful deploy wins.
set -euo pipefail

if [ ! -d _site ]; then
  echo "missing _site; cannot save the last-good snapshot"
  exit 1
fi

keep=$(mktemp -d)
trap 'rm -rf "$keep"' EXIT
cp -a _site "$keep/site"
for f in data/us_clock.json data/us-debt-daily.csv data/us-debt-daily.json data/us_validation_log.csv cache/us_penny_recent.json; do
  if [ -f "$f" ]; then
    mkdir -p "$keep/$(dirname "$f")"
    cp -a "$f" "$keep/$f"
  fi
done

git config user.name "debtclock-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

restore_this_run() {
  rm -rf last-good-site _site
  cp -a "$keep/site" _site
  cp -a "$keep/site" last-good-site
  python3 usclock/last_good.py save --site _site
  for f in data/us_clock.json data/us-debt-daily.csv data/us-debt-daily.json data/us_validation_log.csv cache/us_penny_recent.json; do
    if [ -f "$keep/$f" ]; then
      mkdir -p "$(dirname "$f")"
      cp -a "$keep/$f" "$f"
    fi
  done
}

pushed=0
for attempt in 1 2 3 4 5; do
  if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then
    git rebase --abort || true
  fi
  git fetch origin main
  git reset --hard origin/main
  restore_this_run
  git add last-good-site usclock/last-good.json
  for f in data/us_clock.json data/us-debt-daily.csv data/us-debt-daily.json data/us_validation_log.csv cache/us_penny_recent.json; do
    if [ -f "$f" ]; then
      git add "$f"
    fi
  done
  if git diff --cached --quiet; then
    echo "Last-good snapshot already matches this build."
    pushed=1
    break
  fi
  git commit -m "Save last-good US production snapshot"
  if git push origin HEAD:main; then
    pushed=1
    break
  fi
  echo "Push rejected on attempt ${attempt}. Resetting onto origin/main and writing this build again."
  sleep $((attempt * 2))
done

if [ "$pushed" != 1 ]; then
  echo "Could not push the last-good snapshot."
  exit 1
fi
