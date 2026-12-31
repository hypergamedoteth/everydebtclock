#!/usr/bin/env python3
"""Fetch the three official US inputs and write data/us_clock.json.

Inputs:
  1. Treasury Debt to the Penny
  2. Daily Treasury Statement Table III-C
  3. Stored Census Vintage 2026 resident population
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import sys
from decimal import Decimal
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from usclock.census import verify_against_census_file
from usclock.households import load_households
from usclock.checks import run_checks
from usclock.holidays import at_least_one_business_day_behind
from usclock.net import fiscal
from usclock.model import (
    D,
    backtest,
    crossing_41t,
    eod_et,
    latest_dts,
    money,
    per_person,
    slope_for,
    window_90,
)

DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, "cache")
SNAPSHOT = os.path.join(DATA, "us_clock.json")
ET = ZoneInfo("America/New_York")
CT = ZoneInfo("America/Chicago")
PENNY_FIELDS = "record_date,tot_pub_debt_out_amt,debt_held_public_amt,intragov_hold_amt"
PENNY_API = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny"
)
DTS_API = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v1/accounting/dts/debt_subject_to_limit"
)


def _now():
    utc = dt.datetime.now(dt.timezone.utc)
    return utc, utc.astimezone(CT), utc.astimezone(ET)


def load_snapshot() -> dict | None:
    if not os.path.exists(SNAPSHOT):
        return None
    with open(SNAPSHOT, encoding="utf-8") as f:
        return json.load(f)


def fetch_penny_recent() -> list[dict]:
    rows = fiscal(
        "v2/accounting/od/debt_to_penny",
        sort="-record_date",
        **{"page[size]": 160, "fields": PENNY_FIELDS},
    )
    rows = sorted(rows, key=lambda r: r["record_date"])
    if not rows:
        raise SystemExit("Debt to the Penny returned no rows")
    return rows


def fetch_penny_full() -> list[dict]:
    rows = fiscal(
        "v2/accounting/od/debt_to_penny",
        full=True,
        sort="record_date",
        **{"page[size]": 10000, "fields": PENNY_FIELDS},
    )
    if not rows or rows[0]["record_date"] > "1993-04-01":
        raise SystemExit("Debt to the Penny history is shorter than the published series")
    return rows


def fetch_dts() -> list[dict]:
    latest = fiscal(
        "v1/accounting/dts/debt_subject_to_limit",
        sort="-record_date",
        **{"page[size]": 1, "fields": "record_date"},
    )
    if not latest:
        raise SystemExit("DTS Table III-C returned no rows")
    day = latest[0]["record_date"]
    # Pull a short window so a missing latest-day line is visible, then keep the latest date.
    start = (dt.date.fromisoformat(day) - dt.timedelta(days=21)).isoformat()
    rows = fiscal(
        "v1/accounting/dts/debt_subject_to_limit",
        full=True,
        filter=f"record_date:gte:{start}",
        sort="record_date,src_line_nbr",
        **{"page[size]": 1000},
    )
    if not rows:
        raise SystemExit("DTS Table III-C window returned no rows")
    return rows


def detect_revisions(stored: dict | None, recent: list[dict]) -> list[dict]:
    if not stored:
        return []
    prev = {r["record_date"]: r for r in stored.get("penny_recent") or []}
    changes = []
    for r in recent:
        old = prev.get(r["record_date"])
        if not old:
            continue
        for field in ("tot_pub_debt_out_amt", "debt_held_public_amt", "intragov_hold_amt"):
            if D(old[field]) != D(r[field]):
                changes.append(
                    {
                        "record_date": r["record_date"],
                        "field": field,
                        "was": money(old[field]),
                        "now": money(r[field]),
                    }
                )
    return changes


def write_daily_csv(full: list[dict], stamp: str) -> None:
    path = os.path.join(DATA, "us-debt-daily.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "record_date",
                "total_public_debt_outstanding_usd",
                "debt_held_by_the_public_usd",
                "intragovernmental_holdings_usd",
                "parts_equal_total",
                "parts_gap_usd",
                "source",
                "source_url",
                "attribution",
                "last_updated",
            ]
        )
        for r in full:
            total, pub, intra = D(r["tot_pub_debt_out_amt"]), D(r["debt_held_public_amt"]), D(r["intragov_hold_amt"])
            gap = (pub + intra - total).copy_abs()
            w.writerow(
                [
                    r["record_date"],
                    money(total),
                    money(pub),
                    money(intra),
                    "yes" if gap == 0 else "no",
                    money(gap) if gap else "",
                    "U.S. Department of the Treasury, Debt to the Penny",
                    "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny",
                    "Source: US National Debt Ticker (everydebtclock.com), from U.S. Treasury Debt to the Penny",
                    stamp,
                ]
            )
    payload = {
        "source": "U.S. Department of the Treasury, Debt to the Penny",
        "source_url": "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny",
        "last_updated": stamp,
        "rows": [
            {
                "record_date": r["record_date"],
                "total": money(r["tot_pub_debt_out_amt"]),
                "held_by_public": money(r["debt_held_public_amt"]),
                "intragovernmental": money(r["intragov_hold_amt"]),
            }
            for r in full
        ],
    }
    with open(os.path.join(DATA, "us-debt-daily.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f)


def write_validation(bt: list[dict], stamp: str) -> dict:
    path = os.path.join(DATA, "us_validation_log.csv")
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(
                [
                    "built_at",
                    "ticker",
                    "mode",
                    "from_date",
                    "to_date",
                    "projected",
                    "official",
                    "error_pct",
                    "flag",
                    "threshold_pct",
                ]
            )
        for row in bt:
            flag = abs(row["error_pct"]) > 0.25
            w.writerow(
                [
                    stamp,
                    "debt_total",
                    "backtest",
                    row["from"],
                    row["to"],
                    f"{row['projected']:.2f}",
                    f"{row['official']:.2f}",
                    f"{row['error_pct']:.4f}",
                    flag,
                    "0.25",
                ]
            )
    abs_err = [abs(r["error_pct"]) for r in bt]
    return {
        "n": len(bt),
        "mean_abs_error_pct": round(sum(abs_err) / len(abs_err), 4),
        "max_abs_error_pct": round(max(abs_err), 4),
        "last_error_pct": bt[-1]["error_pct"],
        "threshold_pct": 0.25,
        "rows": bt,
    }


def build_snapshot(download_census: bool = True) -> dict:
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    utc, now_ct, now_et = _now()
    stored = load_snapshot()
    census = verify_against_census_file(download=download_census)
    households = load_households()
    recent = fetch_penny_recent()
    full = fetch_penny_full()
    dts_rows = fetch_dts()
    latest = recent[-1]
    dts = latest_dts(dts_rows)
    revisions = detect_revisions(stored, recent)
    pop = int(census["resident_population"])
    total = D(latest["tot_pub_debt_out_amt"])
    public = D(latest["debt_held_public_amt"])
    intra = D(latest["intragov_hold_amt"])
    rate = slope_for(recent, "tot_pub_debt_out_amt", latest["record_date"])
    t0 = eod_et(latest["record_date"])
    held = bool(dts.get("limit") is not None and dts["subject"] >= dts["limit"])
    bt = backtest(recent)
    stamp = now_ct.isoformat(timespec="seconds")
    validation = write_validation(bt, stamp)
    write_daily_csv(full, now_ct.date().isoformat())
    win = window_90(recent, latest["record_date"])
    treasury_latest = latest["record_date"]
    snap = {
        "built_at": stamp,
        "built_at_utc": utc.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "fetched_at": stamp,
        "inputs": {
            "debt_to_penny": {
                "as_of": treasury_latest,
                "source": "U.S. Treasury, Debt to the Penny",
                "source_url": "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny",
                "source_api": PENNY_API,
            },
            "dts_table_iiic": {
                "as_of": dts["as_of"],
                "source": "U.S. Treasury, Daily Treasury Statement, Table III-C",
                "source_url": "https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/debt-subject-to-limit",
                "source_api": DTS_API,
            },
            "census_population": {
                "as_of": census["population_date"],
                "vintage": "Census Vintage 2026 (NST-EST2026)",
                "released": census["released"],
                "resident_population": pop,
                "source": census["source_name"],
                "source_url": census["source_url"],
            },
            "census_households": {
                "as_of": households["vintage"],
                "vintage": "CPS ASEC 2026, Table HH-1",
                "released": households["released"],
                "households": int(households["households"]),
                "published_thousands": int(households["published_total_households_thousands"]),
                "source": households["source_name"],
                "source_url": households["source_url"],
                "table_url": households["table_url"],
            },
        },
        "treasury_record_date": treasury_latest,
        "total_debt_official": money(total),
        "debt_held_public": money(public),
        "intragovernmental": money(intra),
        "t0": t0,
        "rate_per_second": rate,
        "pace_per_day": rate * 86400,
        "held_at_debt_limit": held,
        "window": {"from": win[0]["record_date"], "to": win[-1]["record_date"], "n": len(win)},
        "debt_subject_to_limit": money(dts["subject"]),
        "statutory_limit": money(dts["limit"]) if dts.get("limit") is not None else None,
        "debt_limit_headroom": money(dts["headroom"]) if dts.get("headroom") is not None else None,
        "dts_record_date": dts["as_of"],
        "dts_components": {
            "held_by_public": money(dts["public"]),
            "intragovernmental": money(dts["intragov"]),
            "other_subject": money(dts["other"]),
            "not_subject": money(dts["not_subject"]),
            "not_parts": [[n, money(v)] for n, v in dts["not_parts"]],
            "other_parts": [[n, money(v)] for n, v in dts["other_parts"]],
        },
        "census_population_official": pop,
        "census_population_date": census["population_date"],
        "census_population_vintage": "Census Vintage 2026 (NST-EST2026)",
        "debt_per_person_official": money(per_person(total, pop)),
        "census_households_official": int(households["households"]),
        "census_households_vintage": "CPS ASEC 2026, Table HH-1",
        "debt_per_household_official": money(per_person(total, int(households["households"]))),
        "crossing_41t": crossing_41t(total, treasury_latest, rate),
        "validation": validation,
        "revisions": revisions,
        "penny_recent": recent,
        "stale_at_build": False,
        "today_et": now_et.date().isoformat(),
    }
    # stale at build compares this record with Treasury's latest available record (the same fetch).
    snap["stale_at_build"] = at_least_one_business_day_behind(treasury_latest, treasury_latest)
    run_checks(snap, stored=stored, today=now_et.date())
    with open(SNAPSHOT, "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=2)
    with open(os.path.join(CACHE, "us_penny_recent.json"), "w", encoding="utf-8") as f:
        json.dump({"fetched": stamp, "rows": recent}, f)
    print(
        f"US clock {treasury_latest} total {money(total)} "
        f"headroom {snap['debt_limit_headroom']} per person {snap['debt_per_person_official']}"
    )
    if revisions:
        print(f"Treasury revisions detected: {len(revisions)}")
    return snap


def main():
    download = "--offline-census" not in sys.argv
    build_snapshot(download_census=download)


if __name__ == "__main__":
    main()
