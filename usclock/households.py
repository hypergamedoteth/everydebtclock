"""Census HH-1 household count. The stored figure changes only after the spreadsheet is checked."""
from __future__ import annotations

import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META_PATH = os.path.join(ROOT, "data", "census", "households-2026.json")
XLS_PATH = os.path.join(ROOT, "data", "census", "hh1.xls")
EXPECTED_THOUSANDS = 137_100
EXPECTED_HOUSEHOLDS = 137_100_000
SOURCE_URL = "https://www2.census.gov/programs-surveys/demo/tables/families/time-series/households/hh1.xls"


def load_households() -> dict:
    with open(META_PATH, encoding="utf-8") as f:
        meta = json.load(f)
    if int(meta["published_total_households_thousands"]) != EXPECTED_THOUSANDS:
        raise SystemExit("stored HH-1 thousands do not match the verified 2026 total")
    if int(meta["households"]) != EXPECTED_HOUSEHOLDS:
        raise SystemExit("stored household count does not match HH-1 thousands times 1,000")
    if meta.get("source_url") != SOURCE_URL:
        raise SystemExit("stored household source URL is not the Census HH-1 spreadsheet")
    with open(XLS_PATH, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != meta.get("sha256"):
        raise SystemExit("committed HH-1 spreadsheet hash does not match households-2026.json")
    return meta
