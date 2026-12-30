"""US-only blocking checks. Every check is about the US figure."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from usclock.census import EXPECTED_POP
from usclock.model import D, per_person

DAY_MOVE_LIMIT = Decimal("250000000000")  # $250 billion; a dropped digit or bad join is larger
BACKTEST_THRESHOLD = 0.25


class CheckError(SystemExit):
    pass


def _fail(msg: str) -> None:
    raise CheckError(msg)


def run_checks(snap: dict, stored: dict | None = None, today: dt.date | None = None) -> None:
    today = today or dt.date.today()
    total = D(snap["total_debt_official"])
    public = D(snap["debt_held_public"])
    intra = D(snap["intragovernmental"])
    if public + intra != total:
        _fail(f"Debt to the Penny parts {public + intra} != total {total}")

    rec = dt.date.fromisoformat(snap["treasury_record_date"])
    if rec > today:
        _fail(f"Treasury record date {rec} is in the future (today {today})")
    if stored and stored.get("treasury_record_date"):
        prev = dt.date.fromisoformat(stored["treasury_record_date"])
        if rec < prev:
            _fail(f"Treasury record date {rec} is older than stored {prev}")
        if rec == prev and D(stored["total_debt_official"]) != total:
            # Same date with a revised total is allowed; revisions are logged by fetch.
            pass
        if rec > prev:
            move = (total - D(stored["total_debt_official"])).copy_abs()
            # Compare with the stored close, not a multi-day gap after a weekend.
            if move > DAY_MOVE_LIMIT:
                _fail(f"day-over-day change {move} exceeds sane bound {DAY_MOVE_LIMIT}")

    recent = snap.get("penny_recent") or []
    if len(recent) >= 2:
        a, b = recent[-2], recent[-1]
        move = (D(b["tot_pub_debt_out_amt"]) - D(a["tot_pub_debt_out_amt"])).copy_abs()
        if move > DAY_MOVE_LIMIT:
            _fail(
                f"Debt to the Penny moved {move} from {a['record_date']} to {b['record_date']}, "
                f"above the sane bound {DAY_MOVE_LIMIT}"
            )
        if D(b["debt_held_public_amt"]) + D(b["intragov_hold_amt"]) != D(b["tot_pub_debt_out_amt"]):
            _fail("latest Debt to the Penny row does not add up")

    dts = snap["dts_components"]
    subject = (
        D(dts["held_by_public"])
        + D(dts["intragovernmental"])
        + D(dts["other_subject"])
        - D(dts["not_subject"])
    )
    if subject != D(snap["debt_subject_to_limit"]):
        _fail(f"DTS components {subject} != debt subject to the limit {snap['debt_subject_to_limit']}")
    if snap.get("statutory_limit") is None or snap.get("debt_limit_headroom") is None:
        _fail("statutory limit or headroom is missing")
    headroom = D(snap["statutory_limit"]) - D(snap["debt_subject_to_limit"])
    if headroom != D(snap["debt_limit_headroom"]):
        _fail(f"headroom {snap['debt_limit_headroom']} != limit minus subject-to-limit {headroom}")

    pop = int(snap["census_population_official"])
    if pop != EXPECTED_POP:
        _fail(f"population {pop} is not Census Vintage 2026 {EXPECTED_POP}")
    expect_pp = per_person(total, pop)
    if D(snap["debt_per_person_official"]) != expect_pp:
        _fail(f"per person {snap['debt_per_person_official']} != total/population {expect_pp}")

    v = snap["validation"]
    if abs(v["last_error_pct"]) > BACKTEST_THRESHOLD:
        _fail(f"backtest last error {v['last_error_pct']}% exceeds {BACKTEST_THRESHOLD}%")
    if v["max_abs_error_pct"] > BACKTEST_THRESHOLD:
        _fail(f"backtest max error {v['max_abs_error_pct']}% exceeds {BACKTEST_THRESHOLD}%")

    # No country inputs belong in this snapshot.
    blob = str(snap).lower()
    for needle in ("imf_explain", "eurostat", "places.json", "switzerland", "estonia"):
        if needle in blob:
            _fail(f"US snapshot unexpectedly contains {needle}")
