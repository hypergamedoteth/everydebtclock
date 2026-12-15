"""The two US crossing estimates, each computed in one place.

Total public debt reaching $41 trillion uses the homepage clock: Treasury Debt
to the Penny close, the 90-day least-squares per-second rate, and that close's
t0. Debt subject to the limit reaching the statutory limit is
pipeline/debt_limit.py days_to_limit, from Daily Treasury Statement Table III-C.

They are different measures. Callers show the object returned here or the
days_to_limit object. They do not divide headroom or the gap to $41 trillion
by a rate of their own.
"""
import datetime as dt
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
TARGET_41 = 41 * 10 ** 12

FORTY_ONE_METHOD = (
    "Estimate, not a Treasury forecast. The homepage clock: Treasury Debt to the Penny close "
    "plus the 90-day least-squares per-second rate. The date is the America/Chicago calendar day "
    "when that line reaches $41 trillion. It is total public debt, not debt subject to the limit, "
    "and it is not the day the statutory limit would bind."
)


def hit_ts(base, rate, t0, target, freeze=None):
    """Unix time base + rate*(t-t0) reaches target. None if the rate will not get there, or a freeze binds first."""
    if not rate or rate <= 0 or base is None or base >= target:
        return None
    ts = t0 + (target - base) / rate
    if freeze and ts > freeze:
        return None
    return ts


def ct_day_label(ts):
    """America/Chicago calendar day, the date the $41 trillion pages and the daily feed share."""
    if not ts:
        return None
    # The crossing instant falls on this same calendar day in Eastern time.
    # One zone is printed so the $41 trillion date and the limit date use the same clock.
    return dt.datetime.fromtimestamp(ts, CT).strftime("%B %-d, %Y") + ", Central time"


def total_debt_41t(base, rate, t0, freeze=None):
    """The $41 trillion total-debt crossing, or None when the clock does not reach it."""
    ts = hit_ts(base, rate, t0, TARGET_41, freeze)
    if ts is None:
        return None
    day = dt.datetime.fromtimestamp(ts, CT).date()
    return {
        "date": day.isoformat(),
        "date_label": ct_day_label(ts),
        "timezone": "America/Chicago",
        "target_usd": TARGET_41,
        "method": FORTY_ONE_METHOD,
    }
