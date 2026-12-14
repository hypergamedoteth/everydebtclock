#!/usr/bin/env python3
"""Re-base of places/taiwan.json from the National Treasury Administration.

Primary file: open dataset D3-12F (central government debt outstanding, weekly; NT$100 million).
Column 2 = debts with a maturity of one year or more, column 3 = short-term debts. The hero is their sum.
That CSV often times out. The fallback is the Administration's own clock page, which lists the same
weekly rows in 億元 (NT$100 million): long-term, short-term, and the total.

The CSV also carries the population (Ministry of the Interior). The HTML page does not state a headcount,
so a fallback fetch leaves the population figure already in the file. The trend is the official change
over the latest twelve months (month-end observations). Never invents a number; any error leaves the file untouched."""
import csv, io, re, sys, datetime as dt, html as htmlmod
from place_util import *

CSV_URL = "https://nss.nta.gov.tw/nss/files/opendata/D3-12F.csv"
PAGE_URL = "https://www.nta.gov.tw/singlehtml/17?cntId=nta_7906_17"
# CSV first, then the treasury clock page. check_guards requires this list.
URLS = [CSV_URL, PAGE_URL]
YI = 10**8  # NT$100 million, which is one 億

def roc(s):
    s = s.strip(); return dt.date(int(s[:-4]) + 1911, int(s[-4:-2]), int(s[-2:])).isoformat()

def _from_csv():
    # One attempt. The file is the known timeout; three retries would burn the refresh budget before the page fallback.
    import urllib.request
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": BROWSER_UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=12) as r:
        raw = r.read()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))[1:]
    series, pops, parts = {}, {}, {}
    for r in rows:
        if len(r) < 4 or not r[0].strip().isdigit(): continue
        a, long_term, short, n = roc(r[0]), float(r[1]), float(r[2]), int(float(r[3]))
        series[a] = (long_term + short) * YI
        pops[a] = n
        parts[a] = (int(long_term * YI), int(short * YI), 0)
    if len(series) < 60: raise RuntimeError("csv series too short")
    return series, pops, parts, "csv"

def _yi(s):
    return int(s.replace(",", "")) * YI

def _from_page():
    raw = get(PAGE_URL, ua=BROWSER_UA, timeout=40)
    text = htmlmod.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text)
    pat = re.compile(r"截至(\d+)年(\d+)月(\d+)日.*?1年以上\s*([\d,]+).*?短期\s*([\d,]+).*?合計\s*([\d,]+)")
    series, parts = {}, {}
    for m in pat.finditer(text):
        day = dt.date(int(m.group(1)) + 1911, int(m.group(2)), int(m.group(3))).isoformat()
        long_term, short, total = _yi(m.group(4)), _yi(m.group(5)), _yi(m.group(6))
        series[day] = total
        # Older rows on the page sometimes differ by one 億, and one 2021 row by more.
        # The stated total is the published stock. The latest row's parts have to add up.
        parts[day] = (long_term, short, abs(long_term + short - total))
    if len(series) < 60: raise RuntimeError(f"clock page parsed {len(series)} rows")
    return series, {}, parts, "page"

def _load():
    errors = []
    for fn in (_from_csv, _from_page):
        try:
            return fn()
        except Exception as e:
            errors.append(f"{fn.__name__}: {e}")
    raise RuntimeError("taiwan not fetched; " + "; ".join(errors))

def build(p):
    series, pops, parts, how = _load()
    last = max(series)
    p = rebase(p, series, tol_days=14, hist_monthly=True)
    c = p["components"][0]
    long_term, short, gap = parts[last]
    if gap > YI:
        raise RuntimeError(f"{last}: long-term and short-term differ from the total by {gap}")
    c["breakdown"] = [{"label": "Debts with a maturity of one year or more", "value": long_term, "group": "Long-term"},
                      {"label": "Short-term debts", "value": short, "group": "Short-term"}]
    if how == "csv" and pops.get(last, 0) > 20_000_000 and last >= p["population"]["as_of"]:
        p["population"]["value"] = pops[last]
        p["population"]["as_of"] = last
    c["source_url"] = PAGE_URL
    c["source_locator"] = (f"National Treasury Administration clock page {PAGE_URL}, amounts in 億元 (NT$100 million). "
                           + ("Read from open dataset D3-12F because that CSV responded." if how == "csv"
                              else "The D3-12F CSV did not respond, so this row is the clock page. The page is the same weekly statement."))
    if how == "page":
        c["source_name"] = "National Treasury Administration, Ministry of Finance, central government debt outstanding (clock page, 億元)"
    p["next_update"] = "The National Treasury Administration updates the figure about weekly. This page re-bases to each new row on the next daily build. The open CSV is tried first; the clock page is the fallback when that file does not respond."
    return p

if __name__ == "__main__": sys.exit(run("taiwan", build))
