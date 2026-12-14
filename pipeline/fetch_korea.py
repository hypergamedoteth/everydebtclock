#!/usr/bin/env python3
"""Monthly re-base of places/south-korea.json from the Ministry of Planning and Budget's (기획예산처) monthly "월간 재정동향" (Monthly Fiscal Trends) PDF,
section "5. 국가채무(중앙정부)": central government debt (중앙정부 채무), KRW trillion with one decimal, annual year-end rows and the current year's month-end rows.
Cross-checks: debt = government bonds + borrowings + Treasury obligations (국채 + 차입금 + 국고채무부담행위). Needs the `pypdf` package (pip install pypdf);
without it the file is left untouched. The trend is the official change over the closest available point to twelve months earlier (history accumulates from each report).
Never invents a number; any error leaves the file untouched (exit 0)."""
import json, re, sys, io, urllib.parse
from place_util import *

BASE = "https://www.mpb.go.kr"
# The old /web/main/bbs/b_0005/list path returns 404. Publications now live on this board.
# bbsCtgrySn 2607130043 is the 월간재정동향 category.
LIST = BASE + "/bbs/list.do?key=2607150044&bbsCtgrySn=2607130043"
T = 10**12
NUM = r"([\d,]+\.\d)"

def latest_pdf():
    """The newest 월간 재정동향 issue the publications board actually serves.

    The category list is the index. The citation is the issue page whose PDF
    was parsed, not the list, because an older issue cannot support a later
    month-end.
    """
    h = get(LIST, ua=BROWSER_UA)
    hrefs = []
    for m in re.finditer(r'href="(/bbs/view\.do\?key=2607150044(?:&amp;|&)pstSn=\d+[^"]*)"', h):
        href = m.group(1).replace("&amp;", "&")
        if href not in hrefs:
            hrefs.append(href)
    if not hrefs or "월간 재정동향" not in h:
        raise RuntimeError("no 월간 재정동향 row on the publications board")
    href = hrefs[0]
    q = urllib.parse.urlsplit(href)
    keep = urllib.parse.parse_qs(q.query)
    href = q.path + "?" + urllib.parse.urlencode({k: keep[k][0] for k in ("key", "pstSn") if k in keep})
    title = "월간 재정동향"
    view = get(BASE + href, ua=BROWSER_UA)
    title_m = re.search(r"월간 재정동향[^<]{0,40}", re.sub(r"<[^>]+>", " ", view))
    if title_m:
        title = re.sub(r"\s+", " ", title_m.group(0)).split("|")[0].strip()
    links = [u.replace("&amp;", "&") for u in re.findall(r'href="(/atch/download\.do\?[^"]+)"', view)]
    if not links:
        raise RuntimeError("publications row has no attachment")
    return title, BASE + href, links

def page_texts(pdf):
    import pypdf
    r = pypdf.PdfReader(io.BytesIO(pdf))
    for pg in r.pages: yield pg.extract_text() or ""

def parse(pdf):
    out = {}; ratio = None; d1 = None
    for t in page_texts(pdf):
        if "5. 국가채무(중앙정부)" in t and "중앙정부 채무" in t:
            for line in t.splitlines():
                m = re.match(r"^(20\d\d)(?:\.(\d{1,2}))?\s+" + NUM + r"\s+(?:" + NUM + r"|-)\s+" + NUM + r"\s+" + NUM + r"\s+" + NUM + r"\s+" + NUM + r"\s+" + NUM + r"\s+" + NUM + r"\s*$", line.strip())
                if not m: continue
                y = int(m.group(1)); mo = int(m.group(2)) if m.group(2) else 12
                f = lambda x: float(x.replace(",", ""))
                debt, gdp, bonds, kor, hou, fx, loans, obl = f(m.group(3)), (f(m.group(4)) if m.group(4) else None), f(m.group(5)), f(m.group(6)), f(m.group(7)), f(m.group(8)), f(m.group(9)), f(m.group(10))
                if abs(bonds + loans + obl - debt) > 0.35: raise RuntimeError(f"row {line!r}: components do not add up")
                out[month_end(y, mo)] = dict(debt=debt, gdp=gdp, bonds=bonds, kor=kor, hou=hou, fx=fx, loans=loans, obl=obl)
        if "국가채무(D1)" in t and "일반정부 부채(D2)" in t:
            for line in t.splitlines():
                m = re.match(r"^(20\d\d)\s+" + NUM + r"\s+" + NUM + r"\s*(?:\S.*)?$", line.strip())
                if m: d1 = (m.group(1), float(m.group(2).replace(",", "")), float(m.group(3)))
    if not out: raise RuntimeError("debt table not found")
    return out, d1

def row_ref(last):
    """The section 5 row label, '2026.8' for the August 31 stock."""
    y, m, _d = last.split("-")
    return f"{int(y)}.{int(m)}"

# Fact locators are rewritten in full on every run. A prefix must not be stacked
# onto whatever the file already says.
_FACT_TAIL = {
    "pctgdp": "section 5 table, GDP 대비 (%)",
    "d1": "section on 국가채무(D1)",
}

def apply_citation(p, title, view, last):
    """Point the component and its facts at one issue. A second call leaves the same strings."""
    c = p["components"][0]
    row = row_ref(last)
    c["source_url"] = view
    c["source_locator"] = f"{title}, section 5 table 국가채무(중앙정부), row {row}"
    for f in c.get("facts") or []:
        tail = _FACT_TAIL.get(f.get("key"))
        if tail is None and "mpb.go.kr" not in (f.get("source_url") or ""):
            continue
        f["source_url"] = view
        f["source_locator"] = f"{title}, {tail}" if tail else c["source_locator"]
    return p

def test_citation_idempotent():
    """Running the citation update twice must not stack the issue title or drop the row."""
    p = {"components": [{"source_url": "https://www.mpb.go.kr/bbs/list.do?key=1",
                         "source_locator": "old",
                         "facts": [
                             {"key": "pctgdp", "source_url": "https://www.mpb.go.kr/old", "source_locator": "월간 재정동향 10월호; section 5 table, GDP 대비 (%)"},
                             {"key": "d1", "source_url": "https://www.mpb.go.kr/old", "source_locator": "section on 국가채무(D1)"},
                         ]}]}
    title, view, last = "월간 재정동향 10월호", "https://www.mpb.go.kr/bbs/view.do?key=2607150044&pstSn=2610150008", "2026-08-31"
    apply_citation(p, title, view, last)
    once = json.loads(json.dumps(p))
    apply_citation(p, title, view, last)
    c = p["components"][0]
    if p != once:
        raise SystemExit("korea citation changed on the second run")
    if "row 2026.8" not in c["source_locator"]:
        raise SystemExit("korea citation dropped the row reference")
    if "10월호; 10월호" in json.dumps(p) or c["source_locator"].count("10월호") != 1:
        raise SystemExit("korea citation stacked the issue title")
    return p

def build(p):
    title, view, links = latest_pdf()
    got = None
    for l in links:
        pdf = get(BASE + l, ua=BROWSER_UA, raw=True)
        if pdf[:4] != b"%PDF": continue
        try: got = parse(pdf)
        except ImportError: raise RuntimeError("pypdf is not installed")
        break
    if not got: raise RuntimeError("no readable PDF in the latest report row")
    tab, d1 = got
    last = max(tab)
    c0 = p["components"][0]
    if last < c0["as_of"]:
        # The stored month is not in the newest PDF this board serves.
        print(f"korea: file as_of {c0['as_of']} is later than {title} (through {last}); correcting to that report")
        c0["history"] = [pair for pair in (c0.get("history") or []) if pair[0] <= last]
        c0["as_of"] = last
    p = rebase(p, {a: v["debt"] * T for a, v in tab.items()}, tol_days=200)
    apply_citation(p, title, view, last)
    c = p["components"][0]; v = tab[last]
    c["breakdown"] = [{"label": "Treasury bonds (국고채권)", "value": int(v["kor"] * T), "group": "Government bonds"},
                      {"label": "National housing bonds (국민주택채권)", "value": int(v["hou"] * T), "group": "Government bonds"},
                      {"label": "Foreign exchange stabilisation bonds (외평채권)", "value": int(v["fx"] * T), "group": "Government bonds"},
                      {"label": "Borrowings (차입금)", "value": int(v["loans"] * T), "group": "Borrowings and obligations"},
                      {"label": "Treasury obligations (국고채무부담행위)", "value": int(v["obl"] * T), "group": "Borrowings and obligations"}]
    bsum = sum(b["value"] for b in c["breakdown"])
    other = int(round(v["bonds"] * T)) - sum(b["value"] for b in c["breakdown"][:3])
    if abs(other) > 0.35 * T: raise RuntimeError("bond breakdown does not add up")
    ye = max((a for a in tab if a.endswith("-12-31") and tab[a]["gdp"] is not None), default=None)
    for f in c.get("facts", []):
        if f["key"] == "pctgdp" and ye: f.update(value=tab[ye]["gdp"], as_of=ye, kind="pct")
        if f["key"] == "d1" and d1: f.update(value=int(d1[1] * T), as_of=f"{d1[0]}-12-31", kind="usd",
                                             note=f.get("note", "").split(" The same year")[0] + f" The same year it was {d1[2]}% of GDP.")
    y, m = int(last[:4]), int(last[5:7]); ny, nm = (y + (m == 12), m % 12 + 1)
    p["next_update"] = (f"The {MONTHS[nm - 1]} {ny} month-end figure is expected in the Ministry's Monthly Fiscal Trends about six weeks after the month ends; "
                        "this page re-bases to it automatically on the next daily build after it appears.")
    return p

if __name__ == "__main__": sys.exit(run("south-korea", build))
