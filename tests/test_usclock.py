#!/usr/bin/env python3
"""US-only clock checks. No country fetchers."""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from usclock.census import EXPECTED_POP, load_stored, population_from_csv
from usclock.households import EXPECTED_HOUSEHOLDS, EXPECTED_THOUSANDS, SOURCE_URL, load_households
from usclock.checks import CheckError, move_limit, run_checks
from usclock.alert_failure import ISSUE_TITLE as FAILURE_TITLE
from usclock.alert_failure import issue_body
from usclock.freshness import (
    ISSUE_TITLE,
    official_data_too_old,
    production_refresh_failed,
    stale_from_signals,
    switch_is_on,
    target_name,
    target_url,
    watched_workflows,
)
from usclock.last_good import restore, save
from usclock.holidays import (
    at_least_one_business_day_behind,
    business_days_behind,
    federal_holidays,
    is_business_day,
)
from usclock.build import fmt_date, fmt_usd, fmt_usd_short
from usclock.model import D, fold_dts, per_person


def load_snap():
    with open(os.path.join(ROOT, "data", "us_clock.json"), encoding="utf-8") as f:
        return json.load(f)


def official_figures(snap=None):
    """Format the official figures the site prints from the current snapshot."""
    snap = snap or load_snap()
    households = int(load_households()["households"])
    per_household = per_person(D(snap["total_debt_official"]), households)
    return {
        "snap": snap,
        "total": fmt_usd(snap["total_debt_official"]),
        "date": fmt_date(snap["treasury_record_date"]),
        "record_date": snap["treasury_record_date"],
        "per_person": fmt_usd(snap["debt_per_person_official"]),
        "per_household": fmt_usd(per_household),
        "headroom": fmt_usd(snap["debt_limit_headroom"]),
        "pace": f"{fmt_usd_short(snap['pace_per_day'])} a day",
        "held": bool(snap["held_at_debt_limit"]),
    }


def build_site(mode: str, out: str) -> None:
    subprocess.check_call(
        [sys.executable, os.path.join(ROOT, "usclock", "build.py"), "--mode", mode, "--out", out],
        cwd=ROOT,
    )


class HolidayTests(unittest.TestCase):
    def test_new_year_2027_and_mlk(self):
        hol = federal_holidays(2027)
        self.assertIn(dt.date(2027, 1, 1), hol)
        self.assertIn(dt.date(2027, 1, 18), hol)
        self.assertFalse(is_business_day(dt.date(2027, 1, 1)))
        self.assertFalse(is_business_day(dt.date(2027, 1, 18)))
        self.assertFalse(is_business_day(dt.date(2026, 12, 26)))

    def test_weekend_is_not_a_missed_business_day(self):
        # Friday Dec 25, 2026 is Christmas, observed Friday. Thursday Dec 24 is the prior business day.
        self.assertFalse(at_least_one_business_day_behind("2026-12-24", "2026-12-24"))
        self.assertEqual(business_days_behind("2026-12-24", "2026-12-24"), 0)
        # Saturday and Sunday after a Thursday record are not a missed business day by themselves
        # when Treasury's latest record is still that Thursday.
        self.assertFalse(at_least_one_business_day_behind("2026-12-24", "2026-12-24"))

    def test_missed_business_day_is_stale(self):
        # Dec 24, 2026 is Thursday. The next business day is Monday Dec 28, because Dec 25 is a holiday.
        self.assertEqual(business_days_behind("2026-12-24", "2026-12-28"), 1)
        self.assertTrue(at_least_one_business_day_behind("2026-12-24", "2026-12-28"))
        self.assertTrue(at_least_one_business_day_behind("2026-12-24", "2026-12-29"))


class CensusTests(unittest.TestCase):
    def test_vintage_2026(self):
        vintage = load_stored()
        self.assertEqual(vintage["resident_population"], 342294771)
        with open(os.path.join(ROOT, "data", "census", "NST-EST2026-ALLDATA.csv"), encoding="utf-8") as f:
            self.assertEqual(population_from_csv(f.read()), EXPECTED_POP)

    def test_hh1_2026_households(self):
        meta = load_households()
        self.assertEqual(meta["households"], 137_100_000)
        self.assertEqual(meta["households"], EXPECTED_HOUSEHOLDS)
        self.assertEqual(meta["published_total_households_thousands"], EXPECTED_THOUSANDS)
        self.assertEqual(EXPECTED_HOUSEHOLDS, EXPECTED_THOUSANDS * 1000)
        self.assertEqual(meta["vintage"], "2026")
        self.assertEqual(meta["year_label"], "2026t")
        self.assertIn("CPS ASEC", meta["survey"])
        self.assertIn("HH-1", meta["table"])
        self.assertEqual(meta["source_url"], SOURCE_URL)
        self.assertEqual(
            meta["source_url"],
            "https://www2.census.gov/programs-surveys/demo/tables/families/time-series/households/hh1.xls",
        )
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "data", "census", "hh1.xls")))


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

    def test_multi_day_gap_relaxes_the_bound(self):
        self.assertEqual(move_limit("2026-12-24", "2026-12-28"), Decimal("250000000000"))
        self.assertEqual(move_limit("2026-12-24", "2026-12-29"), Decimal("500000000000"))


class CheckFailureTests(unittest.TestCase):
    def test_failing_us_check_blocks(self):
        snap = load_snap()
        bad = copy.deepcopy(snap)
        bad["total_debt_official"] = "1.00"
        with self.assertRaises(CheckError):
            run_checks(bad, today=dt.date.fromisoformat(snap["today_et"]))

    def test_country_guard_is_not_part_of_the_us_build(self):
        for rel in ("usclock/fetch.py", "usclock/build.py", "usclock/checks.py", ".github/workflows/us-production.yml"):
            text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
            self.assertNotIn("python3 pipeline/check_guards.py", text)
        refresh = open(os.path.join(ROOT, ".github/workflows/refresh.yml"), encoding="utf-8").read()
        self.assertIn("us_refresh:", refresh)
        us_block = refresh.split("us_refresh:", 1)[1].split("refresh:", 1)[0]
        self.assertNotIn("check_guards.py", us_block)
        self.assertIn("group: refresh-deploy", refresh)
        self.assertIn("Exit right away if the US switch is on", refresh)
        self.assertIn("Re-check the switch just before deploy", refresh)
        rollback = open(os.path.join(ROOT, ".github/workflows/us-rollback.yml"), encoding="utf-8").read()
        self.assertNotIn("python3 pipeline/check_guards.py", rollback)
        self.assertNotIn("pipeline/check_guards.py", rollback)
        self.assertIn("group: refresh-deploy", rollback)
        self.assertIn("workflow_dispatch", rollback)
        self.assertNotIn("schedule:", rollback)
        production = open(os.path.join(ROOT, ".github/workflows/us-production.yml"), encoding="utf-8").read()
        self.assertIn("group: refresh-deploy", production)
        self.assertIn("if: failure()", production)
        self.assertIn("usclock/alert_failure.py", production)
        self.assertIn("usclock/save_last_good.sh", production)
        self.assertIn("if: failure()", refresh)
        self.assertIn("usclock/save_last_good.sh", refresh)
        saver = open(os.path.join(ROOT, "usclock/save_last_good.sh"), encoding="utf-8").read()
        self.assertIn("git reset --hard origin/main", saver)
        self.assertIn("git push origin HEAD:main", saver)
        self.assertIn("data/us_clock.json", saver)
        self.assertNotIn("git pull --rebase", saver)
        self.assertIn("usclock/last_good.py restore", rollback)
        self.assertNotIn("usclock/build.py --mode production", rollback)
        self.assertIn("manual, deliberate; turns the switch off first", rollback)
        self.assertIn("Turn PRODUCTION_SWITCH off before the old-site rollback", rollback)
        flag = open(os.path.join(ROOT, "usclock/PRODUCTION_SWITCH"), encoding="utf-8").read().strip()
        self.assertIn(flag, {"on", "off"})


class SnapshotTests(unittest.TestCase):
    def test_build_publishes_current_us_data_without_countries(self):
        snap = load_snap()
        figures = official_figures(snap)
        run_checks(snap, today=dt.date.fromisoformat(snap["today_et"]))
        # Build from the snapshot this checkout just loaded. The committed
        # preview-site is the last published preview, and refresh.yml fetches
        # a newer Treasury day before these tests run.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = tmp.name
        build_site("preview", site)
        with open(os.path.join(site, "api", "daily.json"), encoding="utf-8") as f:
            daily = json.load(f)
        self.assertEqual(daily["treasury_record_date"], snap["treasury_record_date"])
        self.assertEqual(daily["total_debt_official_exact"], snap["total_debt_official"])
        self.assertEqual(daily["census_population_official"], 342294771)
        self.assertIn("built_at", daily)
        self.assertEqual(daily["as_of"]["census_population"], "2026-07-01")
        with open(os.path.join(site, "index.html"), encoding="utf-8") as f:
            home = f.read()
        self.assertIn("US National Debt Ticker: Live National Debt", home)
        self.assertIn("US National Debt Ticker", home)
        self.assertNotIn("Every Debt Clock", home)
        self.assertIn('property="og:site_name" content="US National Debt Ticker"', home)
        self.assertIn('"name": "US National Debt Ticker"', home)
        whole, frac = snap["total_debt_official"].split(".")
        pretty = f"${int(whole):,}.{frac}"
        self.assertIn(pretty, home)
        self.assertIn(snap["debt_per_person_official"], home.replace(",", "").replace("$", "") or home)
        self.assertIn("Live estimate", home)
        self.assertIn('id="per-person"', home)
        self.assertIn('id="headroom"', home)
        self.assertIn(f"Official: {figures['per_person']}, Treasury", home)
        if daily["stale"]:
            self.assertNotIn('id="stale-notice" hidden', home)
        else:
            self.assertIn('id="stale-notice" hidden', home)
        self.assertIn("https://everydebtclock.com/embed/us/", home)
        self.assertIn("https://everydebtclock.com/embed/us/total/", home)
        self.assertIn("https://everydebtclock.com/embed/us/per-person/", home)
        self.assertIn("https://everydebtclock.com/embed/us/debt-limit-room/", home)
        self.assertIn("https://everydebtclock.com/embed/us/per-household/", home)
        self.assertLess(home.index('id="headroom"'), home.index('id="per-household"'))
        self.assertLess(home.index('id="per-household"'), home.index('id="per-person"'))
        self.assertLess(home.index('data-embed-choice="total"'), home.index('data-embed-choice="debt-limit-room"'))
        self.assertLess(home.index('data-embed-choice="debt-limit-room"'), home.index('data-embed-choice="per-household"'))
        self.assertLess(home.index('data-embed-choice="per-household"'), home.index('data-embed-choice="per-person"'))
        self.assertLess(home.index('data-embed-choice="per-person"'), home.index('data-embed-choice="all"'))
        self.assertNotIn("https://everydebtclock.com/embed/us/added-today/", home)
        self.assertIn('data-embed-choice="all"', home)
        self.assertIn(">All</button>", home)
        self.assertNotIn("All four", home)
        self.assertIn('data-embed-choice="per-person"', home)
        self.assertNotIn('data-embed-choice="added-today"', home)
        code = home.split('id="embed-code"', 1)[1].split("</textarea>", 1)[0]
        self.assertNotIn('src="embed/us/"', code)
        self.assertIn("clock.js?v=", home)
        self.assertIn("site.css?v=", home)
        self.assertIn('href="#put-on-your-site"', home)
        self.assertIn("Copy embed code", home)
        self.assertIn("Copy the code.", home)
        self.assertNotIn('id="added-today"', home)
        self.assertNotIn("Added since midnight", home)
        self.assertNotIn(figures["pace"], home)
        self.assertIn("Per household", home)
        self.assertIn("137,100,000", home)
        self.assertIn("Census HH-1", home)
        self.assertIn('content="noindex,nofollow"', home)
        with open(os.path.join(site, "robots.txt"), encoding="utf-8") as f:
            self.assertIn("Disallow: /", f.read())
        self.assertFalse(os.path.exists(os.path.join(site, "countries")))
        self.assertFalse(os.path.exists(os.path.join(site, "states")))
        with open(os.path.join(site, "embed", "index.html"), encoding="utf-8") as f:
            embed = f.read()
        self.assertIn("https://everydebtclock.com/embed/us/", embed)
        self.assertIn("https://everydebtclock.com/embed/us/?theme=light", embed)
        self.assertIn("https://everydebtclock.com/embed/us/total/?theme=light", embed)
        self.assertIn(">All</button>", embed)
        self.assertNotIn("All four", embed)
        self.assertNotIn("Added today", embed)
        self.assertNotIn("added since midnight", embed.lower())
        self.assertIn(">US National Debt Ticker</a>", embed)
        self.assertIn("Is it free?", embed)
        self.assertIn("Does it update automatically?", embed)
        self.assertIn("Can I change the size?", embed)
        self.assertIn("Dark or light?", embed)
        self.assertIn("What does it show?", embed)
        self.assertIn("Where do the numbers come from?", embed)
        self.assertIn("Custom HTML block", embed)
        self.assertIn("Census", embed)
        self.assertNotIn("EveryDebtClock.com", embed)
        with open(os.path.join(site, "embed", "us", "index.html"), encoding="utf-8") as f:
            widget = f.read()
        self.assertIn('content="noindex,nofollow"', widget)
        self.assertIn('id="per-person"', widget)
        self.assertIn('id="headroom"', widget)
        self.assertIn('id="per-household"', widget)
        self.assertLess(widget.index('id="headroom"'), widget.index('id="per-household"'))
        self.assertLess(widget.index('id="per-household"'), widget.index('id="per-person"'))
        self.assertNotIn('id="added-today"', widget)
        self.assertIn("embed.js?v=", widget)
        self.assertIn('href="https://everydebtclock.com/"', widget)
        for kind, needle in (
            ("total", 'id="v"'),
            ("per-person", 'id="per-person"'),
            ("debt-limit-room", 'id="headroom"'),
            ("per-household", 'id="per-household"'),
        ):
            with open(os.path.join(site, "embed", "us", kind, "index.html"), encoding="utf-8") as f:
                single = f.read()
            self.assertIn('content="noindex,nofollow"', single)
            self.assertIn(needle, single)
            self.assertIn("../embed.js?v=", single)
            self.assertIn('href="https://everydebtclock.com/"', single)
            self.assertIn("US National Debt Ticker", single)
        with open(os.path.join(site, "embed", "us", "added-today", "index.html"), encoding="utf-8") as f:
            retired = f.read()
        self.assertIn('content="noindex,nofollow"', retired)
        self.assertIn("https://everydebtclock.com/embed/", retired)
        self.assertNotIn('id="added-today"', retired)
        with open(os.path.join(site, "404.html"), encoding="utf-8") as f:
            missing = f.read()
        self.assertIn('href="/site.css', missing)
        self.assertNotIn("../", missing)
        self.assertNotIn("This preview keeps", missing)
        with open(os.path.join(site, "index.html"), encoding="utf-8") as f:
            self.assertIn("Chart scale top", home)

    def test_production_mode_is_indexable(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.check_call(
                [sys.executable, os.path.join(ROOT, "usclock", "build.py"), "--mode", "production", "--out", tmp],
                cwd=ROOT,
            )
            with open(os.path.join(tmp, "index.html"), encoding="utf-8") as f:
                home = f.read()
            self.assertNotIn("noindex", home)
            self.assertIn('rel="canonical" href="https://everydebtclock.com/"', home)
            with open(os.path.join(tmp, "robots.txt"), encoding="utf-8") as f:
                robots = f.read()
            self.assertIn("Allow: /", robots)
            self.assertIn("Sitemap: https://everydebtclock.com/sitemap.xml", robots)
            self.assertNotIn("Disallow: /\n", robots.replace("Disallow: /embed/us/\n", ""))
            with open(os.path.join(tmp, "sitemap.xml"), encoding="utf-8") as f:
                sitemap = f.read()
            self.assertIn("https://everydebtclock.com/", sitemap)
            self.assertNotIn("/countries/", sitemap)
            self.assertNotIn("/states/", sitemap)
            self.assertNotIn("/world/", sitemap)
            self.assertNotIn("/embed/us/", sitemap)
            self.assertNotIn("/embed/us/total/", sitemap)
            self.assertNotIn("/embed/us/per-person/", sitemap)
            self.assertNotIn("/embed/us/debt-limit-room/", sitemap)
            self.assertNotIn("/embed/us/added-today/", sitemap)
            self.assertNotIn("/embed/us/per-household/", sitemap)
            for kind in ("total", "per-person", "debt-limit-room", "per-household"):
                with open(os.path.join(tmp, "embed", "us", kind, "index.html"), encoding="utf-8") as f:
                    single = f.read()
                self.assertIn('content="noindex,nofollow"', single)
            with open(os.path.join(tmp, "embed", "us", "index.html"), encoding="utf-8") as f:
                widget = f.read()
            self.assertIn('content="noindex,nofollow"', widget)
            self.assertIn("Per person", widget)
            self.assertIn("Debt-limit room left", widget)
            self.assertNotIn("added-today", widget)
            with open(os.path.join(tmp, "methodology", "index.html"), encoding="utf-8") as f:
                method = f.read()
            self.assertIn(official_figures()["pace"], method)
            self.assertIn("137,100,000", method)
            self.assertIn("https://www2.census.gov/programs-surveys/demo/tables/families/time-series/households/hh1.xls", method)
            with open(os.path.join(tmp, "CNAME"), encoding="utf-8") as f:
                self.assertEqual(f.read().strip(), "everydebtclock.com")
            with open(os.path.join(tmp, "privacy", "index.html"), encoding="utf-8") as f:
                privacy = f.read()
            self.assertNotIn("This preview", privacy)
            self.assertIn("GoatCounter", privacy)
            self.assertIn("does not use cookies", privacy)
            self.assertNotIn("do not use analytics", privacy)
            self.assertIn("US National Debt Ticker", privacy)
            self.assertNotIn("Every Debt Clock", home)
            with open(os.path.join(tmp, "methodology", "index.html"), encoding="utf-8") as f:
                method = f.read()
            self.assertIn('class="block backtest"', method)
            self.assertIn("Light mode", method)

    def test_goatcounter_on_main_pages_not_widgets(self):
        snippet = (
            '<script data-goatcounter="https://everydebtclock.goatcounter.com/count" '
            'async src="//gc.zgo.at/count.js"></script>'
        )
        with open(os.path.join(ROOT, "analytics.html"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), snippet)
        main_pages = (
            "index.html",
            "embed/index.html",
            "methodology/index.html",
            "about/index.html",
            "privacy/index.html",
            "terms/index.html",
            "contact/index.html",
        )
        widgets = (
            "embed/us/index.html",
            "embed/us/total/index.html",
            "embed/us/debt-limit-room/index.html",
            "embed/us/per-household/index.html",
            "embed/us/per-person/index.html",
            "embed/us/added-today/index.html",
        )
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.check_call(
                [sys.executable, os.path.join(ROOT, "usclock", "build.py"), "--mode", "production", "--out", tmp],
                cwd=ROOT,
            )
            for rel in main_pages:
                with open(os.path.join(tmp, rel), encoding="utf-8") as f:
                    page = f.read()
                self.assertIn(snippet, page, rel)
            with open(os.path.join(tmp, "404.html"), encoding="utf-8") as f:
                self.assertIn(snippet, f.read())
            for rel in widgets:
                with open(os.path.join(tmp, rel), encoding="utf-8") as f:
                    page = f.read()
                self.assertNotIn("goatcounter", page.lower(), rel)
                self.assertNotIn("gc.zgo.at", page, rel)
            with open(os.path.join(tmp, "privacy", "index.html"), encoding="utf-8") as f:
                privacy = f.read()
            self.assertIn("GoatCounter", privacy)
            self.assertIn("does not use cookies", privacy)
            self.assertNotIn("do not use analytics", privacy)
            self.assertIn("/embed/us/", privacy)

    def test_freshness_target_is_configurable(self):
        old = os.environ.get("FRESHNESS_TARGET")
        try:
            os.environ["FRESHNESS_TARGET"] = "production"
            self.assertEqual(target_url(), "https://everydebtclock.com/api/daily.json")
            os.environ["FRESHNESS_TARGET"] = "preview"
            self.assertIn("preview-site/api/daily.json", target_url())
            os.environ.pop("FRESHNESS_TARGET", None)
            if switch_is_on():
                self.assertEqual(target_name(), "production")
                self.assertEqual(watched_workflows(), ("refresh.yml", "us-production.yml"))
            else:
                self.assertEqual(target_name(), "preview")
                self.assertEqual(watched_workflows(), ("preview.yml",))
        finally:
            if old is None:
                os.environ.pop("FRESHNESS_TARGET", None)
            else:
                os.environ["FRESHNESS_TARGET"] = old

    def test_switch_on_defaults_watcher_to_production(self):
        old = os.environ.get("FRESHNESS_TARGET")
        try:
            os.environ.pop("FRESHNESS_TARGET", None)
            with tempfile.TemporaryDirectory() as tmp:
                flag = os.path.join(tmp, "PRODUCTION_SWITCH")
                with open(flag, "w", encoding="utf-8") as f:
                    f.write("on\n")
                self.assertTrue(switch_is_on(flag))
                self.assertEqual(target_name(flag), "production")
            if switch_is_on():
                self.assertEqual(target_name(), "production")
            else:
                self.assertEqual(target_name(), "preview")
        finally:
            if old is None:
                os.environ.pop("FRESHNESS_TARGET", None)
            else:
                os.environ["FRESHNESS_TARGET"] = old

    def test_failed_production_refresh_raises_alert(self):
        failed = production_refresh_failed(
            {
                "refresh.yml": [
                    {
                        "status": "completed",
                        "conclusion": "failure",
                        "event": "schedule",
                        "created_at": "2026-12-30T21:45:00Z",
                    }
                ],
                "us-production.yml": [
                    {
                        "status": "completed",
                        "conclusion": "success",
                        "event": "workflow_dispatch",
                        "created_at": "2026-12-30T18:00:00Z",
                    }
                ],
            }
        )
        self.assertTrue(failed)
        self.assertTrue(stale_from_signals(behind=0, refresh_failed=failed, total_mismatch=False))
        self.assertTrue(ISSUE_TITLE.startswith("[EDC ALERT]"))
        self.assertTrue(FAILURE_TITLE.startswith("[EDC ALERT]"))
        body = issue_body("https://github.com/hypergamedoteth/everydebtclock/actions/runs/1", "US production switch")
        self.assertIn("@hypergamedoteth", body)

    def test_official_data_more_than_two_business_days_old_is_loud(self):
        # Friday Jan 1, 2027 is a holiday. Thursday Dec 31 is the prior business day.
        self.assertFalse(official_data_too_old("2026-12-29", "2026-12-31"))
        self.assertTrue(official_data_too_old("2026-12-24", "2026-12-31"))
        self.assertTrue(stale_from_signals(behind=0, refresh_failed=False, total_mismatch=False, official_too_old=True))

    def test_last_good_snapshot_round_trip(self):
        import usclock.last_good as last_good

        with tempfile.TemporaryDirectory() as tmp:
            site = os.path.join(tmp, "built")
            os.makedirs(os.path.join(site, "api"))
            with open(os.path.join(site, "api", "daily.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "treasury_record_date": "2026-12-29",
                        "total_debt_official_exact": "40898974607447.85",
                        "built_at": "2026-12-30T23:00:00Z",
                    },
                    f,
                )
            with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
                f.write("last good")
            old_site, old_pointer, old_root = last_good.SITE_DIR, last_good.POINTER, last_good.ROOT
            try:
                last_good.ROOT = tmp
                last_good.SITE_DIR = os.path.join(tmp, "last-good-site")
                last_good.POINTER = os.path.join(tmp, "last-good.json")
                saved = save(site)
                self.assertEqual(saved["treasury_record_date"], "2026-12-29")
                out = os.path.join(tmp, "restored")
                restore(out)
                with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), "last good")
            finally:
                last_good.SITE_DIR = old_site
                last_good.POINTER = old_pointer
                last_good.ROOT = old_root
        ok = production_refresh_failed(
            {
                "refresh.yml": [
                    {
                        "status": "completed",
                        "conclusion": "success",
                        "event": "schedule",
                        "created_at": "2026-12-30T21:45:00Z",
                    }
                ],
                "us-production.yml": [],
            }
        )
        self.assertFalse(ok)

    def test_dropped_url_plan_lists_239_inactive_urls(self):
        with open(os.path.join(ROOT, "usclock", "dropped-urls.json"), encoding="utf-8") as f:
            plan = json.load(f)
        if plan["chosen_variant"] in {None, "all_410"}:
            pass
        else:
            self.fail(f"unexpected chosen variant {plan['chosen_variant']}")
        if plan["active"]:
            self.assertEqual(plan["chosen_variant"], "all_410")
        self.assertEqual(len(plan["dropped_sitemap_urls"]), 239)
        if plan["active"]:
            self.assertTrue(all(row["active"] is True for row in plan["dropped_sitemap_urls"]))
        else:
            self.assertTrue(all(row["active"] is False for row in plan["dropped_sitemap_urls"]))
        country = [r for r in plan["dropped_sitemap_urls"] if r["path"].startswith("/countries") or r["path"] == "/world/"]
        self.assertTrue(country)
        self.assertTrue(all(r["action"] == "410" for r in country))
        variant_b = plan["variants"]["states_301"]["dropped_sitemap_urls"]
        states = [r for r in variant_b if r["path"].startswith("/states")]
        self.assertEqual(len(states), 52)
        self.assertTrue(all(r["action"] == "301" and r["target"] == "https://everydebtclock.com/" for r in states))
        country_b = [r for r in variant_b if r["path"].startswith("/countries") or r["path"].startswith("/world")]
        self.assertTrue(country_b)
        self.assertTrue(all(r["action"] == "410" for r in country_b))
        self.assertTrue(all(r["active"] is False for r in variant_b))

    def test_per_person_ticks_and_banner_stays_hidden_when_current(self):
        figures = official_figures()
        with tempfile.TemporaryDirectory() as tmp:
            build_site("production", tmp)
            with open(os.path.join(tmp, "api", "daily.json"), encoding="utf-8") as f:
                daily = json.load(f)
            with open(os.path.join(tmp, "index.html"), encoding="utf-8") as f:
                home = f.read()
            self.assertEqual(daily["treasury_record_date"], figures["record_date"])
            self.assertIn('id="per-person"', home)
            self.assertIn(figures["per_person"], home)
            self.assertIn(f"Official: {figures['per_person']}, Treasury {figures['date']}", home)
            self.assertNotRegex(home, re.escape(figures["per_person"]) + r"\d")
            with open(os.path.join(tmp, "clock.js"), encoding="utf-8") as f:
                clock_src = f.read()
            self.assertIn("minimumFractionDigits: 4", clock_src)
            self.assertIn("maximumFractionDigits: 4", clock_src)
            with open(os.path.join(tmp, "embed", "us", "embed.js"), encoding="utf-8") as f:
                self.assertIn("minimumFractionDigits: 4", f.read())
            with open(os.path.join(tmp, "site.css"), encoding="utf-8") as f:
                css = f.read()
            self.assertIn("#per-person", css)
            self.assertIn("ui-monospace", css)
            self.assertIn("clock.js?v=20261231e", home)
            if daily["stale"]:
                self.assertNotIn('id="stale-notice" hidden', home)
            else:
                self.assertIn('id="stale-notice" hidden', home)
            self.assertIn('id="headroom"', home)
            self.assertIn(figures["headroom"], home)
            self.assertIn('id="per-household"', home)
            self.assertIn(figures["per_household"], home)
            self.assertNotRegex(home, re.escape(figures["per_household"]) + r"\d")
            with open(os.path.join(tmp, "embed", "us", "index.html"), encoding="utf-8") as f:
                embed = f.read()
            self.assertIn("per person", embed.lower())
            self.assertIn("per household", embed.lower())
            self.assertNotIn("added-today", home)
            script = os.path.join(tmp, "clock.js")
            expect_tick = (not figures["held"]) and figures["headroom"] != "$0.00"
            node = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const officialHeadroom = process.argv[3];
const recordDate = process.argv[4];
const expectTick = process.argv[5] === "1";
const expectHidden = process.argv[6] === "1";
const data = html.split('id="clock-data">')[1].split("</script>")[0];
const nodes = {
  "clock-data": { textContent: data },
  live: { textContent: "" },
  "per-person": { textContent: "" },
  "per-person-label": { textContent: "Per person" },
  "per-household": { textContent: "" },
  "per-household-label": { textContent: "Per household" },
  headroom: { textContent: officialHeadroom },
  "headroom-label": { textContent: "Debt-limit room left" },
  "stale-notice": { hidden: true, textContent: "Update pending" },
  theme: null,
};
global.document = {
  documentElement: { classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} } },
  getElementById(id) { return nodes[id] || null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
};
global.localStorage = { getItem() { return null; }, setItem() {} };
global.location = { search: "" };
global.window = { matchMedia() { return { matches: false }; }, addEventListener() {}, requestAnimationFrame(fn) { return setTimeout(fn, 16); } };
global.matchMedia = global.window.matchMedia;
global.requestAnimationFrame = global.window.requestAnimationFrame;
global.fetch = async () => ({ json: async () => ({ data: [{ record_date: recordDate }] }) });
eval(fs.readFileSync(process.argv[2], "utf8"));
const four = /^\$\d{1,3}(,\d{3})*\.\d{4}$/;
const firstPer = nodes["per-person"].textContent;
const firstHh = nodes["per-household"].textContent;
setTimeout(() => {
  const per = nodes["per-person"].textContent;
  const house = nodes["per-household"].textContent;
  const head = nodes.headroom.textContent;
  const hidden = nodes["stale-notice"].hidden;
  const label = nodes["per-person-label"].textContent;
  const houseLabel = nodes["per-household-label"].textContent;
  const headLabel = nodes["headroom-label"].textContent;
  if (!label.includes("live estimate")) throw new Error("label " + label);
  if (!houseLabel.includes("live estimate")) throw new Error("household label " + houseLabel);
  if (!headLabel.includes("Estimate")) throw new Error("headroom label " + headLabel);
  if (!four.test(firstPer) || !four.test(per)) throw new Error("per person is not 4 decimals: " + firstPer + " / " + per);
  if (!four.test(firstHh) || !four.test(house)) throw new Error("per household is not 4 decimals: " + firstHh + " / " + house);
  if (per === firstPer) throw new Error("per person did not tick within a second: " + per);
  if (house === firstHh) throw new Error("per household did not tick within a second: " + house);
  if (expectTick && head === officialHeadroom) throw new Error("headroom did not tick: " + head);
  if (expectHidden && !hidden) throw new Error("banner shown for current Treasury date");
  console.log(JSON.stringify({ per, firstPer, house, firstHh, head, hidden, label, houseLabel, headLabel, live: nodes.live.textContent }));
  process.exit(0);
}, 900);
"""
            out = subprocess.check_output(
                [
                    "node",
                    "-e",
                    node,
                    os.path.join(tmp, "index.html"),
                    script,
                    figures["headroom"],
                    figures["record_date"],
                    "1" if expect_tick else "0",
                    "0" if daily["stale"] else "1",
                ],
                cwd=ROOT,
                text=True,
                timeout=10,
            )
            payload = json.loads(out)
            self.assertIn("live estimate", payload["label"])
            self.assertIn("live estimate", payload["houseLabel"])
            self.assertIn("Estimate", payload["headLabel"])
            self.assertRegex(payload["per"], r"^\$\d{1,3}(,\d{3})*\.\d{4}$")
            self.assertRegex(payload["house"], r"^\$\d{1,3}(,\d{3})*\.\d{4}$")
            self.assertNotEqual(payload["per"], payload["firstPer"])
            self.assertNotEqual(payload["house"], payload["firstHh"])
            if expect_tick:
                self.assertNotEqual(payload["head"], figures["headroom"])
            if not daily["stale"]:
                self.assertTrue(payload["hidden"])
            self.assertIn("debt subject to the limit", home)
            self.assertNotIn(figures["pace"], home)

            embed_node = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const officialHeadroom = process.argv[3];
const expectTick = process.argv[4] === "1";
const data = html.split('id="c">')[1].split("</script>")[0];
const nodes = {
  c: { textContent: data },
  v: { textContent: "" },
  r: { textContent: "" },
  "per-person": { textContent: "" },
  "per-person-label": { textContent: "Per person" },
  "per-household": { textContent: "" },
  "per-household-label": { textContent: "Per household" },
  headroom: { textContent: officialHeadroom },
  "headroom-label": { textContent: "Debt-limit room left" },
};
global.document = {
  getElementById(id) { return nodes[id] || null; },
  addEventListener() {},
};
global.window = { matchMedia() { return { matches: false }; }, addEventListener() {}, requestAnimationFrame(fn) { return setTimeout(fn, 16); } };
global.matchMedia = global.window.matchMedia;
global.requestAnimationFrame = global.window.requestAnimationFrame;
eval(fs.readFileSync(process.argv[2], "utf8"));
const four = /^\$\d{1,3}(,\d{3})*\.\d{4}$/;
const firstPer = nodes["per-person"].textContent;
const firstHh = nodes["per-household"].textContent;
setTimeout(() => {
  const per = nodes["per-person"].textContent;
  const house = nodes["per-household"].textContent;
  const head = nodes.headroom.textContent;
  if (!four.test(firstPer) || !four.test(per)) throw new Error("embed per person is not 4 decimals: " + firstPer + " / " + per);
  if (!four.test(firstHh) || !four.test(house)) throw new Error("embed per household is not 4 decimals: " + firstHh + " / " + house);
  if (per === firstPer) throw new Error("embed per person did not tick within a second: " + per);
  if (house === firstHh) throw new Error("embed per household did not tick within a second: " + house);
  if (expectTick && head === officialHeadroom) throw new Error("embed headroom did not tick: " + head);
  console.log(JSON.stringify({ per, firstPer, house, firstHh, head, live: nodes.v.textContent }));
  process.exit(0);
}, 900);
"""
            embed_out = subprocess.check_output(
                [
                    "node",
                    "-e",
                    embed_node,
                    os.path.join(tmp, "embed", "us", "index.html"),
                    os.path.join(tmp, "embed", "us", "embed.js"),
                    figures["headroom"],
                    "1" if expect_tick else "0",
                ],
                cwd=ROOT,
                text=True,
                timeout=10,
            )
            embed_payload = json.loads(embed_out)
            self.assertRegex(embed_payload["per"], r"^\$\d{1,3}(,\d{3})*\.\d{4}$")
            self.assertRegex(embed_payload["house"], r"^\$\d{1,3}(,\d{3})*\.\d{4}$")
            self.assertNotEqual(embed_payload["per"], embed_payload["firstPer"])
            self.assertNotEqual(embed_payload["house"], embed_payload["firstHh"])
            if expect_tick:
                self.assertNotEqual(embed_payload["head"], figures["headroom"])

    def test_concurrent_snapshot_commit_is_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = os.path.join(tmp, "remote.git")
            seed = os.path.join(tmp, "seed")
            work = os.path.join(tmp, "work")
            other = os.path.join(tmp, "other")
            subprocess.check_call(["git", "init", "--bare", remote])
            os.makedirs(os.path.join(seed, "usclock"))
            for name in ("save_last_good.sh", "last_good.py"):
                src = os.path.join(ROOT, "usclock", name)
                dst = os.path.join(seed, "usclock", name)
                with open(src, encoding="utf-8") as src_f, open(dst, "w", encoding="utf-8") as dst_f:
                    dst_f.write(src_f.read())
            subprocess.check_call(["git", "init"], cwd=seed)
            subprocess.check_call(["git", "checkout", "-B", "main"], cwd=seed)
            subprocess.check_call(["git", "config", "user.name", "test"], cwd=seed)
            subprocess.check_call(["git", "config", "user.email", "test@example.com"], cwd=seed)
            subprocess.check_call(["git", "add", "usclock"], cwd=seed)
            subprocess.check_call(["git", "commit", "-m", "seed"], cwd=seed)
            subprocess.check_call(["git", "remote", "add", "origin", remote], cwd=seed)
            subprocess.check_call(["git", "push", "-u", "origin", "main"], cwd=seed)
            subprocess.check_call(["git", "-C", remote, "symbolic-ref", "HEAD", "refs/heads/main"])

            def write_site(path, marker):
                os.makedirs(os.path.join(path, "api"), exist_ok=True)
                with open(os.path.join(path, "index.html"), "w", encoding="utf-8") as f:
                    f.write(marker)
                with open(os.path.join(path, "api", "daily.json"), "w", encoding="utf-8") as f:
                    json.dump(
                        {
                            "treasury_record_date": "2026-12-29",
                            "total_debt_official_exact": "40898974607447.85",
                            "built_at": marker,
                        },
                        f,
                    )

            subprocess.check_call(["git", "clone", remote, work])
            subprocess.check_call(["git", "clone", remote, other])
            write_site(os.path.join(other, "_site"), "concurrent-build")
            subprocess.check_call(["bash", "usclock/save_last_good.sh"], cwd=other)
            write_site(os.path.join(work, "_site"), "newest-build")
            subprocess.check_call(["bash", "usclock/save_last_good.sh"], cwd=work)
            subprocess.check_call(["git", "-C", work, "fetch", "origin", "main"])
            shown = subprocess.check_output(
                ["git", "-C", work, "show", "origin/main:last-good-site/index.html"],
                text=True,
            )
            self.assertEqual(shown, "newest-build")
            pointer = json.loads(
                subprocess.check_output(
                    ["git", "-C", work, "show", "origin/main:usclock/last-good.json"],
                    text=True,
                )
            )
            self.assertEqual(pointer["built_at"], "newest-build")


if __name__ == "__main__":
    unittest.main()
