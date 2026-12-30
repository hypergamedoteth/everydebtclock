#!/usr/bin/env python3
"""US-only clock checks. No country fetchers."""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import unittest
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from usclock.census import EXPECTED_POP, load_stored, population_from_csv
from usclock.checks import run_checks
from usclock.holidays import (
    at_least_one_business_day_behind,
    business_days_behind,
    federal_holidays,
    is_business_day,
)
from usclock.model import D, fold_dts, per_person


class HolidayTests(unittest.TestCase):
    def test_new_year_2027_and_mlk(self):
        hol = federal_holidays(2027)
        self.assertIn(dt.date(2027, 1, 1), hol)
        self.assertIn(dt.date(2027, 1, 18), hol)
        self.assertFalse(is_business_day(dt.date(2027, 1, 1)))
        self.assertFalse(is_business_day(dt.date(2027, 1, 18)))
        self.assertFalse(is_business_day(dt.date(2026, 12, 26)))  # Saturday

    def test_weekend_is_not_stale(self):
        # Friday record, checked on Saturday: Treasury has not published a newer business day.
        self.assertFalse(at_least_one_business_day_behind("2026-12-24", "2026-12-24"))
        self.assertEqual(business_days_behind("2026-12-24", "2026-12-28"), 1)
        self.assertTrue(at_least_one_business_day_behind("2026-12-24", "2026-12-29"))


class CensusTests(unittest.TestCase):
    def test_vintage_2026(self):
        vintage = load_stored()
        self.assertEqual(vintage["resident_population"], 342294771)
        csv_text = open(os.path.join(ROOT, "data", "census", "NST-EST2026-ALLDATA.csv"), encoding="utf-8").read()
        self.assertEqual(population_from_csv(csv_text), EXPECTED_POP)


class MathTests(unittest.TestCase):
    def test_per_person(self):
        total = Decimal("40898974607447.85")
        self.assertEqual(per_person(total, 342294771), Decimal("119484.66"))

    def test_dts_headroom_identity(self):
        rows = [
            {"record_date": "2026-12-29", "debt_catg": "Debt Held by the Public", "debt_catg_desc": "null", "close_today_bal": "33078156"},
            {"record_date": "2026-12-29", "debt_catg": "Intragovernmental Holdings", "debt_catg_desc": "null", "close_today_bal": "7820819"},
            {"record_date": "2026-12-29", "debt_catg": "Debt Not Subject to Limit", "debt_catg_desc": "Other Debt (-)", "close_today_bal": "474"},
            {"record_date": "2026-12-29", "debt_catg": "Debt Not Subject to Limit", "debt_catg_desc": "Unamortized Discount (-)", "close_today_bal": "200207"},
            {"record_date": "2026-12-29", "debt_catg": "Debt Not Subject to Limit", "debt_catg_desc": "Federal Financing Bank (-)", "close_today_bal": "3591"},
            {"record_date": "2026-12-29", "debt_catg": "Other Debt Subject to Limit", "debt_catg_desc": "Guaranteed Debt of Government Agencies", "close_today_bal": "0"},
            {"record_date": "2026-12-29", "debt_catg": "Statutory Debt Limit", "debt_catg_desc": "null", "close_today_bal": "41103996"},
        ]
        day = fold_dts(rows)["2026-12-29"]
        self.assertEqual(day["subject"], Decimal("40694703000000.00"))
        self.assertEqual(day["headroom"], Decimal("409293000000.00"))


class SnapshotTests(unittest.TestCase):
    def test_build_publishes_current_us_data_without_countries(self):
        snap_path = os.path.join(ROOT, "data", "us_clock.json")
        site = os.path.join(ROOT, "preview-site")
        self.assertTrue(os.path.exists(snap_path), "run python3 usclock/fetch.py first")
        snap = json.load(open(snap_path, encoding="utf-8"))
        run_checks(snap, today=dt.date.fromisoformat(snap["today_et"]))
        daily = json.load(open(os.path.join(site, "api", "daily.json"), encoding="utf-8"))
        self.assertEqual(daily["treasury_record_date"], snap["treasury_record_date"])
        self.assertEqual(daily["total_debt_official_exact"], snap["total_debt_official"])
        self.assertEqual(daily["census_population_official"], 342294771)
        self.assertIn("built_at", daily)
        self.assertIn("as_of", daily)
        self.assertEqual(daily["as_of"]["census_population"], "2026-07-01")
        home = open(os.path.join(site, "index.html"), encoding="utf-8").read()
        self.assertIn("US Debt Clock: Live National Debt", home)
        self.assertIn(snap["total_debt_official"].split(".")[0][:2], home.replace(",", ""))
        self.assertIn("Live estimate", home)
        self.assertNotIn("per household", home.lower())
        self.assertFalse(os.path.exists(os.path.join(site, "countries")))
        self.assertFalse(os.path.exists(os.path.join(site, "states")))
        # The new build path must not import country fetchers.
        fetch_src = open(os.path.join(ROOT, "usclock", "fetch.py"), encoding="utf-8").read()
        for needle in ("fetch_switzerland", "fetch_eurostat", "fetch_world", "places/"):
            self.assertNotIn(needle, fetch_src)


if __name__ == "__main__":
    unittest.main()
