"""Census Vintage 2026 resident population. Vintage changes only after the file is checked."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os

from usclock.net import get_bytes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VINTAGE_PATH = os.path.join(ROOT, "data", "census", "vintage-2026.json")
CSV_PATH = os.path.join(ROOT, "data", "census", "NST-EST2026-ALLDATA.csv")
EXPECTED_POP = 342_294_771
EXPECTED_DATE = "2026-07-01"
SOURCE_URL = (
    "https://www2.census.gov/programs-surveys/popest/datasets/2020-2026/"
    "state/totals/NST-EST2026-ALLDATA.csv"
)


def load_stored() -> dict:
    with open(VINTAGE_PATH, encoding="utf-8") as f:
        vintage = json.load(f)
    if int(vintage["resident_population"]) != EXPECTED_POP:
        raise SystemExit(
            f"stored Census population {vintage['resident_population']} != verified {EXPECTED_POP}"
        )
    if vintage.get("population_date") != EXPECTED_DATE:
        raise SystemExit("stored Census date is not Jul 1, 2026")
    return vintage


def population_from_csv(text: str) -> int:
    rows = list(csv.DictReader(io.StringIO(text)))
    us = next(r for r in rows if r.get("SUMLEV") == "010" and r.get("NAME") == "United States")
    return int(us["POPESTIMATE2026"])


def verify_against_census_file(download: bool = True) -> dict:
    vintage = load_stored()
    if os.path.exists(CSV_PATH):
        local = open(CSV_PATH, encoding="utf-8").read()
        pop = population_from_csv(local)
        if pop != EXPECTED_POP:
            raise SystemExit(f"committed Census CSV population {pop} != {EXPECTED_POP}")
        digest = hashlib.sha256(local.encode("utf-8")).hexdigest()
        if vintage.get("sha256") and digest != vintage["sha256"]:
            raise SystemExit("committed Census CSV hash does not match vintage-2026.json")
    if download:
        raw = get_bytes(SOURCE_URL, timeout=45)
        pop = population_from_csv(raw.decode("utf-8"))
        if pop != EXPECTED_POP:
            raise SystemExit(
                f"Census file now reports {pop} for Jul 1, 2026; stored vintage is {EXPECTED_POP}. "
                "Do not switch silently."
            )
    return vintage
