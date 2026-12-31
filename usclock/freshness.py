#!/usr/bin/env python3
"""Independent freshness watcher.

Reads a published daily.json and Treasury's latest Debt to the Penny record.
Opens or updates one GitHub issue when the site is a business day behind,
when the official total does not match, or when a watched refresh failed.

The default target follows usclock/PRODUCTION_SWITCH: production when that
file is on, preview when it is off. FRESHNESS_TARGET can override the default.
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

from usclock.holidays import business_days_behind
from usclock.net import get_json

PREVIEW_DAILY = os.environ.get(
    "PREVIEW_DAILY_URL",
    "https://raw.githack.com/hypergamedoteth/everydebtclock/cursor/us-only-restart-79dc/preview-site/api/daily.json",
)
PRODUCTION_DAILY = os.environ.get("PRODUCTION_DAILY_URL", "https://everydebtclock.com/api/daily.json")
PENNY = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=1&fields=record_date,tot_pub_debt_out_amt"
)
ISSUE_TITLE = "[EDC ALERT] US debt clock is behind Treasury"
LEGACY_ISSUE_TITLE = "US debt clock is behind Treasury"
REPO = os.environ.get("GITHUB_REPOSITORY", "hypergamedoteth/everydebtclock")
OWNER = os.environ.get("ISSUE_ASSIGNEE", "hypergamedoteth")
SWITCH_PATH = os.path.join(ROOT, "usclock", "PRODUCTION_SWITCH")
PRODUCTION_WORKFLOWS = ("refresh.yml", "us-production.yml")
PREVIEW_WORKFLOWS = ("preview.yml",)


def switch_is_on(path: str | None = None) -> bool:
    flag_path = path or SWITCH_PATH
    try:
        with open(flag_path, encoding="utf-8") as f:
            return f.read().strip() == "on"
    except OSError:
        return False


def target_name(switch_path: str | None = None) -> str:
    raw = os.environ.get("FRESHNESS_TARGET", "").strip().lower()
    if raw in {"", "auto"}:
        return "production" if switch_is_on(switch_path) else "preview"
    if raw not in {"preview", "production"}:
        raise SystemExit("FRESHNESS_TARGET must be preview, production, or auto")
    return raw


def target_url() -> str:
    if target_name() == "production":
        return PRODUCTION_DAILY
    return PREVIEW_DAILY


def watched_workflows() -> tuple[str, ...]:
    override = os.environ.get("FRESHNESS_WORKFLOW", "").strip()
    if override:
        return tuple(part.strip() for part in override.split(",") if part.strip())
    if target_name() == "production":
        return PRODUCTION_WORKFLOWS
    return PREVIEW_WORKFLOWS


def fetch_daily(url: str) -> dict:
    return get_json(url, timeout=30)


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
        title = issue.get("title") or ""
        if "pull_request" in issue:
            continue
        if title in {ISSUE_TITLE, LEGACY_ISSUE_TITLE}:
            return issue
    return None


def completed_runs(runs: list[dict]) -> list[dict]:
    return [
        r for r in runs
        if r.get("status") == "completed" and r.get("event") in {"schedule", "workflow_dispatch", "push"}
    ]


def production_refresh_failed(runs_by_workflow: dict[str, list[dict]]) -> bool:
    """True when the latest completed production refresh, on either workflow, failed."""
    latest = []
    for workflow in PRODUCTION_WORKFLOWS:
        done = completed_runs(runs_by_workflow.get(workflow) or [])
        if done:
            latest.append(done[0])
    if not latest:
        return False
    latest.sort(key=lambda r: r.get("created_at") or r.get("updated_at") or "", reverse=True)
    return latest[0].get("conclusion") == "failure"


def preview_refresh_failed(runs: list[dict]) -> bool:
    last = completed_runs(runs)[:2]
    return len(last) == 2 and all(r.get("conclusion") == "failure" for r in last)


def official_data_too_old(site_iso: str | None, today_iso: str | None) -> bool:
    """True when the published official date is more than 2 business days old."""
    if not site_iso or not today_iso:
        return True
    return business_days_behind(site_iso, today_iso) > 2


def today_et() -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def stale_from_signals(*, behind: int, refresh_failed: bool, total_mismatch: bool, official_too_old: bool = False) -> bool:
    return behind >= 1 or refresh_failed or total_mismatch or official_too_old


def fetch_workflow_runs(workflow: str) -> list[dict]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return []
    payload = gh("GET", f"/repos/{REPO}/actions/workflows/{workflow}/runs?per_page=8")
    return list(payload.get("workflow_runs") or [])


def refresh_failed() -> bool:
    workflows = watched_workflows()
    runs_by_workflow = {name: fetch_workflow_runs(name) for name in workflows}
    if target_name() == "production" or set(workflows) == set(PRODUCTION_WORKFLOWS):
        return production_refresh_failed(runs_by_workflow)
    preview_runs = runs_by_workflow.get(workflows[0], []) if workflows else []
    return preview_refresh_failed(preview_runs)


def report() -> dict:
    url = target_url()
    daily = fetch_daily(url)
    penny = get_json(PENNY, timeout=20)["data"][0]
    site = daily.get("treasury_record_date")
    newest = penny["record_date"]
    behind = business_days_behind(site, newest) if site else 99
    today = today_et()
    too_old = official_data_too_old(site, today)
    failed = refresh_failed()
    site_total = daily.get("total_debt_official_exact") or daily.get("total_debt_official")
    treasury_total = penny.get("tot_pub_debt_out_amt")
    total_mismatch = False
    if site == newest and site_total is not None and treasury_total is not None:
        total_mismatch = abs(float(site_total) - float(treasury_total)) >= 0.005
    stale = stale_from_signals(
        behind=behind,
        refresh_failed=failed,
        total_mismatch=total_mismatch,
        official_too_old=too_old,
    )
    return {
        "target": target_name(),
        "url": url,
        "site_date": site,
        "treasury_date": newest,
        "today_et": today,
        "official_age_business_days": business_days_behind(site, today) if site else 99,
        "official_data_too_old": too_old,
        "business_days_behind": behind,
        "refresh_failed": failed,
        "last_two_refresh_failed": failed,
        "watched_workflows": list(watched_workflows()),
        "total_mismatch": total_mismatch,
        "stale": stale,
        "built_at": daily.get("built_at") or daily.get("as_of"),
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
        f"- Official data age in business days: {info['official_age_business_days']}\n"
        f"- Official data more than 2 business days old: {info['official_data_too_old']}\n"
        f"- Watched workflows: {', '.join(info['watched_workflows'])}\n"
        f"- Refresh failed: {info['refresh_failed']}\n"
        f"- Same-date total mismatch: {info['total_mismatch']}\n"
        f"- Site built_at: {info['built_at']}\n"
        f"- Site official total: {info['site_total']}\n"
        f"- Treasury official total: {info['treasury_total']}\n\n"
        f"This issue is assigned to the repo owner so GitHub emails them. "
        f"Filter Gmail for the title prefix [EDC ALERT]. "
        f"It closes automatically when the site catches up and refreshes succeed."
    )
    if info["stale"]:
        if issue:
            gh(
                "PATCH",
                f"/repos/{REPO}/issues/{issue['number']}",
                {"title": ISSUE_TITLE, "body": body, "assignees": [OWNER]},
            )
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
        if info.get("official_data_too_old"):
            print("official data is more than 2 business days old", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
