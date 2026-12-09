"""Compact US debt-growth chart for the homepage.

Dollar points are Treasury fiscal-year-end totals already on the build (meta.debt_by_fy).
Presidential terms are the constitutional dates in pipeline/series.py. Bands alternate
between two neutral shades. Party is not shown. A narrow band keeps the name in the
SVG title (hover or tap) instead of a label that would collide.
"""
import datetime as dt
import html
import os
import sys

E = html.escape

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import series  # noqa: E402

# Short labels for the modern chart. Full names stay in the band title.
_SHORT = {
    "Franklin D. Roosevelt": "FDR",
    "Harry S. Truman": "Truman",
    "Dwight D. Eisenhower": "Eisenhower",
    "John F. Kennedy": "JFK",
    "Lyndon B. Johnson": "LBJ",
    "Richard Nixon": "Nixon",
    "Gerald Ford": "Ford",
    "Jimmy Carter": "Carter",
    "Ronald Reagan": "Reagan",
    "George H. W. Bush": "GHW Bush",
    "Bill Clinton": "Clinton",
    "George W. Bush": "GW Bush",
    "Barack Obama": "Obama",
    "Donald Trump": "Trump",
    "Joe Biden": "Biden",
}


def _day(s):
    return dt.date.fromisoformat(s)


def _short(name):
    return _SHORT.get(name, name.split()[-1])


def points_from(debt_by_fy, start_year=1940):
    """(date, amount) for fiscal years from start_year, oldest first."""
    rows = []
    for rec in debt_by_fy or []:
        year, day, amount = int(rec[0]), rec[1], float(rec[2])
        if year < start_year:
            continue
        rows.append((_day(day), amount, year))
    rows.sort(key=lambda r: r[0])
    return rows


def svg(debt_by_fy, start_year=1940):
    """SVG markup, or '' when the series is too short to draw."""
    series._chain_ok()
    pts = points_from(debt_by_fy, start_year)
    if len(pts) < 5:
        return ""
    W, H = 720, 320
    left, right, top, bottom = 44, 10, 14, 42
    x0, x1 = pts[0][0].toordinal(), pts[-1][0].toordinal()
    span = max(1, x1 - x0)
    ymax = max(p[1] for p in pts) * 1.06 or 1

    def x_of(day):
        o = min(x1, max(x0, day.toordinal()))
        return left + (o - x0) / span * (W - left - right)

    def y_of(amount):
        return top + (1 - amount / ymax) * (H - top - bottom)

    open_terms = {(t[0], t[1]) for t in series.TERMS if t[3] is None}
    bands = []
    for name, n, start, end in series.TERMS:
        a = _day(start)
        b = _day(end) if end else pts[-1][0]
        if b <= pts[0][0] or a >= pts[-1][0]:
            continue
        bands.append((name, n, a, b))
    fills = ("#1a2333", "#243044")
    band_svg = []
    for i, (name, n, a, b) in enumerate(bands):
        x = x_of(a)
        w = max(0.6, x_of(b) - x)
        if (name, n) in open_terms:
            title = f"{name}, term {n}, from {a.isoformat()} (still in office at the last year on this chart)"
        else:
            title = f"{name}, term {n}, {a.isoformat()} to {b.isoformat()}"
        label = _short(name) if w >= 34 else ""
        text = ""
        if label:
            text = (f'<text x="{x + w / 2:.1f}" y="{H - 16}" text-anchor="middle" fill="#c2ccda" '
                    f'font-size="10" font-family="sans-serif">{E(label)}</text>')
        band_svg.append(
            f'<g><title>{E(title)}</title>'
            f'<rect x="{x:.1f}" y="{top}" width="{w:.1f}" height="{H - top - bottom - 14:.1f}" fill="{fills[i % 2]}"/>'
            f'{text}</g>'
        )
    line = " ".join(f"{x_of(d):.1f},{y_of(v):.1f}" for d, v, _y in pts)
    y_label = _money(ymax / 1.06)
    y0_label = "$0"
    caption_year0, caption_year1 = pts[0][2], pts[-1][2]
    title = f"US national debt at fiscal year end, FY{caption_year0} to FY{caption_year1}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="us-growth-title">'
        f'<title id="us-growth-title">{E(title)}</title>'
        f'{"".join(band_svg)}'
        f'<polyline points="{line}" fill="none" stroke="#ff4d5e" stroke-width="2.4" stroke-linejoin="round"/>'
        f'<text x="{left}" y="{top + 11}" fill="#8a97ab" font-size="11" font-family="sans-serif">{E(y_label)}</text>'
        f'<text x="{left}" y="{H - bottom - 2}" fill="#8a97ab" font-size="11" font-family="sans-serif">{y0_label}</text>'
        f'<text x="{left}" y="{H - 4}" fill="#8a97ab" font-size="11" font-family="sans-serif">FY{caption_year0}</text>'
        f'<text x="{W - right}" y="{H - 4}" text-anchor="end" fill="#8a97ab" font-size="11" font-family="sans-serif">FY{caption_year1}</text>'
        f'</svg>'
    )


def _money(n):
    if n >= 1e12:
        return f"${n / 1e12:.0f}T"
    if n >= 1e9:
        return f"${n / 1e9:.0f}B"
    return f"${n:,.0f}"
