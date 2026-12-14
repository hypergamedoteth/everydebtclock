"""When an IMF year-to-year change is too large to draw as a live clock.

The stored IMF rate stays the arithmetic (end-2026 stock minus end-2025 stock,
divided by the seconds in 2026). What the page ticks is that rate only when the
change is 25% or less. Above that, the clock stays on the end-2025 stock and
both stocks are labelled IMF estimates.

25% is the same screen the world clock already uses when an official stock is
more than 25% away from the IMF end-2026 figure: a gap that large is not
extended as a daily pace. A cap would invent a rate the IMF did not publish.
"""

EXTREME_ANNUAL = 0.25

RULE = (
    "An IMF clock ticks only when the change from the end-2025 stock to the end-2026 estimate "
    "is 25% or less, up or down. A larger change stays on the end-2025 stock. Both stocks are "
    "shown and labelled as IMF estimates. The 25% line is the same screen the world clock uses "
    "when an official stock is more than 25% from the IMF figure. No capped rate is substituted."
)


def annual_change(debt_2025, debt_2026):
    if not debt_2025 or not debt_2026 or debt_2025 <= 0:
        return None
    return (debt_2026 - debt_2025) / debt_2025


def imf_clock_rate(debt_2025, debt_2026, raw_rate):
    """Return (rate_per_second, annual_change, held).

    held is True when the year-to-year change is more than 25% and the clock
    must stay on the end-2025 stock. raw_rate is the uncut IMF interpolation.
    """
    ann = annual_change(debt_2025, debt_2026)
    if ann is not None and abs(ann) > EXTREME_ANNUAL:
        return 0.0, ann, True
    return float(raw_rate or 0), ann, False
