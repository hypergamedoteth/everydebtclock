#!/usr/bin/env python3
"""Open or update the production-refresh failure issue.

Used by the US production workflows when the run itself fails.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

ISSUE_TITLE = "[EDC ALERT] US production refresh failed"
REPO = os.environ.get("GITHUB_REPOSITORY", "hypergamedoteth/everydebtclock")
OWNER = os.environ.get("ISSUE_ASSIGNEE", "hypergamedoteth")


def issue_body(run_url: str, workflow: str) -> str:
    return (
        f"@hypergamedoteth the US production refresh failed.\n\n"
        f"- Workflow: `{workflow}`\n"
        f"- Run: {run_url}\n\n"
        f"Filter Gmail for the title prefix [EDC ALERT]. "
        f"This issue stays open until a later production refresh succeeds."
    )


def gh(method: str, path: str, body: dict | None = None):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required to open the failure issue")
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com" + path,
        data=data,
        method=method,
        headers={
            "User-Agent": "everydebtclock-alert",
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


def open_or_update(run_url: str, workflow: str) -> None:
    body = issue_body(run_url, workflow)
    issue = find_issue()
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


def close_if_open() -> None:
    issue = find_issue()
    if not issue:
        print("no open production-refresh failure issue")
        return
    gh("POST", f"/repos/{REPO}/issues/{issue['number']}/comments", {"body": "A later production refresh succeeded. Closing."})
    gh("PATCH", f"/repos/{REPO}/issues/{issue['number']}", {"state": "closed"})
    print(f"closed issue #{issue['number']}")


def main():
    workflow = os.environ.get("GITHUB_WORKFLOW", "US production refresh")
    run_url = os.environ.get("GITHUB_RUN_URL") or (
        f"https://github.com/{REPO}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    )
    if "--dry-run" in sys.argv:
        print(json.dumps({"title": ISSUE_TITLE, "body": issue_body(run_url, workflow), "assignee": OWNER}, indent=2))
        return
    if "--close" in sys.argv:
        close_if_open()
        return
    open_or_update(run_url, workflow)


if __name__ == "__main__":
    main()
