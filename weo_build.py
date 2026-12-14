"""World Government Debt Clock (/world/#imf) and IMF estimate country clocks.

Reads data/world_weo_debt.json (pipeline/fetch_world.py). The panel is every IMF economy with a positive
2025 and 2026 general-government gross debt stock: GGXWDG_NGDP / 100 × NGDPD, in current US dollars.
The ticker runs from the end-2025 stock at 2026-01-01 00:00 UTC to the end-2026 stock at 2027-01-01 00:00 UTC.

Economies that already have an official clock keep that page. This module adds pages only for the rest.
The United States stays on the Treasury clock; the IMF figure appears only on the world government debt page.
Called from build.py.
"""
import datetime as dt
import json
import os
import html

import country_profile as cp
import explore as ex
import places_build as pb
import world_build

ISO2 = dict(world_build.ISO3)
ISO2["EL"] = "GRC"

E = html.escape
RATIO_URL = "https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO"
GDP_URL = "https://www.imf.org/external/datamapper/NGDPD@WEO"
SRC = ('Source: IMF World Economic Outlook, October 2026. General government gross debt is GGXWDG_NGDP '
       '(percent of GDP) times NGDPD (GDP in current US dollars).')

def load(R):
    path = f"{R}/data/world_weo_debt.json"
    if not os.path.exists(path): return None
    return json.load(open(path))

def _t0(D):
    return dt.datetime.fromisoformat(D["anchor"]).timestamp()

def _now(debt_2025, rate, now, t0):
    return debt_2025 + rate * (now - t0)

def _money0(x):
    return ("−" if x < 0 else "") + f"${abs(x):,.0f}"

def _money(x):
    ax = abs(x)
    s = "−" if x < 0 else ""
    if ax >= 1e12: return s + f"${ax/1e12:,.2f} trillion"
    if ax >= 1e9: return s + f"${ax/1e9:,.2f} billion"
    if ax >= 1e6: return s + f"${ax/1e6:,.2f} million"
    return _money0(x)

def _signed(x):
    """Signed amount with the sign before the dollar symbol. Small rates keep extra digits so a tiny clock is not shown as zero."""
    if x == 0: return "$0"
    sign = "+" if x > 0 else "−"
    ax = abs(x)
    if ax >= 1e12: body = f"${ax/1e12:,.2f} trillion"
    elif ax >= 1e9: body = f"${ax/1e9:,.2f} billion"
    elif ax >= 1e6: body = f"${ax/1e6:,.2f} million"
    elif ax >= 100: body = f"${ax:,.0f}"
    elif ax >= 1: body = f"${ax:,.2f}"
    else: body = f"${ax:.4f}"
    return sign + body

def _src_html():
    return (f'<p class="src">{E(SRC)} <a href="{RATIO_URL}" rel="noopener">GGXWDG_NGDP</a>'
            f' · <a href="{GDP_URL}" rel="noopener">NGDPD</a>.</p>')

def _faq_ld(pairs):
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}
    return '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>"

def _dataset_ld(name, desc, url):
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": name, "description": desc, "url": url,
          "isAccessibleForFree": True, "creator": {"@type": "Organization", "name": "Every Debt Clock", "url": "https://everydebtclock.com/"},
          "isBasedOn": [RATIO_URL, GDP_URL], "temporalCoverage": "2025/2026"}
    return '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>"

CSS = """th[data-k]{cursor:pointer}th[data-dir="desc"]::after{content:" ↓"}th[data-dir="asc"]::after{content:" ↑"}
.src{font-size:14px}.faq h3{font-size:16px;margin:16px 0 4px}.faq p{margin:0 0 8px}
.spark{width:100%;max-width:360px;height:52px;color:var(--amber);display:block;margin:8px 0 12px}
.hero h1.figline{font-size:15px;font-weight:650;line-height:1.45;margin:8px 0 12px;max-width:40rem;letter-spacing:0}
.dchart{width:100%;max-width:720px;height:auto;background:#121925;border-radius:12px;display:block;margin:8px 0 12px}
.legend-line,caption.legend-line{font-size:13px;color:var(--mut);text-align:left;caption-side:bottom;padding-top:6px}
table.wt tr.proj td{color:#8ec5ff}table.wt tr.est td{color:var(--amber)}
@media (max-width:640px){.hero .trio{grid-template-columns:1fr}.hero .trio .num{font-size:18px}}
"""

TICK = """<script>(function(){const nf0=new Intl.NumberFormat('en-US',{maximumFractionDigits:0}),nf2=new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const H=document.getElementById('t-total'),B=+H.dataset.b,R=+H.dataset.r,T0=+H.dataset.t,hv=document.getElementById('hv'),hs=document.getElementById('hs'),pp=document.getElementById('pp-person'),OPENED=Date.now()/1000;
const tot=t=>B+R*(t-T0);(function f(){const t=Date.now()/1000,x=tot(t),coarse=H.dataset.coarse==='1',money=(x<0?'−':'')+'$'+nf0.format(Math.abs(x));
if(!coarse){const hk=document.querySelector('.k[data-live]');if(hk)hk.textContent=hk.dataset.live;hv.textContent=money;
if(pp&&pp.dataset.pp){const n=x/+pp.dataset.pp,a=Math.abs(n);pp.textContent=(n<0?'−':'')+'$'+(a>=100?nf0:nf2).format(a);}}
const hp=document.getElementById('hp');if(hp)hp.textContent=money;
if(hs&&!coarse)hs.textContent=(R<0?'−':'+')+'$'+nf0.format(Math.abs(R*(t-OPENED)));requestAnimationFrame(f)})();
const table=document.getElementById('debt-table');if(!table)return;const tb=table.tBodies[0];
table.querySelectorAll('th[data-k]').forEach(function(th){th.addEventListener('click',function(){const dir=th.dataset.dir==='asc'?'desc':'asc',k=th.dataset.k;
table.querySelectorAll('th[data-k]').forEach(function(h){delete h.dataset.dir});th.dataset.dir=dir;
const rows=[].slice.call(tb.rows);rows.sort(function(a,b){const av=a.dataset[k],bv=b.dataset[k],an=+av,bn=+bv;
const c=(av!==''&&bv!==''&&!isNaN(an)&&!isNaN(bn))?an-bn:String(av).localeCompare(String(bv));return dir==='asc'?c:-c});
rows.forEach(function(r){tb.appendChild(r)})})})})()</script>"""

def _pool(places, economies):
    """Official places plus one record per new IMF clock, so related links can see both."""
    extra = [{"slug": e["slug"], "kind": "country", "name": e["name"], "weo": True, "region": e.get("region") or ""}
             for e in economies if e["clock"] == "weo"]
    return list(places) + extra

def _gdp(economies):
    out = {e["slug"]: e["gdp_2026_usd"] / 1e9 for e in economies}
    for slug, v in (pb.GDP_BY_SLUG or {}).items():
        out.setdefault(slug, v or 0)
    return out

def _related(pool, gdp, cur):
    items = ex.pick_related(pool, lambda p: {"total": 0}, cur=cur, gdp=gdp)
    urls = [u for _, u, _ in items]
    self = f'countries/{cur["slug"]}/'
    if len(items) != 3 or len(set(urls)) != 3 or self in urls:
        raise SystemExit(f"related clocks: {cur['slug']} -> {items}")
    return ex.related_html("../../", items)

def _stable_stamp(D):
    """Date the IMF file was read. A rebuild that does not change that file keeps the same line."""
    fetched = D.get("fetched") or ""
    try:
        return dt.date.fromisoformat(fetched).strftime("%b %-d, %Y")
    except ValueError:
        return fetched or "the stored IMF file"

def _annotate(economies):
    for i, e in enumerate(sorted(economies, key=lambda x: (-x["debt_2026_usd"], x["name"])), 1):
        e["rank_debt"] = i
    for i, e in enumerate(sorted(economies, key=lambda x: (-x["ratio_2026"], x["name"])), 1):
        e["rank_ratio"] = i

def _jump_note(e):
    """A one-year IMF move large enough to flag, without dropping the economy."""
    r25, r26 = e["ratio_2025"], e["ratio_2026"]
    bits = []
    if abs(r26 - r25) >= 20:
        bits.append(f"the debt ratio moves from {r25:.2f}% in 2025 to {r26:.2f}% in 2026")
    if r25 > 0 and r26 > 0 and (r26 / r25 >= 2 or r25 / r26 >= 2):
        bits.append(f"the ratio changes by a factor of {max(r26 / r25, r25 / r26):.1f}")
    if not bits:
        return ""
    return ("The IMF series jumps: " + "; ".join(bits) + ". "
            "A one-year move this large can include exchange rates, a GDP revision, or a break in the series, not only new borrowing. "
            "The figure is shown as the IMF publishes it.")

def _region_phrase(reg):
    if not reg:
        return "the IMF panel"
    return reg

def _peers(e, economies, n=4):
    reg = e.get("region") or ""
    others = [o for o in economies if o["iso3"] != e["iso3"]]
    same = [o for o in others if reg and o.get("region") == reg]
    same.sort(key=lambda o: (abs(o["gdp_2026_usd"] - e["gdp_2026_usd"]), o["name"]))
    picked = same[:n]
    outside = False
    if len(picked) < 3:
        have = {o["iso3"] for o in picked}
        rest = [o for o in others if o["iso3"] not in have]
        rest.sort(key=lambda o: (abs(o["gdp_2026_usd"] - e["gdp_2026_usd"]), o["name"]))
        need = 4 - len(picked)
        picked += rest[:need]
        outside = True
    return picked[:4], outside

def _trend(name, path):
    years = sorted(int(y) for y, v in (path or {}).items() if v is not None)
    if len(years) < 2:
        if not years:
            return f"The IMF file has no debt-to-GDP figure for {name} between 2020 and 2031 beyond the two years used for the clock."
        y = years[0]
        return f"The IMF debt-to-GDP path for {name} in 2020–2031 has one published year: {path[str(y)]:.2f}% in {y}."
    y0, y1 = str(years[0]), str(years[-1])
    r0, r1 = path[y0], path[y1]
    peak_y = max(years, key=lambda y: path[str(y)])
    peak = path[str(peak_y)]
    if abs(r1 - r0) < 1:
        move = f"stays near {r0:.2f}% ({r0:.2f}% in {y0} and {r1:.2f}% in {y1})"
    elif r1 > r0:
        move = f"rises from {r0:.2f}% in {y0} to {r1:.2f}% in {y1}"
    else:
        move = f"falls from {r0:.2f}% in {y0} to {r1:.2f}% in {y1}"
    return f"{name}'s IMF debt-to-GDP ratio {move}. The peak in {years[0]}–{years[-1]} is {peak:.2f}% in {peak_y}."

def _lead(e, economies):
    peers, outside = _peers(e, economies)
    p = peers[0]
    if e["ratio_2026"] > p["ratio_2026"]:
        direction = "above"
    elif e["ratio_2026"] < p["ratio_2026"]:
        direction = "below"
    else:
        direction = "level with"
    if outside and p.get("region") != e.get("region"):
        closest = f"the closest economy by 2026 GDP, {p['name']} ({p['ratio_2026']:.2f}%)"
    else:
        closest = f"the closest economy in {_region_phrase(e.get('region') or '')} by 2026 GDP, {p['name']} ({p['ratio_2026']:.2f}%)"
    n = len(economies)
    return (f"{e['name']} ranks {e['rank_debt']} of {n} by general-government debt "
            f"({_money(e['debt_2026_usd'])} at end-2026) and {e['rank_ratio']} of {n} by debt to GDP ({e['ratio_2026']:.2f}%). "
            f"That ratio is {direction} {closest}. {_trend(e['name'], e.get('ratio_path') or {})}")

def _mark_duplicates(economies):
    """Pages whose factual summary matches another page, once the country name is removed, stay out of the index."""
    groups = {}
    for e in economies:
        if e.get("clock") != "weo":
            continue
        key = _lead(e, economies).replace(e["name"], "X")
        groups.setdefault(key, []).append(e)
    dupes = []
    for group in groups.values():
        if len(group) < 2:
            continue
        for e in group:
            e["noindex"] = True
            dupes.append(e["slug"])
    return dupes

def _spark(path):
    years = [str(y) for y in range(2020, 2032) if (path or {}).get(str(y)) is not None]
    if len(years) < 2:
        return ""
    vals = [path[y] for y in years]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    w, h = 320, 48
    pts = []
    for i, v in enumerate(vals):
        x = 2 + (0 if len(vals) == 1 else i * (w - 4) / (len(vals) - 1))
        y = 4 + (1 - (v - lo) / span) * (h - 8)
        pts.append(f"{x:.1f},{y:.1f}")
    label = f"Debt to GDP, {years[0]} to {years[-1]}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" role="img" aria-label="{E(label)}">'
            f'<polyline fill="none" stroke="currentColor" stroke-width="2" points="{" ".join(pts)}"/></svg>')

def _path_table(path):
    rows = ""
    for y in range(2020, 2032):
        v = (path or {}).get(str(y))
        if v is None:
            continue
        rows += f'<tr><td>{y}</td><td class="num">{v:.2f}%</td></tr>'
    if not rows:
        return "<p>No debt-to-GDP figure in 2020–2031 is stored for this economy beyond the clock years.</p>"
    return (f'<table class="wt" id="path" style="min-width:0;max-width:280px"><tr class="hd"><th>Year</th><th class="num">Debt / GDP</th></tr>{rows}</table>')

def _peer_href(o):
    if o.get("clock") == "us" or o.get("iso3") == "USA":
        return "../../"
    return f"../{o['slug']}/"

def _peer_table(e, peers):
    rows = (f'<tr><td><b>{E(e["name"])}</b></td><td class="num">{e["ratio_2026"]:.2f}%</td>'
            f'<td class="num">{_money(e["debt_2026_usd"])}</td><td class="num">{_money(e["gdp_2026_usd"])}</td></tr>')
    for o in peers:
        rows += (f'<tr><td><a href="{_peer_href(o)}">{E(o["name"])}</a></td><td class="num">{o["ratio_2026"]:.2f}%</td>'
                 f'<td class="num">{_money(o["debt_2026_usd"])}</td><td class="num">{_money(o["gdp_2026_usd"])}</td></tr>')
    return ('<table class="wt" id="peers" style="min-width:0"><tr class="hd"><th>Economy</th><th class="num">Debt / GDP, 2026</th>'
            f'<th class="num">Debt, end-2026</th><th class="num">GDP, 2026</th></tr>{rows}</table>')

def _country_faqs(name, now_s, d26_s, ratio, d25_s):
    return [
        (f"How much is {name}'s national debt?",
         f"The IMF end-2026 projection is {d26_s}, {ratio:.2f} percent of GDP. "
         f"The end-2025 projection was {d25_s}. This is general government gross debt, GGXWDG_NGDP times NGDPD, in current US dollars."),
        (f"Is the {name} debt clock a live official figure?",
         f"No. It is an estimate interpolated from IMF projections, not a live ledger. This site has no official-source clock for {name} yet, so this page uses IMF estimates."),
        (f"Where does the {name} debt figure come from?",
         "IMF World Economic Outlook, October 2026. General government gross debt as a percent of GDP (GGXWDG_NGDP) times GDP in current US dollars (NGDPD)."),
        (f"Why does the {name} dollar figure move by more than new borrowing?",
         "The end-2025 and end-2026 stocks are both in current US dollars, so the change includes exchange-rate effects as well as borrowing."),
    ]

def _shown_dollars(x):
    """The integer printed by the big clock. Per person divides this number, not a different year's stock."""
    return int(f"{abs(float(x)):.0f}") * (-1 if float(x) < 0 else 1)


def _pp_under_clock(profile, shown_dollars, year, what, basis="", live=False):
    """Big-clock dollars ÷ IMF population (LP) for that stock's year. live keeps per person on the same total."""
    pop = (profile.get("pop") or {}).get(int(year))
    if not pop or shown_dollars is None:
        return ""
    shown = _shown_dollars(shown_dollars)
    basis_html = f'<span class="note">{E(basis)}</span>' if basis else ""
    attr = f' data-pp="{pop}"' if live else ""
    return (f'<div class="ppbig"><span class="l">Per person</span>'
            f'<span class="num" id="pp-person"{attr}>{cp.per_person(shown, pop)}</span>'
            f'<span class="note">{E(what)} ÷ {pop:,} people, IMF population (LP) for {int(year)}. '
            f'<a href="{cp.POP_URL}" rel="noopener">IMF World Economic Outlook</a>, published {cp.PUBLISHED}.</span>'
            f'{basis_html}</div>')


def _fund_section(name, iso, profile):
    """Fixed fund disclosures under the debt sections. Empty when this economy has none."""
    import fund_data
    funds = fund_data.for_iso(iso)
    if not funds:
        return ""
    pop, year = cp._pop(profile)
    place = {
        "name": name,
        "demonym": "person",
        "population": {
            "value": pop,
            "as_of": "",
            "source_name": f"IMF World Economic Outlook population (LP), {year}" if year else "IMF World Economic Outlook population (LP)",
        } if pop else {},
    }
    return fund_data.block(place, funds)


def _qpsd_page(R, SITE, with_analytics, og, stamp, now, e, D, places, pool, gdp, u, profile, us_profile):
    """Country URL kept. The clock uses the QPSD stock instead of the IMF interpolation."""
    name, slug = e["name"], e["slug"]
    rate = u["trend_local"] * u["rate"]
    t0_i = float(f"{u['t0']:.0f}")
    rate_s = float(f"{(rate or 0):.12g}")
    projected = u["usd"] + (rate_s * (now - t0_i) if rate else 0)
    url = f"{SITE}/countries/{slug}/"
    title = f"{name} National Debt Clock"
    sector = "general government" if u["sector"] == "general" else "central government"
    basis = (f"Clock and per person use {sector} gross debt from the World Bank and IMF quarterly series, "
             "which can differ from the IMF general government figure.")
    stock_s = _money0(u["usd"])
    gap = u["imf_gap"]
    as_of_long = dt.date.fromisoformat(u["as_of"]).strftime("%B %-d, %Y")
    import quotable
    _qplain, _qhtml = quotable.asof_pair(
        f"{name} {sector} gross debt is {stock_s}",
        dt.date.fromisoformat(u["as_of"]).strftime("%b %-d, %Y"),
        [("World Bank and IMF Quarterly Public Sector Debt", u["source_url"])])
    h1 = _qplain
    imf_peers, outside = _peers(e, D["economies"])
    imf_faqs = cp.faqs(profile, us_profile, imf_peers, outside)
    faqs = [
        (f"How much is {name}'s debt on the quarterly series?",
         f"The Quarterly Public Sector Debt {sector} stock is {stock_s} as of {as_of_long}. "
         f"The IMF 2026 general-government estimate is {_money0(e['debt_2026_usd'])} ({e['ratio_2026']:.2f}% of GDP). "
         f"The clock uses the quarterly stock."),
        (f"Where does the {name} quarterly figure come from?",
         f"World Bank and IMF Quarterly Public Sector Debt, {u['measure']}, nominal value, in {u['currency']}. "
         f"Converted at {u['quote']} ({u['rate_src']}, {u['rate_date'] or 'the stored rate'}). "
         f"Source tier: harmonized official dataset. As of {as_of_long}."),
    ] + imf_faqs[:3]
    desc = h1 + f" The IMF 2026 general-government estimate is {_money(e['debt_2026_usd'])} ({e['ratio_2026']:.2f}% of GDP)."
    img = f"og/places/{slug}.png"
    if og:
        og(f"{R}/{img}", f"{name} national debt · QPSD", _money0(projected),
           [("As of", u["as_of"]), ("Debt / GDP, IMF 2026", f"{e['ratio_2026']:.2f}%")],
           _signed(rate * 86400) + "/day", "#ff4d5e", f"QPSD {sector}\n{u['as_of']} · harmonized official dataset")
    up = rate >= 0
    fixed = not rate
    year = int(str(u["as_of"])[:4])
    header = (f'<header class="top"><div class="topin"><a class="brand" href="../../">EVERY <b>DEBT</b> CLOCK</a>{pb.nav_html(places, 2, "country", "plnav")}'
              f'<span class="live"><span class="dot"></span><span>harmonized data through {E(u["as_of"])}</span></span></div></header>')
    crumb = ('<div class="crumb"><a href="../../">← US national debt clock</a><span>·</span><a href="../../countries/">All country debt clocks</a>'
             '<span>·</span><a href="../../world/">World debt clock</a></div>')
    if fixed:
        hero = (f'<div class="hero lead" id="t-total" data-b="{u["usd"]}" data-r="{rate_s:.12g}" data-t="{t0_i:.0f}" data-coarse="1" data-asof="{E(u["as_of"])}">'
                f'<div class="k">As of {E(u["as_of"])}</div>'
                f'<div class="big num" id="hv">{_money0(u["usd"])}</div>'
                f'{_pp_under_clock(profile, u["usd"], year, "Stock as of " + u["as_of"], basis)}'
                f'<div class="sub"><span>as of {E(u["as_of"])}</span> '
                f'<span class="note">shown fixed, not ticking. {pb.HELD_FIXED}</span></div>')
    else:
        hero = (f'<div class="hero lead" id="t-total" data-b="{u["usd"]}" data-r="{rate_s:.12g}" data-t="{t0_i:.0f}" data-asof="{E(u["as_of"])}">'
                f'<div class="k" data-live="Harmonized · projection">Harmonized · projection</div>'
                f'<div class="big num" id="hv">{_money0(projected)}</div>'
                f'<div class="stockline"><span class="l">Published stock</span> <b class="num">{_money0(u["usd"])}</b> '
                f'<span class="note">As of {E(u["as_of"])}. Source: {E(u["source"])}. '
                f'The headline is a projection from that stock ({_signed(rate_s)}/sec). It is not a new official total. {E(u["trend_note"])}.</span></div>'
                f'{_pp_under_clock(profile, projected, year, "Projection", basis, live=True)}'
                f'<div class="sub"><span>Since you opened this page: <span class="num" id="hs">$0</span> {"more" if up else "less"} debt</span></div>')
    hero += (f'<div class="trio"><div><span class="l">QPSD stock · {E(u["as_of"])}</span><span class="num">{_money0(u["usd"])}</span></div>'
            f'<div><span class="l">Debt / GDP, IMF 2026</span><span class="num">{e["ratio_2026"]:.2f}%</span></div>'
            f'<div><span class="l">IMF end-2026 stock</span><span class="num">{_money0(e["debt_2026_usd"])}</span></div></div>'
            f'<div class="meta" style="margin-top:10px"><span class="badge proj">HARMONIZED · as of {E(u["as_of"])}</span><span class="badge">source tier: harmonized</span></div></div>')
    fx_bit = f'{E(u["quote"])}' + (f' on {E(u["rate_date"])}' if u.get("rate_date") else "")
    intro = (f'<section class="intro" id="intro"><p class="quote asof">{_qhtml}</p><h1>{E(name)} National Debt Clock</h1>'
             f'<p class="answer"><b>What this page counts.</b> {E(name)}\'s {E(sector)} gross debt, from the World Bank and IMF Quarterly Public Sector Debt database. '
             f'The stock is <b>{stock_s}</b> as of <b>{as_of_long}</b>. '
             f'Source tier: harmonized official dataset. '
             f'In {E(u["currency"])} the stock is {u["local"]:,.0f}, converted with {fx_bit} ({E(u["rate_src"])}). '
             f'{E(u["trend_note"])}. {pb.HELD_FIXED if fixed else "The live number is a projection from that stock."}</p>'
             f'<p>The IMF World Economic Outlook published {cp.PUBLISHED} puts general government gross debt at '
             f'{_money0(e["debt_2026_usd"])} ({e["ratio_2026"]:.2f}% of GDP) for 2026, {gap:+.1%} from this quarterly stock. '
             + (f'This general-government stock is the <a href="../../world/">World Debt Clock</a> headline for {E(name)}.' if u.get("for_headline") else
                f'This series is {E(sector)}, so it is not the World Debt Clock headline. That headline starts at the IMF end-2025 stock of {_money0(e["debt_2025_usd"])} and projects toward the end-2026 estimate of {_money0(e["debt_2026_usd"])}, compared on the <a href="../../world/#imf">World Debt Clock</a>.')
             + f' The long debt-to-GDP path below is the IMF series, because the quarterly file does not carry it.</p>'
             f'{cp.lead_html(profile, us_profile, imf_peers, outside)}'
             f'{crumb}'
             f'<p class="src">Source: <a href="{E(u["source_url"])}" rel="noopener">{E(u["source"])}</a>. '
             f'Indicator {"DP.DOD.DECT.CR.GG" if u["sector"]=="general" else "DP.DOD.DECT.CR.CG"}, nominal value, national currency. As of {E(u["as_of"])}. '
             f'IMF ratios: <a href="{RATIO_URL}" rel="noopener">GGXWDG_NGDP</a>.</p></section>')
    compare = cp.compare_section(profile, imf_peers, outside)
    path = cp.history_section(profile)
    hist = "".join(f'<tr><td>{E(d)}</td><td class="num">{v:,.0f} {E(u["currency"])}</td></tr>' for d, v in u["history"])
    series = (f'<section id="series"><div class="sh"><span class="bar" style="background:var(--amber)"></span><h2>Quarterly stock</h2>'
              f'<span class="h2n">{E(sector)} · national currency · does not tick</span></div>'
              f'<div class="tw"><table class="wt" style="min-width:0;max-width:420px"><tr class="hd"><th>Quarter-end</th><th class="num">Debt</th></tr>{hist}</table></div></section>')
    meth = (f'<section id="method"><div class="sh"><span class="bar" style="background:var(--mut)"></span><h2>How it works</h2></div><div class="sk foot">'
            f'<p><b>The stock.</b> {stock_s} on {E(u["as_of"])} = {u["local"]:,.0f} {E(u["currency"])} × {u["rate"]:.8f} USD per unit.</p>'
            f'<p><b>The live number</b> starts at that stock. {E(u["trend_note"])}. '
            f'{pb.HELD_FIXED if fixed else f"The rate is {_signed(rate)} per second."}</p>'
            f'<p>Source tier: harmonized. As of {E(u["as_of"])}. This is not a second count of the IMF stock on the world government debt page.</p>'
            f'<p class="src"><a href="{E(u["source_url"])}" rel="noopener">{E(u["source"])}</a>.</p></div></section>')
    faq_html = '<section class="faq" id="faq"><div class="sh"><h2>Questions</h2></div>' + "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in faqs) + "</section>"
    links = ('<section class="answers" id="answers"><div class="sh"><h2>More clocks</h2></div><ul>'
             '<li><a href="../../world/">World debt clock</a> (this stock is included)</li>'
             '<li><a href="../../world/#imf">World government debt clock</a> (IMF row, a different figure)</li>'
             '<li><a href="../../">US national debt clock</a> (Treasury, a different measure)</li>'
             '<li><a href="../../countries/">All country debt clocks</a></li></ul></section>')
    cur = {"slug": slug, "kind": "country", "name": name, "region": e.get("region") or ""}
    head = pb.meta_head(SITE, url, title, desc, img, 2, pb.PL_CSS + world_build.CSS + CSS, cp.faq_ld(faqs) + cp.dataset_ld(profile, url, desc))
    if e.get("noindex"):
        head = head.replace("</head>", '<meta name="robots" content="noindex"></head>', 1)
    head = head.replace("<body>", '<body class="srclead">', 1)
    page = (head + '<main id="app">' + hero + intro + series + path + compare + meth + faq_html + _fund_section(name, e["iso3"], profile) + '</main>' + header + ex.search_box("../../")
            + _related(pool, gdp, cur) + links
            + '<footer class="site-foot">Every Debt Clock · harmonized source, ' + ('shown fixed' if fixed else 'projection labelled') + ' · <a href="../../methodology/">Methodology</a> · <a href="../../privacy/">Privacy</a> · Independent site, not affiliated with any government. Not financial advice.</footer>'
            + TICK + "</body></html>")
    os.makedirs(f"{R}/countries/{slug}", exist_ok=True)
    open(f"{R}/countries/{slug}/index.html", "w").write(with_analytics(page))
    return None if e.get("noindex") else url

def _redirects(R, target):
    """GitHub Pages has no HTTP 301 for these paths. The same mechanism already used for /global-debt-clock/:
    instant meta refresh, canonical to /world/, and noindex."""
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>World Debt Clock</title>
<link rel="canonical" href="{target}"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url=../world/">
<script>location.replace("../world/")</script></head>
<body><p>This page has moved to the <a href="../world/">World Debt Clock</a>.</p></body></html>
"""
    for folder in ("world-government-debt", "global-debt-clock"):
        os.makedirs(f"{R}/{folder}", exist_ok=True)
        open(f"{R}/{folder}/index.html", "w").write(html)

def _country_page(R, SITE, with_analytics, og, stamp, now, e, D, places, pool, gdp, profile, us_profile):
    t0 = _t0(D)
    t0_i = float(f"{t0:.0f}")
    name, slug = e["name"], e["slug"]
    import rate_rule
    raw_rate = float(f"{e['rate_usd_per_sec']:.12g}")
    _d = rate_rule.decide(e.get("debt_2024_usd"), e["debt_2025_usd"], e["debt_2026_usd"], raw_rate)
    rate, ann, held = _d["rate"], _d["ann"], _d["held"]
    rate = float(f"{rate:.12g}")
    # Same integer anchor the page's data-t uses, so the first paint matches the ticking formula.
    projected = e["debt_2025_usd"] if held else _now(e["debt_2025_usd"], rate, now, t0_i)
    url = f"{SITE}/countries/{slug}/"
    title = f"{name} National Debt Clock"
    import quotable
    _plain, _html = quotable.cited_pair(
        f"{name}'s general government gross debt is {_money(e['debt_2026_usd'])} in the IMF estimate for 2026",
        [("IMF World Economic Outlook, published Oct 13, 2026", RATIO_URL)])
    h1 = _plain
    peers, outside = _peers(e, D["economies"])
    faqs = cp.faqs(profile, us_profile, peers, outside)
    if held:
        desc = h1 + f" The headline stays on the end-2025 stock because {_d['because']}. Shown fixed. Not a live ledger."
    else:
        desc = h1 + " The live number is interpolated from IMF year-end figures, not a live ledger."
    img = f"og/places/{slug}.png"
    if og:
        og(f"{R}/{img}", f"{name} national debt · IMF estimate", _money0(projected),
           [("Debt / GDP, 2026", f"{e['ratio_2026']:.2f}%"), ("End-2026 stock", _money(e["debt_2026_usd"]))],
           _signed(rate * 86400) + "/day", "#ff4d5e", "IMF WEO October 2026\ninterpolated estimate, not a live ledger")
    up = rate >= 0
    header = (f'<header class="top"><div class="topin"><a class="brand" href="../../">EVERY <b>DEBT</b> CLOCK</a>{pb.nav_html(places, 2, "country", "plnav")}'
              f'<span class="live"><span class="dot"></span><span>IMF estimate</span></span></div></header>')
    crumb = ('<div class="crumb"><a href="../../">← US national debt clock</a><span>·</span><a href="../../countries/">All country debt clocks</a>'
             '<span>·</span><a href="../../world/">World debt clock</a></div>')
    if held:
        clock_note = (f"Shown fixed. Held on the end-2025 stock because {_d['because']}. "
                      f"That change is not drawn as a daily pace. The uncut interpolation would have been {_signed(raw_rate)} per second. "
                      f"Both stocks are IMF estimates, not a live ledger.")
        kicker = "IMF estimate · held"
    elif rate < 0:
        clock_note = "Straight line from the end-2025 stock toward the IMF 2026 estimate. The series is falling, so the projection is below that stock. Not a live ledger."
        kicker = "IMF estimate · projection"
    else:
        clock_note = "Straight line from the end-2025 stock toward the IMF 2026 estimate. Not a balance already recorded, and not a live ledger."
        kicker = "IMF estimate · projection"
    hero = (f'<div class="hero lead" id="t-total" data-b="{e["debt_2025_usd"]}" data-r="{rate:.12g}" data-t="{t0_i:.0f}" data-asof="Dec 31, 2025">'
            f'<div class="k" data-live="{E(kicker)}">{E(kicker)}</div>'
            f'<div class="big num" id="hv">{_money0(projected)}</div>'
            f'<div class="stockline"><span class="l">IMF end-2025 stock</span> <b class="num">{_money0(e["debt_2025_usd"])}</b> '
            f'<span class="note">As of Dec 31, 2025. Source: IMF World Economic Outlook, October 2026. {E(clock_note)}</span></div>'
            f'{_pp_under_clock(profile, projected, 2025, "IMF end-2025 stock" if held else "Projection", live=not held)}'
            + (f'<div class="sub"><span>Shown fixed</span> <span class="note">{E(clock_note)}</span></div>' if held else
               f'<div class="sub"><span>Since you opened this page: <span class="num" id="hs">$0</span> {"more" if up else "less"} debt</span> '
               f'<span>{_signed(projected - e["debt_2025_usd"])} versus the end-2025 stock</span></div>')
            + f'<div class="trio"><div><span class="l">End-2025 stock</span><span class="num">{_money0(e["debt_2025_usd"])}</span></div>'
            f'<div><span class="l">2026 estimate, year-end target</span><span class="num">{_money0(e["debt_2026_usd"])}</span></div>'
            f'<div><span class="l">Debt / GDP, 2026</span><span class="num">{e["ratio_2026"]:.2f}%</span></div></div>'
            f'<div class="meta" style="margin-top:10px"><span class="badge proj">IMF ESTIMATE · from the end-2025 stock</span><span class="badge">not a live ledger</span></div></div>')
    jump = _jump_note(e)
    kosovo = (" The IMF World Economic Outlook includes Kosovo in this vintage. The DataMapper code is UVK and the World Bank mirror uses XKX."
              if e["iso3"] == "XKX" else "")
    intro = (f'<section class="intro" id="intro"><p class="quote asof">{_html}</p><h1>{E(name)} National Debt Clock</h1>'
             f'{cp.lead_html(profile, us_profile, peers, outside)}'
             f'{crumb}'
             f'<p class="answer"><b>What this page counts.</b> {E(name)}\'s general government gross debt, from the IMF World Economic Outlook, October 2026: '
             f'the debt ratio (GGXWDG_NGDP) times GDP in current US dollars (NGDPD). '
             f'The 2026 estimate is <b>{_money0(e["debt_2026_usd"])}</b> ({_money(e["debt_2026_usd"])}), {e["ratio_2026"]:.2f}% of GDP. '
             f'The end-2025 figure was {_money0(e["debt_2025_usd"])} ({e["ratio_2025"]:.2f}% of GDP). '
             f'Years through 2025 are the published series. 2026 is the current-year estimate, based on information through September 30, 2026. '
             f'2027–2031 are IMF projections. '
             + (f'The headline stays on the end-2025 stock because {_d["because"]}, so it is not drawn as a daily pace. Shown fixed. ' if held else
                f'The live number above starts at the end-2025 stock on 1 January 2026 and reaches the 2026 estimate on 1 January 2027. '
                + (f'{_d["because"][:1].upper() + _d["because"][1:]}, so that interpolation is drawn. ' if _d["because"] else "")
                + f'It is below the end-2025 stock only when the IMF series from 2025 to 2026 is a decline. ')
             + f'It is not a live ledger. The dollar change includes exchange-rate effects, not only new borrowing. '
             f'This site has no official-source clock for {E(name)} yet, so this page uses IMF estimates.</p>'
             f'<p>This estimate is the general-government headline for {E(name)} on the <a href="../../world/">World Debt Clock</a>. '
             f'The <a href="../../world/#imf">IMF comparison</a> on that page adds the same measure for every economy. '
             f'The series file is <a href="../../country-series/{E(slug)}.json">{E(name)} debt-to-GDP data</a>.</p>'
             + (f'<p class="wnote"><b>Large one-year move in the IMF series.</b> {E(jump)}</p>' if jump else "")
             + (f"<p>{kosovo.strip()}</p>" if kosovo else "")
             + f'{_src_html()}</section>')
    compare = cp.compare_section(profile, peers, outside)
    path = cp.history_section(profile)
    meth = (f'<section id="method"><div class="sh"><span class="bar" style="background:var(--mut)"></span><h2>How the clock is drawn</h2>'
            f'<span class="h2n">IMF figures · interpolation labelled · source linked</span></div><div class="sk foot">'
            f'<p><b>The stock.</b> End-year general government gross debt in US dollars = GGXWDG_NGDP ÷ 100 × NGDPD. '
            f'The 2026 estimate is {_money0(e["debt_2026_usd"])}. End-2025 is {_money0(e["debt_2025_usd"])}.</p>'
            + (f'<p><b>The headline</b> stays on the end-2025 stock. Shown fixed. The IMF change is ({_money0(e["debt_2026_usd"])} − {_money0(e["debt_2025_usd"])}) ÷ the end-2025 stock = {ann:+.1%}. '
               f'{_d["because"][:1].upper() + _d["because"][1:]}. The clock does not extend it. The uncut interpolation would have been {_signed(raw_rate)} per second. '
               f'{E(rate_rule.RULE)}</p>' if held else
               f'<p><b>The live number</b> starts at the end-2025 stock on 1 January 2026, 00:00 UTC, and reaches the 2026 estimate on 1 January 2027, 00:00 UTC. '
               f'2026 has {D["seconds_2026"]:,} seconds. The rate is ({_money0(e["debt_2026_usd"])} − {_money0(e["debt_2025_usd"])}) ÷ {D["seconds_2026"]:,} = {_signed(rate)} per second. '
               f'The clock shows that interpolation. It is below the end-2025 stock only when this rate is negative. '
               + (f'{_d["because"][:1].upper() + _d["because"][1:]}. ' if _d["because"] else "")
               + f'</p>'
               f'<p><code>projected = {e["debt_2025_usd"]:,} + {rate:.6f} × (seconds since 2026-01-01 00:00 UTC)</code></p>')
            + f'<p>The dollar change includes exchange-rate effects, because both stocks are current US dollars. This is not a live ledger of auctions and repayments.</p>'
            f'{_src_html()}<p>Page built from IMF data read {E(_stable_stamp(D))}. The World Economic Outlook edition was published {cp.PUBLISHED}.</p></div></section>')
    faq_html = '<section class="faq" id="faq"><div class="sh"><h2>Questions</h2></div>' + "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in faqs) + "</section>"
    links = ('<section class="answers" id="answers"><div class="sh"><h2>More clocks</h2></div><ul>'
             '<li><a href="../../world/#imf">World government debt clock</a> (this estimate is included)</li>'
             '<li><a href="../../world/">World debt clock</a> (best source for every economy, including this IMF estimate)</li>'
             '<li><a href="../../">US national debt clock</a> (Treasury, a different measure)</li>'
             '<li><a href="../../countries/">All country debt clocks</a></li></ul></section>')
    cur = {"slug": slug, "kind": "country", "name": name, "weo": True, "region": e.get("region") or ""}
    head = pb.meta_head(SITE, url, title, desc, img, 2, pb.PL_CSS + world_build.CSS + CSS, cp.faq_ld(faqs) + cp.dataset_ld(profile, url, desc))
    if e.get("noindex"):
        head = head.replace("</head>", '<meta name="robots" content="noindex"></head>', 1)
    head = head.replace("<body>", '<body class="srclead">', 1)
    page = (head + '<main id="app">' + hero + intro + path + compare + meth + faq_html + _fund_section(name, e["iso3"], profile) + '</main>' + header + ex.search_box("../../")
            + _related(pool, gdp, cur) + links
            + '<footer class="site-foot">Every Debt Clock · IMF estimate, interpolation labelled · <a href="../../methodology/">Methodology</a> · <a href="../../privacy/">Privacy</a> · Independent site, not affiliated with any government. Not financial advice.</footer>'
            + TICK + "</body></html>")
    os.makedirs(f"{R}/countries/{slug}", exist_ok=True)
    open(f"{R}/countries/{slug}/index.html", "w").write(with_analytics(page))
    return None if e.get("noindex") else url


def home_links(R, places):
    """Homepage links for country clocks that are not a places/<slug>.json file."""
    D = load(R)
    if not D or not D.get("economies"):
        return ""
    economies = _apply_official(list(D["economies"]), places)
    import world_sources
    fx = world_build._load(f"{R}/data/world_fx.json")
    upgrades, _rejected = world_sources.qpsd_choice(R, places, fx, economies)
    bits = []
    for e in sorted((e for e in economies if e.get("clock") == "weo"), key=lambda e: e["name"]):
        label = "harmonized quarterly stock" if e["iso3"] in upgrades else "IMF estimate"
        bits.append(f'<li><a href="countries/{E(e["slug"])}/">{E(e["name"])} debt clock</a> ({label})</li>')
    return "".join(bits)

def _card_pop(profile, year):
    if not profile:
        return 0
    pop = (profile.get("pop") or {}).get(int(year))
    if pop:
        return pop
    got, _y = cp._pop(profile)
    return got or 0

def _patch_countries(R, economies, upgrades=None, profiles=None, now=None, D=None):
    path = f"{R}/countries/index.html"
    if not os.path.exists(path): return
    text = open(path).read()
    upgrades = upgrades or {}
    profiles = profiles or {}
    harmonized = sorted((e for e in economies if e["clock"] == "weo" and e["iso3"] in upgrades), key=lambda e: e["name"])
    items = sorted((e for e in economies if e["clock"] == "weo" and e["iso3"] not in upgrades), key=lambda e: e["name"])
    t0_i = float(f"{_t0(D):.0f}") if D else 0
    hcards = ""
    for e in harmonized:
        u = upgrades[e["iso3"]]
        rate = float(f"{(u['trend_local'] * u['rate']):.12g}")
        t0 = float(f"{u['t0']:.0f}")
        year = int(str(u["as_of"])[:4])
        sector = "general government debt" if u["sector"] == "general" else "central government debt"
        hcards += pb.hub_tile(f'{e["slug"]}/', e["name"], sector, "$", u["usd"], rate, t0,
                              _card_pop(profiles.get(e["iso3"]), year), "person", now,
                              f"QPSD stock · as of {u['as_of']}", "World Bank and IMF QPSD", "harmonized", freeze=not rate)
    icards = ""
    for e in items:
        import rate_rule
        _d = rate_rule.decide(e.get("debt_2024_usd"), e["debt_2025_usd"], e["debt_2026_usd"], e["rate_usd_per_sec"])
        rate, held = _d["rate"], _d["held"]
        label = "IMF end-2025 stock · held, breaks the prior trend" if held else "IMF stock · as of Dec 31, 2025"
        icards += pb.hub_tile(f'{e["slug"]}/', e["name"], "general government debt", "$", e["debt_2025_usd"], rate, t0_i,
                              _card_pop(profiles.get(e["iso3"]), 2025), "person", now,
                              label, "IMF World Economic Outlook", "imf")
    block = (f'<section id="harmonized"><div class="sh"><span class="bar" style="background:var(--teal)"></span><h2>Harmonized official datasets</h2>'
             f'<span class="h2n">{len(harmonized)}</span></div>'
             f'<p class="dnote">What this section counts: World Bank and IMF Quarterly Public Sector Debt, a general or central government stock within 25% of the IMF end-2026 figure. '
             f'Source tier: harmonized. The large number is a projection from that quarterly stock unless the card says AS OF. '
             f'The as-of date is the quarter-end. These rows are in the <a href="../world/">World Debt Clock</a>.</p>'
             f'<div class="grid hub">{hcards}</div></section>'
             f'<section id="imf-estimates"><div class="sh"><span class="bar" style="background:var(--amber)"></span><h2>IMF estimates</h2>'
             f'<span class="h2n">{len(items)}</span></div>'
             f'<p class="dnote">What this section counts: IMF World Economic Outlook, October 2026, general government gross debt (GGXWDG_NGDP times NGDPD), in US dollars, for economies without an official or harmonized stock above. '
             f'The headline is an estimate interpolated from IMF year-end figures, not a live ledger and not an official total, unless the card says held because the year-to-year change is more than 25% and it reverses or whipsaws the prior trend. The dollar change includes exchange-rate effects. '
             f'The published end-2025 stock, its date, and the source are on the card. '
             f'The <a href="../world/">World Debt Clock</a> uses these estimates as the general-government headline. '
             f'The <a href="../world/#imf">IMF comparison</a> on that page adds the same measure for every economy.</p>'
             f'<div class="grid hub">{icards}</div></section>')
    if "<!--WEOCOUNTRIES-->" not in text:
        raise SystemExit("weo: countries index has no <!--WEOCOUNTRIES--> placeholder")
    open(path, "w").write(text.replace("<!--WEOCOUNTRIES-->", block))

def _patch_search(R, economies):
    path = f"{R}/api/search.json"
    if not os.path.exists(path): return
    idx = json.load(open(path))
    have = {p.get("u") for p in idx.get("places", [])}
    add = [{"n": "World Government Debt", "u": "/world/#imf", "k": "worldgov",
            "a": "global debt clock imf general government gross debt world economic outlook"}]
    for e in economies:
        if e["clock"] != "weo": continue
        add.append({"n": e["name"], "u": f'/countries/{e["slug"]}/', "k": "country",
                    "a": f'{e["iso3"].lower()} {e.get("aliases") or ""} {"qpsd harmonized" if e.get("qpsd") else "imf estimate"}'.strip()})
    for row in add:
        if row["u"] not in have:
            idx["places"].append(row)
            have.add(row["u"])
    json.dump(idx, open(path, "w"), separators=(",", ":"), ensure_ascii=False)

def _api(R, SITE, D, economies, now, t0):
    os.makedirs(f"{R}/api", exist_ok=True)
    out = {
        "_doc": "IMF World Economic Outlook general government gross debt, GGXWDG_NGDP times NGDPD, current US dollars. "
                "projected_now interpolates from panel_2025 on the anchor to panel_2026 one year later. Not a live ledger. Not the Treasury US total.",
        "generated": dt.datetime.fromtimestamp(now, __import__("clocktime").CT).isoformat(timespec="seconds"),
        "url": f"{SITE}/world/#imf",
        "vintage": D.get("vintage"), "source": D.get("source"), "source_url": D.get("source_url"),
        "gdp_source_url": D.get("gdp_source_url"), "precision_source": D.get("precision_source"),
        "anchor": D.get("anchor"), "seconds_2026": D.get("seconds_2026"),
        "panel_count": D["panel_count"], "panel_2026_usd": D["panel_2026_usd"], "panel_2025_usd": D["panel_2025_usd"],
        "projected_now_usd": round(_now(D["panel_2025_usd"], D["rate_usd_per_sec"], now, t0)),
        "rate_usd_per_sec": D["rate_usd_per_sec"],
        "broader_2025_count": D["broader_2025_count"], "broader_2025_usd": D["broader_2025_usd"],
        "year_2025_only": D.get("year_2025_only"), "skipped": D.get("skipped"),
        "economies": [{"iso3": e["iso3"], "name": e["name"], "slug": e["slug"], "clock": e["clock"],
                       "ratio_2025": e["ratio_2025"], "ratio_2026": e["ratio_2026"],
                       "debt_2025_usd": e["debt_2025_usd"], "debt_2026_usd": e["debt_2026_usd"],
                       "gdp_2026_usd": e["gdp_2026_usd"], "rate_usd_per_sec": e["rate_usd_per_sec"],
                       "url": f"{SITE}/" if e["clock"] == "us" else f"{SITE}/countries/{e['slug']}/"} for e in economies],
    }
    json.dump(out, open(f"{R}/api/world_government_debt.json", "w"), indent=1, ensure_ascii=False)
    open(f"{R}/api/world_government_debt.json", "a").write("\n")

def _apply_official(economies, places):
    """A live country clock wins over the IMF page, even if the data file was fetched before that clock existed."""
    by_iso = {}
    for p in places:
        if p.get("kind") != "country": continue
        iso = p.get("iso3") or ISO2.get(p.get("country") or "")
        if iso: by_iso[iso] = p
    for e in economies:
        if e["iso3"] == "USA":
            e["clock"] = "us"
            e["name"] = "United States"
            continue
        p = by_iso.get(e["iso3"])
        if p:
            e["clock"] = "official"
            e["slug"] = p["slug"]
            e["name"] = p["name"]
        else:
            e["clock"] = "weo"
    return economies

def _world_faqs(D, economies, places):
    n = len(economies)
    top = sorted(economies, key=lambda e: -e["debt_2026_usd"])[:5]
    top_txt = "; ".join(f"{e['name']}, {_money0(e['debt_2026_usd'])} ({e['ratio_2026']:.2f}% of GDP)" for e in top)
    panel_gdp = sum(e["gdp_2026_usd"] for e in economies)
    weighted = D["panel_2026_usd"] / panel_gdp * 100
    world_gdp = D.get("world_gdp_2026_usd")
    if world_gdp:
        share = (f"Their 2026 GDP sums to {_money0(panel_gdp)} ({_money(panel_gdp)}), "
                 f"{panel_gdp / world_gdp * 100:.1f}% of the IMF world aggregate of {_money0(world_gdp)} "
                 f"({_money(world_gdp)}, NGDPD for the world on the DataMapper; country rows use the unrounded mirror). ")
    else:
        share = f"Their 2026 GDP sums to {_money0(panel_gdp)} ({_money(panel_gdp)}). "
    share += f"Combined general-government debt is {weighted:.2f}% of that combined GDP."
    diff = D["panel_2026_usd"] - D["panel_2025_usd"]
    usa = next(e for e in economies if e["iso3"] == "USA")
    n_official = sum(1 for p in places if p.get("kind") == "country")
    return [
        ("How much is world government debt?",
         f"The IMF end-2026 projection for these {n} economies is {_money0(D['panel_2026_usd'])} ({_money(D['panel_2026_usd'])}). "
         f"The same {n} economies were {_money0(D['panel_2025_usd'])} ({_money(D['panel_2025_usd'])}) at end-2025. "
         f"The difference, {_money0(diff)}, spread over {D['seconds_2026']:,} seconds in 2026, is ${D['rate_usd_per_sec']:,.2f} per second."),
        ("Which countries owe the most?",
         f"By the IMF end-2026 dollar stock, the five largest are: {top_txt}."),
        ("What share of world GDP?", share),
        ("How is this estimated?",
         f"Each economy's end-year debt in US dollars is its GGXWDG_NGDP ratio divided by 100, times NGDPD. "
         f"The 2026 total of those products is {_money0(D['panel_2026_usd'])}. The 2025 total for the same economies is {_money0(D['panel_2025_usd'])}. "
         f"The live number draws a straight line between them across the {D['seconds_2026']:,} seconds of 2026, from 00:00 UTC on 1 January 2026. "
         f"It is an estimate interpolated from IMF projections, not a live ledger, and the dollar change includes exchange-rate effects."),
        ("How is this different from the World Debt Clock?",
         f"The World Debt Clock is the best stock this site can fetch for each economy: an official national series, a harmonized quarterly dataset, or this IMF estimate when neither is available. "
         f"Those measures and dates are not the same, and the US figure there is Treasury Debt to the Penny. "
         f"This page uses one IMF measure for {n} economies, including the {n_official} economies that also have an official clock. "
         f"The United States row here is the IMF estimate of {_money0(usa['debt_2026_usd'])} "
         f"({usa['ratio_2026']:.2f}% of GDP), not the Treasury total."),
    ]

def build(R, SITE, with_analytics, og, stamp, now, places):
    D = load(R)
    if not D or not D.get("economies"): return []
    economies = _apply_official(D["economies"], places)
    _annotate(economies)
    history = cp.load(R)
    profiles = cp.build_profiles(economies, history)
    import world_sources
    fx = world_build._load(f"{R}/data/world_fx.json")
    upgrades, _rejected = world_sources.qpsd_choice(R, places, fx, economies)
    for e in economies:
        if e["clock"] != "weo":
            continue
        e["noindex"] = False
        if e["iso3"] in upgrades:
            e["qpsd"] = True
    print("country noindex: none")
    print("qpsd upgrades:", ", ".join(sorted(u["slug"] for u in upgrades.values())) or "none")
    if any(not e.get("rate_usd_per_sec") for e in economies):
        raise SystemExit("weo: an economy has a zero ticker rate")
    pool, gdp = _pool(places, economies), _gdp(economies)
    _redirects(R, f"{SITE}/world/")
    urls = []
    us_profile = profiles["USA"]
    for e in economies:
        if e["clock"] != "weo":
            continue
        profile = profiles[e["iso3"]]
        cp.write_series(R, profile)
        if e["iso3"] in upgrades:
            url = _qpsd_page(R, SITE, with_analytics, og, stamp, now, e, D, places, pool, gdp, upgrades[e["iso3"]], profile, us_profile)
        else:
            url = _country_page(R, SITE, with_analytics, og, stamp, now, e, D, places, pool, gdp, profile, us_profile)
        if url:
            urls.append(url)
    _patch_countries(R, economies, upgrades, profiles, now, D)
    _patch_search(R, economies)
    _api(R, SITE, D, economies, now, _t0(D))
    cp.write_series_index(R)
    return urls
