#!/usr/bin/env python3
"""Independent freshness watcher.

Reads a published daily.json and Treasury's latest Debt to the Penny record.
Opens or updates one GitHub issue when the site is a business day behind, or
when the last two preview/refresh runs failed. Closes the issue when fixed.

TARGET=preview (default) or production.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from usclock.holidays import at_least_one_business_day_behind, business_days_behind
from usclock.net import UA, get_json

PREVIEW_DAILY = os.environ.get(
    "PREVIEW_DAILY_URL",
    "https://raw.githack.com/hypergamedoteth/everydebtclock/cursor/us-only-restart-79dc/preview-site/api/daily.json",
)
PRODUCTION_DAILY = os.environ.get("PRODUCTION_DAILY_URL", "https://everydebtclock.com/api/daily.json")
PENNY = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=1&fields=record_date,tot_pub_debt_out_amt"
)
ISSUE_TITLE = "US debt clock is behind Treasury"
REPO = os.environ.get("GITHUB_REPOSITORY", "hypergamedoteth/everydebtclock")
OWNER = os.environ.get("ISSUE_ASSIGNEE", "hypergamedoteth")


def target_name() -> str:
    target = os.environ.get("FRESHNESS_TARGET", "preview").strip().lower()
    if target not in {"preview", "production"}:
        raise SystemExit("FRESHNESS_TARGET must be preview or production")
    return target


def target_url() -> str:
    if target_name() == "production":
        return PRODUCTION_DAILY
    return PREVIEW_DAILY


def fetch_daily(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def gh(method: str, path: str, body: dict | None = None):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required to open or close the freshness issue")
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com" + path,
        data=data,
        method=method,
        headers={
            "User-Agent": "everydebtclock-freshness",
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"GitHub API {method} {path} failed: {e.code} {e.read()[:300]!r}")


def find_issue() -> dict | None:
    issues = gh("GET", f"/repos/{REPO}/issues?state=open&per_page=50")
    for issue in issues:
        if issue.get("title") == ISSUE_TITLE and "pull_request" not in issue:
            return issue
    return None


def last_two_refresh_failed() -> bool:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return False
    workflow = os.environ.get("FRESHNESS_WORKFLOW", "preview.yml")
    runs = gh("GET", f"/repos/{REPO}/actions/workflows/{workflow}/runs?per_page=8")
    completed = [
        r for r in runs.get("workflow_runs", [])
        if r.get("status") == "completed" and r.get("event") in {"schedule", "workflow_dispatch", "push"}
    ]
    last = completed[:2]
    return len(last) == 2 and all(r.get("conclusion") == "failure" for r in last)


def report() -> dict:
    url = target_url()
    daily = fetch_daily(url)
    penny = get_json(PENNY, timeout=20)["data"][0]
    site = daily.get("treasury_record_date")
    newest = penny["record_date"]
    behind = business_days_behind(site, newest)
    failed = last_two_refresh_failed()
    site_total = daily.get("total_debt_official_exact") or daily.get("total_debt_official")
    treasury_total = penny.get("tot_pub_debt_out_amt")
    total_mismatch = False
    if site == newest and site_total is not None and treasury_total is not None:
        total_mismatch = abs(float(site_total) - float(treasury_total)) >= 0.005
    stale = behind >= 1 or failed or total_mismatch
    return {
        "target": target_name(),
        "url": url,
        "site_date": site,
        "treasury_date": newest,
        "business_days_behind": behind,
        "last_two_refresh_failed": failed,
        "total_mismatch": total_mismatch,
        "stale": stale,
        "built_at": daily.get("built_at"),
        "site_total": site_total,
        "treasury_total": treasury_total,
        "daily_stale_flag": daily.get("stale"),
    }


def sync_issue(info: dict) -> None:
    issue = find_issue()
    body = (
        f"@hypergamedoteth the US debt clock freshness watcher found a problem.\n\n"
        f"- Target: `{info['url']}`\n"
        f"- Site Treasury date: {info['site_date']}\n"
        f"- Treasury latest date: {info['treasury_date']}\n"
        f"- Business days behind: {info['business_days_behind']}\n"
        f"- Last two refresh runs failed: {info['last_two_refresh_failed']}\n"
        f"- Same-date total mismatch: {info['total_mismatch']}\n"
        f"- Site built_at: {info['built_at']}\n"
        f"- Site official total: {info['site_total']}\n"
        f"- Treasury official total: {info['treasury_total']}\n\n"
        f"This issue is assigned to the repo owner so GitHub emails them. "
        f"It closes automatically when the site catches up and refreshes succeed."
    )
    if info["stale"]:
        if issue:
            gh("PATCH", f"/repos/{REPO}/issues/{issue['number']}", {"body": body, "assignees": [OWNER]})
            print(f"updated issue #{issue['number']}")
        else:
            created = gh(
                "POST",
                f"/repos/{REPO}/issues",
                {"title": ISSUE_TITLE, "body": body, "assignees": [OWNER]},
            )
            print(f"opened issue #{created.get('number')}")
    elif issue:
        gh("POST", f"/repos/{REPO}/issues/{issue['number']}/comments", {"body": "The site is current again. Closing."})
        gh("PATCH", f"/repos/{REPO}/issues/{issue['number']}", {"state": "closed"})
        print(f"closed issue #{issue['number']}")
    else:
        print("site is current; no open freshness issue")


def main():
    info = report()
    print(json.dumps(info, indent=2))
    if "--dry-run" in sys.argv:
        return
    sync_issue(info)
    if info["stale"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
