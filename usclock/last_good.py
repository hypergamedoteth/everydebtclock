#!/usr/bin/env python3
"""Save and restore the last successfully deployed US production build."""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_DIR = os.path.join(ROOT, "last-good-site")
POINTER = os.path.join(ROOT, "usclock", "last-good.json")


def pointer() -> dict:
    if not os.path.exists(POINTER):
        raise SystemExit("no last-good pointer; a successful production deploy has not saved a snapshot yet")
    with open(POINTER, encoding="utf-8") as f:
        return json.load(f)


def save(site: str) -> dict:
    daily_path = os.path.join(site, "api", "daily.json")
    if not os.path.isdir(site) or not os.path.exists(daily_path):
        raise SystemExit(f"cannot save last-good snapshot; missing built site at {site}")
    with open(daily_path, encoding="utf-8") as f:
        daily = json.load(f)
    if os.path.exists(SITE_DIR):
        shutil.rmtree(SITE_DIR)
    shutil.copytree(site, SITE_DIR)
    info = {
        "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "path": "last-good-site",
        "treasury_record_date": daily.get("treasury_record_date"),
        "total_debt_official_exact": daily.get("total_debt_official_exact") or daily.get("total_debt_official"),
        "built_at": daily.get("built_at"),
        "source": "successful production deploy",
    }
    with open(POINTER, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
        f.write("\n")
    return info


def restore(out: str) -> dict:
    info = pointer()
    src = os.path.join(ROOT, info.get("path") or "last-good-site")
    daily = os.path.join(src, "api", "daily.json")
    if not os.path.isdir(src) or not os.path.exists(daily):
        raise SystemExit("last-good snapshot is missing; refusing to rebuild from data/us_clock.json")
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(src, out)
    return info


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in {"save", "restore"}:
        raise SystemExit("usage: last_good.py save --site DIR | restore --out DIR")
    if sys.argv[1] == "save":
        site = sys.argv[sys.argv.index("--site") + 1] if "--site" in sys.argv else os.path.join(ROOT, "_site")
        print(json.dumps(save(site), indent=2))
        return
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "_site")
    print(json.dumps(restore(out), indent=2))


if __name__ == "__main__":
    main()
