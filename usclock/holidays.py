"""US federal business-day calendar used for Treasury freshness."""
from __future__ import annotations

import calendar
import datetime as dt

# Observed-date holidays. Saturday holidays are observed Friday; Sunday holidays Monday.
_FIXED = ((1, 1), (6, 19), (7, 4), (11, 11), (12, 25))


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    d = dt.date(year, month, 1)
    d += dt.timedelta((weekday - d.weekday()) % 7)
    return d + dt.timedelta(7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> dt.date:
    d = dt.date(year, month, calendar.monthrange(year, month)[1])
    return d - dt.timedelta((d.weekday() - weekday) % 7)


def _observed(d: dt.date) -> dt.date:
    if d.weekday() == 5:
        return d - dt.timedelta(1)
    if d.weekday() == 6:
        return d + dt.timedelta(1)
    return d


def federal_holidays(year: int) -> set[dt.date]:
    out = {
        _nth_weekday(year, 1, 0, 3),   # Birthday of Martin Luther King, Jr.
        _nth_weekday(year, 2, 0, 3),   # Washington's Birthday
        _last_weekday(year, 5, 0),     # Memorial Day
        _nth_weekday(year, 9, 0, 1),   # Labor Day
        _nth_weekday(year, 10, 0, 2),  # Columbus Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
    }
    for month, day in _FIXED:
        out.add(_observed(dt.date(year, month, day)))
    # New Year's Day observed on Dec 31 of the prior year when Jan 1 is Saturday.
    ny_next = dt.date(year + 1, 1, 1)
    if ny_next.weekday() == 5:
        out.add(dt.date(year, 12, 31))
    return out


_CACHE: dict[int, set[dt.date]] = {}


def holidays_for(year: int) -> set[dt.date]:
    if year not in _CACHE:
        _CACHE[year] = federal_holidays(year)
    return _CACHE[year]


def is_business_day(d: dt.date) -> bool:
    return d.weekday() < 5 and d not in holidays_for(d.year) and d not in holidays_for(d.year + 1)


def next_business_day(d: dt.date) -> dt.date:
    d = d + dt.timedelta(1)
    while not is_business_day(d):
        d += dt.timedelta(1)
    return d


def previous_business_day(d: dt.date) -> dt.date:
    d = d - dt.timedelta(1)
    while not is_business_day(d):
        d -= dt.timedelta(1)
    return d


def business_days_behind(site_iso: str | None, newest_iso: str | None) -> int:
    """How many business days newest is after site. 0 if site is current or ahead."""
    if not site_iso or not newest_iso:
        return 0
    site = dt.date.fromisoformat(site_iso)
    newest = dt.date.fromisoformat(newest_iso)
    if newest <= site:
        return 0
    n = 0
    d = site
    while d < newest:
        d = next_business_day(d)
        if d <= newest:
            n += 1
        if n > 400:
            break
    return n


def at_least_one_business_day_behind(site_iso: str | None, newest_iso: str | None) -> bool:
    return business_days_behind(site_iso, newest_iso) >= 1
