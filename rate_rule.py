"""When an IMF year-to-year change is too large to draw as a live clock.

The stored IMF rate stays the arithmetic (end-2026 stock minus end-2025 stock,
divided by the seconds in 2026). The page ticks that rate unless the change is
more than 25% and it reverses or whipsaws the prior trend. A held clock stays
on the end-2025 stock. Both stocks stay labelled as IMF estimates. No capped
rate is substituted.

The prior trend is the change in the same dollar stock, general government
gross debt in current US dollars (GGXWDG_NGDP times NGDPD), from end-2024 to
end-2025. The end-2025 to end-2026 move reverses that trend when the two
changes have opposite signs. It whipsaws that trend when it keeps the same
sign and the new change, in percent, is more than twice the prior year's
change. A move over 25% that continues the prior trend, and is not more than
twice as large, is drawn as the usual straight line.
"""

EXTREME_ANNUAL = 0.25
WHIPSAW_MULTIPLE = 2

RULE = (
    "An IMF clock is held only when the change from the end-2025 stock to the end-2026 estimate "
    "is more than 25% and that move reverses or whipsaws the prior trend. The prior trend is the "
    "change in the same dollar stock from end-2024 to end-2025. Opposite signs are a reversal. "
    "The same sign is a whipsaw when the new change is more than twice the prior year's change, in percent. "
    "A larger change that continues the prior trend is still drawn. A held clock stays on the end-2025 stock "
    "and is labelled shown fixed. Both stocks are IMF estimates. No capped rate is substituted."
)


def annual_change(earlier, later):
    if not earlier or not later or earlier <= 0:
        return None
    return (later - earlier) / earlier


def decide(debt_2024, debt_2025, debt_2026, raw_rate):
    """Return the clock decision.

    held is true only when the end-2025 to end-2026 move is more than 25% and
    it reverses or whipsaws the end-2024 to end-2025 change. kind is
    "reversal", "whipsaw", or None. rate is 0 when held, otherwise the uncut
    IMF interpolation.
    """
    ann = annual_change(debt_2025, debt_2026)
    prior = annual_change(debt_2024, debt_2025)
    kind = None
    if ann is not None and abs(ann) > EXTREME_ANNUAL and prior not in (None, 0):
        if (ann > 0) != (prior > 0):
            kind = "reversal"
        elif abs(ann) > WHIPSAW_MULTIPLE * abs(prior):
            kind = "whipsaw"
    held = kind is not None
    how = "reverses" if kind == "reversal" else "whipsaws"
    because = ""
    if held:
        because = (f"the IMF change of {ann:+.1%} is more than 25% and it {how} the prior trend "
                   f"(end-2024 to end-2025 was {prior:+.1%})")
    elif ann is not None and abs(ann) > EXTREME_ANNUAL and prior not in (None, 0):
        because = (f"the IMF change of {ann:+.1%} is more than 25% and it continues the prior trend "
                   f"(end-2024 to end-2025 was {prior:+.1%})")
    return {
        "rate": 0.0 if held else float(raw_rate or 0),
        "ann": ann,
        "prior": prior,
        "kind": kind,
        "held": held,
        "because": because,
    }


def imf_clock_rate(debt_2025, debt_2026, raw_rate, debt_2024=None):
    """Return (rate_per_second, annual_change, held).

    held is true only when the year-to-year change is more than 25% and it
    reverses or whipsaws the prior trend. Pass the end-2024 dollar stock so
    that test can be made. Without it, a large change is not held.
    """
    d = decide(debt_2024, debt_2025, debt_2026, raw_rate)
    return d["rate"], d["ann"], d["held"]
