"""Projection, DTS fold, per-person math, and the $41T estimate."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
CT = ZoneInfo("America/Chicago")
CENT = Decimal("0.01")
MILLION = Decimal("1000000")
TARGET_41T = Decimal("41000000000000")

CAT_PUBLIC = "Debt Held by the Public"
CAT_INTRA = "Intragovernmental Holdings"
CAT_NOT = "Debt Not Subject to Limit"
CAT_OTHER = "Other Debt Subject to Limit"
CAT_LIMIT = "Statutory Debt Limit"


def D(raw) -> Decimal:
    if raw is None or str(raw).strip().lower() in {"", "null", "none"}:
        return Decimal("0")
    return Decimal(str(raw)).quantize(CENT, rounding=ROUND_HALF_UP)


def money(d: Decimal | float | int | str) -> str:
    return f"{D(d):.2f}"


def eod_et(datestr: str) -> float:
    d = dt.date.fromisoformat(datestr)
    return dt.datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=ET).timestamp()


def ols_slope(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def window_90(rows: list[dict], latest_date: str) -> list[dict]:
    t_latest = eod_et(latest_date)
    return [r for r in rows if t_latest - eod_et(r["record_date"]) <= 90 * 86400]


def slope_for(rows: list[dict], field: str, latest_date: str) -> float:
    win = window_90(rows, latest_date)
    if len(win) < 20:
        raise SystemExit(f"need at least 20 Debt to the Penny rows for the 90-day slope, got {len(win)}")
    xs = [eod_et(r["record_date"]) for r in win]
    ys = [float(r[field]) for r in win]
    return ols_slope(xs, ys)


def fold_dts(rows: list[dict]) -> dict[str, dict]:
    by: dict[str, dict] = {}
    for r in rows:
        day = by.setdefault(
            r["record_date"],
            {
                "public": Decimal("0"),
                "intragov": Decimal("0"),
                "not_subject": Decimal("0"),
                "other": Decimal("0"),
                "limit": None,
                "limit_values": [],
                "not_parts": [],
                "other_parts": [],
            },
        )
        cat = r.get("debt_catg")
        v = D(r.get("close_today_bal")) * MILLION
        desc = r.get("debt_catg_desc") or ""
        if desc in ("", "null", "None"):
            desc = ""
        if cat == CAT_PUBLIC:
            day["public"] += v
        elif cat == CAT_INTRA:
            day["intragov"] += v
        elif cat == CAT_NOT:
            day["not_subject"] += v
            day["not_parts"].append((desc or "Debt not subject to limit", v))
        elif cat == CAT_OTHER:
            day["other"] += v
            day["other_parts"].append((desc or "Other debt subject to limit", v))
        elif cat == CAT_LIMIT:
            day["limit"] = v
            day["limit_values"].append(v)
    for day in by.values():
        day["subject"] = day["public"] + day["intragov"] + day["other"] - day["not_subject"]
        if day["limit"] is not None:
            day["headroom"] = day["limit"] - day["subject"]
        else:
            day["headroom"] = None
    return by


def latest_dts(rows: list[dict]) -> dict:
    by = fold_dts(rows)
    if not by:
        raise SystemExit("Daily Treasury Statement Table III-C returned no rows")
    last = max(by)
    day = dict(by[last])
    day["as_of"] = last
    return day


def per_person(total: Decimal, population: int) -> Decimal:
    return (D(total) / Decimal(population)).quantize(CENT, rounding=ROUND_HALF_UP)


def backtest(rows: list[dict], field: str = "tot_pub_debt_out_amt", n: int = 20) -> list[dict]:
    out = []
    if len(rows) < n + 21:
        raise SystemExit("not enough Debt to the Penny history for the backtest")
    for i in range(len(rows) - n, len(rows)):
        prev = rows[i - 1]
        win = window_90(rows[:i], prev["record_date"])
        if len(win) < 20:
            continue
        slope = ols_slope(
            [eod_et(r["record_date"]) for r in win],
            [float(r[field]) for r in win],
        )
        tp = eod_et(prev["record_date"])
        tn = eod_et(rows[i]["record_date"])
        proj = float(prev[field]) + slope * (tn - tp)
        official = float(rows[i][field])
        err = (proj - official) / official * 100
        out.append(
            {
                "from": prev["record_date"],
                "to": rows[i]["record_date"],
                "projected": round(proj, 2),
                "official": official,
                "error_pct": round(err, 4),
            }
        )
    return out


def crossing_41t(official: Decimal, record_date: str, rate_per_second: float) -> dict | None:
    if rate_per_second <= 0:
        return None
    remaining = TARGET_41T - D(official)
    if remaining <= 0:
        return {
            "already_crossed": True,
            "target_usd": money(TARGET_41T),
            "method": "Official total is already at or above $41 trillion.",
        }
    seconds = float(remaining) / rate_per_second
    t0 = eod_et(record_date)
    hit = dt.datetime.fromtimestamp(t0 + seconds, CT)
    return {
        "already_crossed": False,
        "target_usd": money(TARGET_41T),
        "date": hit.date().isoformat(),
        "date_label": hit.strftime("%B %-d, %Y"),
        "time_label": hit.strftime("%-I:%M %p") + " CT",
        "timezone": "America/Chicago",
        "method": (
            "Estimate, not a Treasury forecast. Latest Debt to the Penny close plus the "
            "90-day least-squares pace. This is total public debt, not debt subject to the limit."
        ),
    }


def project(official: Decimal, t0: float, rate_per_second: float, now: float, held: bool) -> Decimal:
    if held or now <= t0:
        return D(official)
    return D(official) + D(rate_per_second) * Decimal(str(now - t0))
