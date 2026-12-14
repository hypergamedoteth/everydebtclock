"""Place pages (US states now, countries later), rendered from places/<slug>.json.
Called from build.py. Adding a place is a data file: places/<slug>.json with kind "state" or "country".
The page mirrors the US homepage clock (same style.css, header, hero, What-changed cards, tile grids,
history tiles, How-it-works panel and tap-to-open share dialog), rendered at build time plus a small ticker.
Ticking numbers are a labelled projection: latest official figure + (latest - prior) / (seconds between them)
x (seconds since latest). Places without two consecutive official figures show the official figure, fixed."""
import json, os, html, glob, re, datetime as dt
from zoneinfo import ZoneInfo
import explore as ex

CT = ZoneInfo("America/Chicago")
# Sections shown in the place nav. A section appears in the nav once it has at least one live place.
SECTIONS = [("state", "states", "States", "US state debt clocks"),
            ("country", "countries", "Countries", "Country debt clocks")]
# Shown on the homepage "Your state" card when the visitor's location is unknown or has no page yet.
DEFAULT_PLACE = "texas"
ACC = ["var(--red)", "var(--blue)", "var(--violet)", "var(--amber)", "var(--teal)"]
E = html.escape

def _json_attr(obj):
    """JSON for a single-quoted attribute.

    html.escape(quote=True) turns the closing quote into &quot; glued to the URL.
    Crawlers then request /states/wisconsin/" and /og/places/new-york.png%22.
    Keep the JSON quotes. Escape only characters that would break the attribute.
    """
    raw = json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")
    return raw.replace("&", "&amp;").replace("'", "&#39;").replace("<", "&lt;")

def load(R):
    out = []
    for f in sorted(glob.glob(f"{R}/places/*.json")):
        p = json.load(open(f))
        if p.get("status") == "live": out.append(p)
    return out

def _d(s): return dt.date.fromisoformat(s)
def _fd(s): return _d(s).strftime("%b %-d, %Y")
GDP_BY_SLUG = {}  # slug -> IMF GDP (US$ bn), set by build.py; used to pick peer-country related clocks
WEALTH = False  # set by wealth_build.prep() when the Wealth tab is built
FUND_BY_PLACE = {}  # slug -> sovereign funds, set in build() from fund_data
WORLD = False  # set by build.py when the World Debt Clock page is built, so every nav/link to /world/ is only emitted when it exists
WEO = False  # set by build.py when data/world_weo_debt.json is present
HEADLINE_BY_SLUG = {}  # set by build.py from the World Debt Clock rows

def _usd_plain(x):
    """A US dollar amount. Independent of the page currency symbol."""
    return ("−" if x < 0 else "") + f"${abs(x):,.0f}"

def _usd_words(x):
    ax = abs(x)
    sign = "−" if x < 0 else ""
    if ax >= 1e12:
        return sign + f"${ax/1e12:,.2f} trillion"
    if ax >= 1e9:
        return sign + f"${ax/1e9:,.2f} billion"
    return _usd_plain(x)

def _headline_amount(p, h):
    """Dollar headline. A local-currency stock is shown in that currency and in dollars."""
    code = h.get("code") or "USD"
    if code != "USD" and h.get("local"):
        page_code = (p.get("currency") or {}).get("code")
        sym = CUR if page_code == code else ""
        local = (sym + f"{h['local']:,.0f}") if sym else f"{code} {h['local']:,.0f}"
        return f"{local}, {_usd_words(h['usd'])}"
    return _usd_plain(h["usd"])

def _world_line(p, name, pub, as_of):
    """How this clock relates to the general-government headline on /world/."""
    h = HEADLINE_BY_SLUG.get(p["slug"])
    if not h:
        return ""
    amount = _headline_amount(p, h)
    ol = h.get("official_line")
    if ol:
        return (f'<p><b>World Debt Clock.</b> The headline for {E(name)} is general government gross debt, '
                f'{amount} as of {_fd(h["as_of"])} ({E(h.get("source") or "IMF")}). '
                f'This page\'s clock is narrower and is not in that total: {E(ol["measure"])}, {E(pub)}, as of {as_of}.</p>')
    if h.get("tier") == "imf":
        return (f'<p><b>World Debt Clock.</b> This IMF estimate of general government gross debt, {amount}, is the headline for {E(name)}.</p>')
    return (f'<p><b>World Debt Clock.</b> This general-government gross debt stock, {amount}, is the headline for {E(name)}.</p>')
CUR = "$"  # currency symbol for the page being rendered ("$" for US places, "C$" for Canada); set by _cur(p)
def _cur(p): global CUR; CUR = (p.get("currency") or {}).get("symbol", "$"); return CUR

def _debt_year_link(slug, name):
    """By-year pages are retired. Clock pages do not link to them."""
    return ""
def _usd0(x): return ("−" if x < 0 else "") + CUR + f"{abs(x):,.0f}"
def _usd2(x): return ("−" if x < 0 else "") + CUR + f"{abs(x):,.2f}"
def _sg(x): return "+" if x >= 0 else "−"
def _b(x): return ("−" if x < 0 else "") + CUR + (f"{abs(x)/1e12:,.2f} trillion" if abs(x) >= 1e12 else f"{abs(x)/1e9:,.2f} billion")
def _short(x):
    a, s = abs(x), ("−" if x < 0 else "") + CUR
    return s + (f"{a/1e12:.2f}T" if a >= 1e12 else f"{a/1e9:.2f}B" if a >= 1e9 else f"{a/1e6:.1f}M" if a >= 1e6 else f"{a:,.0f}")
def coarse_series(freq):
    """Annual, quarterly, and monthly stocks are not a daily or weekly ledger."""
    return (freq or "annual") not in ("daily", "weekly")

TIER_LABEL = {"official": "Official", "harmonized": "Harmonized", "imf": "IMF estimate"}

def source_tier(p):
    """National release, or a harmonized official dataset (Eurostat or an explicit tier)."""
    if p.get("source_tier") in ("official", "harmonized"):
        return p["source_tier"]
    if "Eurostat" in (p.get("publisher") or ""):
        return "harmonized"
    return "official"

def _src_short(pub, limit=72):
    s = (pub or "").split(" (")[0].strip()
    if len(s) > limit:
        s = s[:limit - 1].rsplit(" ", 1)[0]
    return s

def headline_live(kind, rate, coarse):
    """Whether the big number uses base + rate × elapsed.

    A country ticks whenever a rate exists. Stale and held series have no rate, so they stay
    on the published figure. A state ticks only for a daily or weekly series.
    """
    if not rate:
        return False
    if kind == "state":
        return not coarse
    return True

def country_clock_counts(R, places):
    """Official country pages, plus IMF-panel economies that do not already have one. The US is the homepage."""
    official = [p for p in places if p.get("kind") == "country"]
    path = os.path.join(R, "data", "world_weo_debt.json")
    if not os.path.exists(path):
        return len(official), 0
    import world_build
    D = json.load(open(path))
    live = set()
    for p in official:
        iso = p.get("iso3") or world_build.ISO3.get(p.get("country") or "")
        if iso:
            live.add(iso)
    rest = sum(1 for e in (D.get("economies") or []) if e.get("iso3") not in live and e.get("iso3") != "USA")
    return len(official), rest

def hub_tile(href, name, label, sym, base, rate, t0, pop, demonym, now, stock_label, source="", tier="", stale=False, freeze=False):
    """One hub card. freeze keeps a nonzero rate on the published stock (state cards). A zero rate never ticks."""
    _cur({"currency": {"symbol": sym}})
    live = bool(rate) and not freeze
    shown_rate = rate if live else 0
    v = base + shown_rate * (now - t0) if live else base
    coarse_attr = ' data-coarse="1"' if freeze else ""
    rate_cls = " up" if live and rate > 0 else " dn" if live and rate < 0 else ""
    if stale:
        badge, badge_cls, rate_txt = "STALE", "ann", "shown fixed"
    elif live:
        badge, badge_cls, rate_txt = "PROJECTION", "proj", _rate_txt(rate)
    else:
        badge, badge_cls, rate_txt = "AS OF", "fix", stock_label
    tier_html = f'<span class="badge tier">{E(TIER_LABEL[tier])}</span>' if tier in TIER_LABEL else ""
    pp_html = ""
    if pop:
        pp_html = (f'<div class="pp"><div><span class="l">Per {E(demonym)}</span><span class="num hpp">{_usd2(v / pop)}</span></div>'
                   f'<div><span class="l">{E(stock_label)}</span><span class="num">{_short(base)}</span></div></div>')
    off = f'<div class="off">{E(stock_label)} · {_usd0(base)} · {E(source)}</div>' if source else ""
    return (f'<a class="tile hubt" href="{E(href)}" style="--acc:var(--red);display:block;color:inherit" data-name="{E(name)}" '
            f'data-b="{base}" data-r="{shown_rate}" data-t="{t0}" data-pop="{pop or 0}" data-sym="{E(sym)}"{coarse_attr}>'
            f'<div class="lab"><span>{E(name)}</span><span>{E(label)}</span></div>'
            f'<div class="val num">{_usd0(v)}</div>{pp_html}{off}'
            f'<div class="meta"><span class="rate{rate_cls}">{E(rate_txt)}</span>'
            f'<span class="badge {badge_cls}">{E(badge)}</span>{tier_html}</div></a>')

def _rate_txt(r):
    if not r: return "fixed"
    sg = "+" if r > 0 else "−"
    return f"{sg}{_short(abs(r))[len(CUR):]}/sec · {sg}{_short(abs(r) * 86400)[len(CUR):]}/day"
def _eod(s): return dt.datetime.combine(_d(s), dt.time(23, 59, 59), CT).timestamp()

def texts(p):
    """Wording that differs by place. Defaults are the Texas (state + local, annual, Census) wording."""
    name, freq = p["name"], p.get("frequency", "annual")
    t = {"head": p.get("headline", "state + local debt"), "head_long": p.get("headline_long", "state and local government debt"),
         "subject": p.get("subject", f"{name} state and local governments"),
         "sum_note": p.get("sum_note", "Sum of the official state and local totals below." if len(p["components"]) > 1 else p["components"][0].get("includes", "")),
         "freq": freq, "periodic": freq in ("weekly", "monthly", "quarterly"), "once": {"weekly": "once a week", "monthly": "once a month", "quarterly": "once a quarter"}.get(freq, "once a year"),
         "end": p.get("end_label") or {"weekly": "week-end", "monthly": "month-end", "quarterly": "quarter-end"}.get(freq, "fiscal year-end"), "unit": {"weekly": "week", "monthly": "month", "quarterly": "quarter"}.get(freq, "year"),
         "period": p.get("trend_period", "12 months" if freq in ("weekly", "monthly", "quarterly") else "year"),
         "pace": p.get("trend_pace", "the past 12 months' pace" if freq in ("weekly", "monthly", "quarterly") else "last year's pace"),
         "pop_pub": p["population"].get("publisher_short", "Census Bureau"), "pop_tag": p["population"].get("tag", "Census"),
         "report": {"weekly": "weekly figures", "monthly": "monthly figures", "quarterly": "quarterly figures"}.get(freq, "annual reports")}
    # The trend window is whatever the official history really spans: say "12 months" only when it is about a year (350-380 days), otherwise the true length.
    c0 = p["components"][0]
    if t["periodic"] and "trend_period" not in p and c0.get("prior_as_of") and c0.get("as_of"):
        wd = (_d(c0["as_of"]) - _d(c0["prior_as_of"])).days
        if not 350 <= wd <= 380:
            mo = max(1, round(wd / 30.44)); t["period"] = f"{mo} month" + ("" if mo == 1 else "s"); t["pace"] = f"the past {t['period']}' pace"
    t["pop_pos"] = p["population"].get("possessive", f"the {t['pop_pub']}'s")
    t["Head"] = p.get("hist_label", "State + local" if "headline" not in p else t["head"][0].upper() + t["head"][1:])
    t["rate_phrase"] = "last year's official change per second" if freq not in ("weekly", "monthly", "quarterly") else f"the official change per second over the {'past 12 months' if t['period'] == '12 months' else 'past ' + t['period']}"
    t["pop_tag2"] = p["population"].get("tag", "Census")
    t["after"] = p.get("after_text") or (", after the fiscal year ends" if freq not in ("weekly", "monthly", "quarterly") else ", a few business days after each month-end")
    t["noun"] = p["population"].get("noun", "residents")
    t["noun_full"] = p["population"].get("noun_full", f"{name} {t['noun']}")
    return t

def _gap(T, d0, d1):
    """Note for a change column whose two dates are further apart than one reporting period (a missing month or quarter)."""
    n = (_d(d1) - _d(d0)).days
    lim = {"month": 45, "quarter": 110}.get(T["unit"])
    if not lim or n <= lim: return ""
    return f' <small>over {round(n / 30.44)} months</small>'

def _when(p, d_):
    """How a figure date is labelled: FY2025 (annual, fiscal year-end) or Sep 2026 (monthly, month-end)."""
    if p.get("year_label"): return f"{p['year_label']} {_d(d_).year}"  # e.g. District of Columbia: "Survey year 2024" (Census survey year, not DC's own fiscal year)
    return _d(d_).strftime("%b %Y") if p.get("frequency") in ("weekly", "monthly", "quarterly") else f"FY{_d(d_).year}"

def comp_rate(c):
    if c.get("prior_value") and c.get("prior_as_of"):
        return (c["value"] - c["prior_value"]) / (_eod(c["as_of"]) - _eod(c["prior_as_of"]))
    return None

# One reporting interval, measured from the period-end date the figure is about.
PERIOD_DAYS = {"weekly": 7, "monthly": 31, "quarterly": 92, "annual": 366}

# Days after a period ends before that period's figure is normally published.
# Quarterly uses the Eurostat government-debt window: the Q3 2026 release
# (quarter ending 2026-09-30) is due around 2027-01-22, 114 days after
# quarter-end. National quarterly series that publish sooner are updated by
# their fetcher when the new file appears; the calendar does not mark the
# current quarter stale before this window. Monthly and weekly lags are the
# "about six weeks" and "about a week" cadences already stated on those pages.
# A place file may set release_lag_days when its publisher is slower than that
# default. Mexico's monthly file sets 60, matching Banco de México's "about
# two months". Argentina stays on the 45-day monthly lag.
RELEASE_LAG_DAYS = {"weekly": 10, "monthly": 45, "quarterly": 114, "annual": 90}

def release_lag_days(p):
    freq = p.get("frequency") or "annual"
    if p.get("release_lag_days"):
        return int(p["release_lag_days"])
    return RELEASE_LAG_DAYS.get(freq, 90)

def _one_period_dominates(p):
    """A year-over-year rate driven by one period that reverses the rest of the window.

    Japan's September 2026 quarter fell by more than the three quarters before
    it rose. Extending that year as a daily rate counts the debt down on the
    strength of one quarter. The official stocks stay; the clock does not tick.
    """
    if p.get("kind") != "country":
        return ""
    cs = p.get("components") or []
    if len(cs) != 1:
        return ""
    c = cs[0]
    as_of, prior = c.get("as_of"), c.get("prior_as_of")
    hist = c.get("history") or []
    if not as_of or not prior or len(hist) < 3:
        return ""
    pts = sorted((d, v) for d, v in hist if prior <= d <= as_of)
    if len(pts) < 3:
        return ""
    changes = [pts[i][1] - pts[i - 1][1] for i in range(1, len(pts))]
    if len(changes) < 2:
        return ""
    last, earlier = changes[-1], sum(changes[:-1])
    if earlier == 0 or last == 0 or (last > 0) == (earlier > 0) or abs(last) <= abs(earlier):
        return ""
    return (f"the change from {pts[-2][0]} to {pts[-1][0]} moved the opposite way from the earlier "
            f"periods back to {pts[0][0]}, and that one period is larger than those earlier periods combined, "
            f"so a daily rate would be dominated by that single period")

def freshness(p, today=None):
    """Whether a country clock may still project.

    A series is stale only after the next reporting period's normal publication
    date has passed: one interval after the figure's period-end, plus the
    publisher's release lag. Counting two intervals from the period-end date,
    with no lag, marked the current Eurostat quarter stale on 1 January 2027,
    three weeks before the Q3 release due around 22 January 2027.

    A series whose latest period reverses, and outweighs, the rest of its
    trend window is held for the same reason an extreme IMF change is held:
    that one period is not a pace to extend. The official figure stays.
    """
    today = today or dt.datetime.now(CT).date()
    freq = p.get("frequency") or "annual"
    period = PERIOD_DAYS.get(freq, 366)
    lag = release_lag_days(p)
    as_of = max(c["as_of"] for c in p["components"])
    age = (today - _d(as_of)).days
    stale_after = period + lag
    stale = p.get("kind") == "country" and age > stale_after
    reversal = "" if stale else _one_period_dominates(p)
    if stale:
        why = (f"the latest official figure is {age} days old. The next {freq} release is normally published "
               f"{lag} days after the period ends ({period} days), and that date has passed, so the series is "
               f"stale and there is no current trend to project")
    elif reversal:
        why = reversal
    elif p.get("hold_trend"):
        why = p.get("hold_why") or ""
    else:
        why = ""
    return {"stale": stale, "age": age, "period": period, "lag": lag, "stale_after": stale_after,
            "freq": freq, "reversal": bool(reversal),
            "held": bool(p.get("hold_trend") or stale or reversal), "hold_why": why}

# Shown wherever a held clock (stale, hold_trend, or no rate) would otherwise say it projects or ticks.
HELD_FIXED = "The figure is shown fixed at the last official value until a newer official release."

_PROJ_CLAUSE = re.compile(
    r",?\s*so the live number is a straight-line projection\b.*?[.]",
    re.I | re.S,
)
_CLAIM_PHRASES = re.compile(
    r"\b(?:the clock still projects|the clock projects|live clock projects|"
    r"the live number is a straight-line projection|the live number is a projection|"
    r"the ticking number|the one ticking|projects forward|projects the \d)\b",
    re.I,
)
_CLAIM_NEG = re.compile(
    r"\b(?:does not|doesn't|do not|without ticking|not ticking|shown fixed|"
    r"not a projection|not projected|is not projected|no current trend to project|no defensible trend)\b",
    re.I,
)
_HELD_EXTRA = re.compile(
    r"projection labelled|straight-line projection|live per-\w+ figure (?:rises|falls) only with the debt",
    re.I,
)

def _sentence_end(text, i):
    """A sentence boundary. The dot inside a decimal (6,352.9) is not one."""
    ch = text[i]
    if ch not in ".!?":
        return False
    if ch == "." and i > 0 and text[i - 1].isdigit() and i + 1 < len(text) and text[i + 1].isdigit():
        return False
    return True

def _sentence_span(text, at):
    i = at - 1
    while i >= 0 and not _sentence_end(text, i):
        i -= 1
    start = 0 if i < 0 else i + 1
    j = at
    while j < len(text) and not _sentence_end(text, j):
        j += 1
    if j < len(text):
        j += 1
    return start, j

def prose_for_clock(text, ticking):
    """Keep projection copy on a clock that ticks. A held clock says the figure is fixed."""
    if ticking or not text:
        return text or ""
    out = _PROJ_CLAUSE.sub(". " + HELD_FIXED, text)
    pos = 0
    while True:
        m = _CLAIM_PHRASES.search(out, pos)
        if not m:
            break
        start, end = _sentence_span(out, m.start())
        if _CLAIM_NEG.search(out[start:end]):
            pos = m.end()
            continue
        prefix = out[:start].rstrip()
        gap = " " if prefix else ""
        out = prefix + gap + HELD_FIXED + out[end:]
        pos = len(prefix) + len(gap) + len(HELD_FIXED)
    out = re.sub(r"\.\s*\.\s*", ". ", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    while (HELD_FIXED + " " + HELD_FIXED) in out:
        out = out.replace(HELD_FIXED + " " + HELD_FIXED, HELD_FIXED)
    return out.strip()

def projection_claims(text):
    """Phrases that say a clock projects or ticks. A negation in that sentence does not count,
    except for labels that are never used as a denial ('projection labelled', a per-person tick)."""
    if not text:
        return []
    hits = []
    for m in _CLAIM_PHRASES.finditer(text):
        start, end = _sentence_span(text, m.start())
        if _CLAIM_NEG.search(text[start:end]):
            continue
        hits.append(m.group(0))
    for m in _HELD_EXTRA.finditer(text):
        hits.append(m.group(0))
    return hits

def _cv_hits(p):
    """Census coefficients of variation at or above 10%, the point a sampling-error note is shown on the page."""
    hits = []
    for c in p.get("components") or []:
        m = re.search(r"coefficient of variation for \d{4}: ([\d.]+)%", c.get("includes") or "")
        if m and float(m.group(1)) >= 10:
            hits.append((c.get("short") or "local debt", float(m.group(1))))
    if p.get("total_cv") is not None and float(p["total_cv"]) >= 10:
        hits.append(("the state and local total", float(p["total_cv"])))
    return hits

def sampling_note(p):
    if p.get("kind") != "state":
        return ""
    hits = _cv_hits(p)
    if not hits:
        return ""
    bits = ", ".join(f"{v:.2f}% on {n}" for n, v in hits)
    return (f'<p class="src"><b>High sampling error.</b> Census coefficient of variation: {E(bits)}. '
            f'The estimate can be far from the true amount.</p>')

def calc(p):
    """Totals and the labelled trend. The trend is None when the series is held or stale, or a component has no prior figure."""
    cs = p["components"]
    total = sum(c["value"] for c in cs)
    fresh = freshness(p)
    rates = [None if fresh["held"] else comp_rate(c) for c in cs]
    rate = sum(rates) if all(r is not None for r in rates) and not fresh["held"] else None
    return {"total": total, "t0": max(_eod(c["as_of"]) for c in cs), "rate": rate, "rates": rates,
            "as_of": max(c["as_of"] for c in cs), "same_date": len({c["as_of"] for c in cs}) == 1,
            "held": fresh["held"], "stale": fresh["stale"], "hold_why": fresh["hold_why"], "age_days": fresh["age"]}

def nav_html(places, depth, current=None, cls="pl"):
    """Place nav: United States, then one link per section that has a live place, then Embed."""
    up = "../" * depth
    kinds = {p["kind"] for p in places}
    items = [(up or "./", "United States", current == "us")]
    items += [(f"{up}{d}/", lab, current == k) for k, d, lab, _ in SECTIONS if k in kinds]
    if WORLD and "country" in kinds: items.append((f"{up}world/", "World", current == "world"))
    items.append((f"{up}embed/", "Embed", current == "embed"))
    return f'<nav class="{cls}">' + "".join(f'<a href="{h}"{" class=on" if on else ""}>{lab}</a>' for h, lab, on in items) + "</nav>"

def hub_label(places, short=False):
    """Data-driven name for the hub, from the kinds that have a live place (never names places that aren't live)."""
    kinds = {p["kind"] for p in places}
    w = "state & country" if kinds >= {"state", "country"} else "country" if kinds == {"country"} else "state"
    return w if short else f"{w} debt clocks"

def index(places, now):
    """Machine-readable list of every live place (api/places.json and the homepage card).
    value(t) = base + rate * (t - t0); rate is 0 when the place has no official trend."""
    sec = {k: d for k, d, _, _ in SECTIONS}
    out = []
    for p in sorted(places, key=lambda x: (x["kind"], x["name"])):
        c = calc(p)
        out.append({"slug": p["slug"], "name": p["name"], "kind": p["kind"], "country": p.get("country"), "region_code": p.get("region_code"),
                    "demonym": p.get("demonym", "resident"), "label": p.get("headline", "state + local debt" if p["kind"] == "state" else "government debt"),
                    "currency": (p.get("currency") or {}).get("code", "USD"), "sym": (p.get("currency") or {}).get("symbol", "$"), "frequency": p.get("frequency", "annual"),
                    "base": c["total"], "base_date": c["as_of"], "t0": c["t0"], "rate": c["rate"] or 0,
                    "population": p["population"]["value"], "publisher": p.get("publisher"), "url": f'/{sec[p["kind"]]}/{p["slug"]}/',
                    "tier": source_tier(p) if p["kind"] == "country" else "", "stale": bool(c["stale"])})
    default = DEFAULT_PLACE if any(x["slug"] == DEFAULT_PLACE for x in out) else (out[0]["slug"] if out else None)
    return {"_doc": "Live place clocks on everydebtclock.com. value(t) = base + rate * (t - t0), t in Unix seconds; rate 0 = official figure, not projected. url is root-relative (starts with /) so a crawler does not join it onto the page it was found on.",
            "generated": dt.datetime.fromtimestamp(now, CT).isoformat(timespec="seconds"), "default": default, "hub": "/states/", "hub_label": "All " + hub_label(places), "places": out}

def site_href(url, up=""):
    """A root-relative url is used as written. A path without a leading slash is joined under `up`."""
    if not url:
        return up or "./"
    if url.startswith("/"):
        return url
    return f"{up}{url}"

def _site_footer(prefix, lead="Every Debt Clock"):
    """The shared footer (terms, privacy, do-not-sell). prefix is '../' or '../../'."""
    import site_chrome
    return site_chrome.site_footer(prefix, lead=lead)


def build(R, SITE, with_analytics, PAGE_CSS, ANS_CSS, og, stamp, now):
    global FUND_BY_PLACE
    places = load(R)
    import fund_data
    mapped, unmapped = fund_data.map_funds(places)
    FUND_BY_PLACE = mapped
    on_weo = {s for slugs in fund_data._ISO_PAGES.values() for s in slugs}
    shown = [f["slug"] for f in unmapped if f["slug"] in on_weo]
    omitted = [f for f in unmapped if f["slug"] not in on_weo]
    print(f"funds on clock pages: {sum(len(v) for v in mapped.values())}")
    if shown:
        print("funds attached on the owner country clock: " + ", ".join(shown))
    if omitted:
        bits = []
        for f in omitted:
            why = "no exact as-of date" if f["slug"] in fund_data.NO_EXACT_DATE else (f.get("assets") or {}).get("basis")
            bits.append(f"{f['slug']} ({why}, {f.get('country')})")
        print("funds left off: " + ", ".join(bits))
    urls = []
    os.makedirs(f"{R}/api", exist_ok=True)
    with open(f"{R}/api/places.json", "w") as f: json.dump(index(places, now), f, indent=1)
    ex.check(places)
    with open(f"{R}/api/search.json", "w") as f: json.dump(ex.search_index(places), f, separators=(",", ":"))
    os.makedirs(f"{R}/og/places", exist_ok=True)
    for k, d, lab, desc_ in SECTIONS:
        live = [p for p in places if p["kind"] == k]
        if not live: continue
        for p in live: urls.append(place_page(R, SITE, with_analytics, og, stamp, now, p, d, places))
        urls.append(index_page(R, SITE, with_analytics, PAGE_CSS, ANS_CSS, k, d, lab, desc_, live, places, now))
    return urls

def meta_head(SITE, url, title, desc, img, depth, extra_css="", ld="", css_link=True):
    up = "../" * depth
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Every Debt Clock"><meta property="og:url" content="{url}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{SITE}/{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{SITE}/{img}">
<meta name="theme-color" content="#07090d"><link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
{f'<link rel="stylesheet" href="{up}style.css">' if css_link else ''}<style>{extra_css}</style>
{ld}</head><body>"""

# small additions on top of style.css (kept here so the US homepage is untouched)
PL_CSS = """.hero .stockline{margin:8px 0 2px;font-size:14px;color:var(--mut);line-height:1.45}.hero .stockline .l{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim)}.hero .stockline b{color:#fff;font-weight:750;font-size:clamp(18px,4vw,26px)}
.ppbig{margin:8px 0 2px}.ppbig .l{display:block;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut)}
.ppbig .num{display:block;font-weight:750;font-size:clamp(26px,7vw,40px);line-height:1.1;color:#fff;font-variant-numeric:tabular-nums}
.ppbig .note{display:block;color:var(--mut);font-size:12px;margin-top:2px}
.funds{margin:8px 0 22px}.fundclock{border:1px solid var(--line);border-radius:14px;background:#121925;padding:12px 14px;margin:0 0 10px}
.fundclock h3{margin:0 0 4px;font-size:16px}.fundv{font-size:clamp(22px,6vw,36px);font-weight:750;color:#fff;margin:2px 0 4px;line-height:1.1}
.fundmeta,.fundpp{color:var(--mut);font-size:13px;margin:4px 0}.fundpp .l{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase}
.fundpp b{color:#fff;font-size:clamp(18px,4.8vw,26px);font-weight:700}.fundpp .note{display:block;font-size:12px}
.brand a,.brand{color:inherit}.tile .pp{grid-template-columns:1fr 1fr}.wcc .x b{color:var(--txt);font-weight:600}
.trio>div,.grid>.tile{min-width:0}@media (min-width:641px){.tile.l1 .val{font-size:21px}.tile.l2 .val{font-size:18px}.tile.l3 .val{font-size:16px}}.meta .badge{white-space:normal}.trio .num{overflow-wrap:anywhere}
.tw{overflow-x:auto;max-width:100%;min-width:0;-webkit-overflow-scrolling:touch}
@media (max-width:640px){.grid.dense .tile .val{font-size:clamp(11px,3.1vw,16px);overflow-wrap:anywhere}#details,.det{overflow-x:auto}table.v td,table.v th{padding:6px 5px}table.v td.num{white-space:nowrap}}
details.det{margin:8px 0}details.det summary{cursor:pointer;color:var(--blue);font-size:13px;margin:6px 0}
table.v tr.sub td{color:var(--mut);font-size:12px}table.v td.num{text-align:right}.dnote{color:var(--mut);font-size:12.5px}
.badge.ann{border-color:#5a3a12;color:var(--amber)}
#details table.v td{color:var(--txt)}#details table.v tr.sub td{color:var(--mut);padding-left:22px}#details h3{color:var(--txt);margin:18px 0 4px}
.hero .sec2{margin-top:10px;padding-top:9px;border-top:1px dashed var(--line);font-size:13px;color:var(--mut);line-height:1.45}.hero .sec2 b{color:var(--txt);font-size:15px;margin:0 4px}.hero .sec2 .l{color:var(--dim);text-transform:uppercase;letter-spacing:.04em;font-size:11px}.hero .sec2 .note{display:block;font-size:12px}
.hero h1.figline{font-size:15px;font-weight:650;line-height:1.45;margin:8px 0 12px;max-width:40rem;letter-spacing:0}
.facts{margin:8px 0 12px;padding-left:18px}.facts li{margin:6px 0}#facts .answer{font-size:16px;line-height:1.45;color:var(--txt)}
.dchart{width:100%;height:auto;margin:8px 0;display:block}
#federal p,#federal li{overflow-wrap:anywhere}#federal h3{font-size:15px;margin:16px 0 6px}#federal .src{color:var(--mut);font-size:12.5px}#federal .val{overflow-wrap:anywhere}
@media (max-width:640px){#federal .grid.dense{grid-template-columns:1fr}#federal .pp .num{overflow:visible;text-overflow:unset;white-space:normal}}"""

def tile_html(tid, label, value_txt, acc, badge, rate_txt="fixed", pp=None, tick=None, dlg=None, wide=False):
    """One tile in the US homepage style. tick = (base, rate, t0) makes the value tick; dlg = dict for the tap dialog."""
    data = ""
    if tick: data += f' data-b="{tick[0]}" data-r="{tick[1]}" data-t="{tick[2]}"'
    if dlg: data += f" data-d='{_json_attr(dlg)}'"
    pph = ""
    if pp:
        pph = '<div class="pp">' + "".join(f'<div><span class="l">{E(l)}</span><span class="num"{f" data-pp={chr(34)}{dv}{chr(34)}" if dv else ""}>{E(v)}</span></div>' for l, v, dv in pp) + "</div>"
    n = len(value_txt); lv = " l3" if n >= 25 else " l2" if n >= 22 else " l1" if n >= 19 else ""
    return (f'<div class="tile{" fixed" if not tick else ""}{" wide" if wide else ""}{lv}" id="t-{tid}" style="--acc:{acc}"{data}>'
            f'<div class="lab"><span>{E(label)}</span></div><div class="val num">{E(value_txt)}</div>{pph}'
            f'<div class="meta"><span class="rate{" up" if tick and tick[1] > 0 else ""}">{E(rate_txt)}</span>{badge}</div></div>')

def place_page(R, SITE, with_analytics, og, stamp, now, p, sec_dir, places):
    _cur(p); T = texts(p)
    c = calc(p); pop = p["population"]; cs = p["components"]; name = p["name"]; dem = p.get("demonym", "resident")
    pub = p.get("publisher", "official data")
    rep = p.get("reporter", name); rep_its = p.get("reporter_its", "its")  # who reports the headline figure (e.g. "The Census Bureau" / "California's")
    url = f"{SITE}/{sec_dir}/{p['slug']}/"
    t0, rate = c["t0"], c["rate"]
    proj = c["total"] + (rate * (now - t0) if rate else 0)
    pp_off = c["total"] / pop["value"]
    as_of = _fd(c["as_of"]); fy = _d(c["as_of"]).year
    prior_total = sum(x["prior_value"] for x in cs) if rate else None
    yr_change = c["total"] - prior_total if rate else None
    days = (_d(c["as_of"]) - _d(cs[0]["prior_as_of"])).days if rate else None
    up_ = (rate or 0) >= 0
    # Search-targeted wording, one rule for every place (the JSON "title" is no longer used): countries match "<name> national debt" and
    # "<name> debt clock"; states match "<state> debt", "<state> state debt" and "<state> debt clock".
    is_state = p["kind"] == "state"
    coarse = coarse_series(p.get("frequency", "annual"))
    # States keep a coarse official stock as the headline. A country with a rate shows the projection there.
    ticks = bool(rate) and not coarse
    live_head = headline_live(p["kind"], rate, coarse)
    lv = "" if coarse else ("Live " if ticks else "")
    title = (f"{name} State & Local Debt Clock: {lv}Debt, Official Census Data" if is_state else f"{name} National Debt Clock: {lv}Debt, Official Data")
    if p.get("seo_title"): title = p["seo_title"].format(lv=lv)  # optional per-place override (District of Columbia: no state level)
    import quotable
    _src_url = cs[0].get("source_url") or ""
    _claim = f"{name} {T['head_long']} is {_b(c['total'])}"
    try:
        _h1_plain, h1_html = quotable.asof_pair(_claim, as_of, [(pub, _src_url)])
    except ValueError:
        _h1_plain, h1_html = quotable.asof_pair(_claim, as_of, [(pub.split(" (")[0], _src_url)])
    h1 = _h1_plain
    if is_state and p["slug"] == "district-of-columbia":
        keyword = "Washington, DC Debt Clock"
    elif is_state:
        keyword = f"{name} Debt Clock: State & Local Government Debt"
    else:
        keyword = f"{name} National Debt Clock"
    _dn = p.get("seo_desc_noun")  # optional: full noun phrase for the description's opening
    src_short = pub.split(" (")[0]
    if len(src_short) > 60:
        src_short = src_short[:57].rsplit(" ", 1)[0]
    if _dn:
        lead = _dn[0].upper() + _dn[1:]
    else:
        noun = "state and local debt" if is_state else (T["head"] or "national debt")
        lead = f"{name} {noun}"
    desc = f"{lead}: {_b(c['total'])} as of {as_of}. Source: {src_short}."
    if len(desc) > 170:
        desc = f"{lead}: {_b(c['total'])} as of {as_of}."
    img = f"og/places/{p['slug']}.png"
    if og:
        og_total = proj if live_head else c["total"]
        og(f"{R}/{img}", f"{name} {T['head']} · {'projection' if live_head else 'as of ' + as_of}", _usd0(og_total),
           [(f"Per {dem} ({T['pop_tag']} pop.)", _usd2((proj if live_head else c['total']) / pop["value"])), (f"Official, {as_of}", _usd0(c["total"]))],
           (f"{_sg(rate)}{_short(abs(rate) * 86400)}/day" if live_head else "AS OF"), "#ff4d5e",
           f"{pub}, {_when(p, c['as_of'])} official\nprojected at {T['pace']} · {T['freq']} data" if live_head else f"{pub}, as of {as_of}")
    _based = sorted({x["source_url"] for x in cs} | {pop["source_url"]})
    ld = '<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org", "@type": "Dataset", "name": f"{name} {T['head_long']}", "description": desc, "url": url,
        "isAccessibleForFree": True,
        "license": {"@type": "CreativeWork", "name": "Free to use with credit", "url": SITE + "/terms/"},
        "creator": [{"@type": "Organization", "name": pub, "url": _src_url},
                    {"@type": "Organization", "name": "Every Debt Clock", "url": SITE + "/"}],
        "publisher": {"@type": "Organization", "name": "Every Debt Clock", "url": SITE + "/"},
        "creditText": pub, "dateModified": c["as_of"][:10],
        "citation": {"@type": "CreativeWork", "name": pub, "url": _src_url,
                     "creator": {"@type": "Organization", "name": pub, "url": _src_url}},
        "spatialCoverage": {"@type": "Place", "name": name},
        "temporalCoverage": f"{min(h[0] for x in cs for h in x.get('history', [[x['as_of']]]))}/{c['as_of']}",
        "isBasedOn": _based}).replace("</", "<\\/") + "</script>"
    facts_html = ""
    federal_html = ""
    if is_state:
        import state_facts
        import state_federal
        facts_html, facts_ld = state_facts.for_page(R, p)
        ld += facts_ld
        federal_html = state_federal.section(R, p, now, tile_html, url, f"{SITE}/{img}")

    proj_badge = f'<span class="badge proj" title="Projected every frame from the official figure of {E(as_of)}">PROJECTED · from {E(as_of)}</span>'
    fix_badge = lambda d_: f'<span class="badge fix" title="Official figure that does not change until the next official report">FIXED · {E(_fd(d_))}</span>'
    ann_badge = f'<span class="badge ann" title="{E(p.get("cadence", ""))}">{T["freq"].upper()} DATA · reported {T["once"]}</span>'
    src_list = list(dict.fromkeys([(x["source_name"], x["source_url"]) for x in cs])) + [(pop["source_name"], pop["source_url"])] + list(dict.fromkeys([(q["source_name"], q["source_url"]) for q in ([p["secondary"]] + p["secondary"].get("parts", []) if p.get("secondary") else [])])) + [(s_["name"], s_["url"]) for s_ in p.get("extra_sources", [])]
    sec2 = p.get("secondary")  # optional: the place's own, fresher official figure on a narrower scope, shown under the headline (never added to it)

    def dlg(label, method, src_name, src_url, locator="", base=None, r=None, official=None):
        return {"l": label, "m": prose_for_clock(method, bool(rate)), "s": src_name, "u": src_url, "loc": locator, "b": base, "r": r, "t0": t0 if r else None,
                "o": official, "share": url, "img": f"{SITE}/{img}"}

    # ---- header (same as the US homepage), jump nav adapted to the place's sections
    jump = [("changed", "What changed"), ("debt", "Debt")] + [(x["key"], x["short"]) for x in cs] + [("people", f"Per {dem}"), ("details", "Details"), ("method", "Method")]
    if is_state:
        jump = [("federal", "Federal"), ("facts", "Figures"), ("faq", "Questions")] + jump
    header = (f'<header class="top"><div class="topin"><a class="brand" href="../../">EVERY <b>DEBT</b> CLOCK</a>{nav_html(places, 2, p["kind"], "plnav")}'
              f'<span class="live"><span class="dot"></span><span>Official data through {E(as_of)} · {T["freq"]}</span></span></div>'
              f'<nav class="jump">' + "".join(f'<a href="#{i}">{E(t)}</a>' for i, t in jump) + "</nav></header>")

    # ---- intro (mirrors the US intro paragraph: official figure first, then how the clock projects)
    parts = " and ".join(f"{_b(x['value'])} of {E(x['label'].lower())}" for x in cs)
    # When the latest reporting period went the other way from the clock's trend (or is a small fraction of it), say so on the page.
    recent = ""
    if rate and T["periodic"] and all(x.get("history") for x in cs):
        _ds = sorted(set.intersection(*[{h[0] for h in x["history"]} for x in cs]))
        _hv = lambda d_: sum(dict(map(tuple, x["history"]))[d_] for x in cs)
        if _ds and _ds[-1] == c["as_of"]:
            _c = [d_ for d_ in _ds[:-1] if 60 <= (_d(c["as_of"]) - _d(d_)).days <= 130]
            if _c:
                _p = min(_c, key=lambda d_: abs((_d(c["as_of"]) - _d(d_)).days - 91)); _g = (_d(c["as_of"]) - _d(_p)).days
                _r = (_hv(c["as_of"]) - _hv(_p)) / (_g * 86400)   # per second, like rate
                if _r * rate < 0 or abs(_r) < 0.25 * abs(rate):
                    _sd = lambda v: ("+" if v >= 0 else "−") + _short(abs(v) * 86400)   # signed amount per day
                    recent = (f"Recent pace differs: over the latest {_g} days ({_fd(_p)} → {as_of}) the official figure changed {'+' if _r >= 0 else '−'}{_short(abs(_r) * _g * 86400)} "
                              f"({_sd(_r)}/day), while the clock runs at {_sd(rate)}/day, the trend over the latest {T['period']}, so the ticking number {'is moving against the latest change' if _r * rate < 0 else 'may run ahead of the latest change'}.")
    if rate and not is_state:
        proj_txt = (f"The large figure is a projection from the official {as_of} stock at {T['pace']} "
                    f"(about {_short(abs(rate) * 86400)} a day{'' if up_ else ' less'}), "
                    f"the official change from {_fd(cs[0]['prior_as_of'])} to {as_of}. "
                    f"It is not a new official total. {E(rep)} reports {E(rep_its)} debt {T['once']}, not daily. "
                    f"The official figure is {_usd0(c['total'])} as of {as_of}. Source: {E(pub)}."
                    + (" " + E(recent) if recent else ""))
    elif rate and coarse:
        proj_txt = (f"The large figure is the official {as_of} stock and does not tick. "
                    f"The projection beside it continues {T['pace']} (about {_short(abs(rate) * 86400)} a day{'' if up_ else ' less'}), "
                    f"the official change from {_fd(cs[0]['prior_as_of'])} to {as_of}. "
                    f"That projection is not a new official total. {E(rep)} reports {E(rep_its)} debt {T['once']}, not daily."
                    + (" " + E(recent) if recent else ""))
    elif rate:
        proj_txt = (f"The clock above starts from that official figure and projects forward at {T['pace']} (about {_short(abs(rate) * 86400)} a day{'' if up_ else ' less'}), "
                    f"the official change from {_fd(cs[0]['prior_as_of'])} to {as_of}. {E(rep)} reports {E(rep_its)} debt {T['once']}, not daily, so the ticking number is a projection, not an official figure; "
                    f"it re-bases when the next {T['report']} come out." + (" " + E(recent) if recent else ""))
    elif c.get("held") and c.get("hold_why"):
        proj_txt = (f"{E(rep)} reports {E(rep_its)} debt {T['once']}, not daily. This page shows the official figure for {as_of} and does not tick it forward, because {E(c['hold_why'])}. {HELD_FIXED}")
    else:
        proj_txt = (f"{E(rep)} reports {E(rep_its)} debt {T['once']} and only one official figure is available. {HELD_FIXED}")
    others = [o for o in places if o["slug"] != p["slug"]]
    crumb = ('<div class="crumb"><a href="../../">← US national debt clock</a><span>·</span>'
             f'<a href="../../{sec_dir}/">All {"US state" if is_state else "country"} debt clocks</a>' + ('<span>·</span><a href="../../world/">World debt clock</a>' if WORLD else "") + '</div>')

    # ---- hero (same block and labels as the US hero)
    hero_d = dlg(f'{name} {T["head"]}', T["sum_note"], pub, cs[0]['source_url'], cs[0].get("source_locator", "") if len(cs) == 1 else "", base=c['total'], r=rate if live_head else None, official=f"{_usd0(c['total'])} as of {as_of}")
    country_head = live_head and not is_state
    if country_head:
        kicker = "Projection"
        live_attr = f' data-live="{E(kicker)}"'
    elif coarse:
        kicker = f"As of {as_of}"
        live_attr = ""
    elif rate:
        kicker = f"Projection · as of {as_of}"
        live_attr = f' data-live="{E(kicker)}"'
    elif c.get("stale"):
        kicker = f"STALE · as of {as_of}"
        live_attr = ""
    else:
        kicker = f"As of {as_of}"
        live_attr = ""
    coarse_attr = "" if country_head else (' data-coarse="1"' if coarse else "")
    pp_live = live_head
    pp_now = (proj if pp_live else c["total"]) / pop["value"]
    pp_attr = f' data-pp="{pop["value"]}"' if pp_live else ""
    pp_basis = "Projection" if country_head else ("Live total" if pp_live else "Official total")
    pp_note = (f'Projection ÷ {pop["value"]:,} {E(T["noun"])} ({E(T["pop_tag"])}, {_fd(pop["as_of"])}). '
               f'The official stock ÷ the same population is {_usd2(pp_off)}.' if country_head else
               f'{pp_basis} ÷ {pop["value"]:,} {E(T["noun"])} ({E(T["pop_tag"])}, {_fd(pop["as_of"])}).')
    hero = (f'<div class="hero lead" id="t-total" data-b="{c["total"]}" data-r="{rate or 0}" data-t="{t0}"{coarse_attr} data-d=\'{_json_attr(hero_d)}\'>'
            f'<div class="k"{live_attr}>{E(kicker)}</div><div class="big num" id="hv">{_usd0(proj if live_head else c["total"])}</div>')
    if country_head:
        hero += (f'<div class="stockline"><span class="l">Official figure</span> <b class="num">{_usd0(c["total"])}</b> '
                 f'<span class="note">as of {E(as_of)}. Source: {E(pub)}. '
                 f'The headline is a projection from that stock ({_rate_txt(rate)}), not a new official total.</span></div>')
    hero += (f'<div class="ppbig"><span class="l">Per {E(dem)}</span><span class="num" id="pp-person"{pp_attr}>{_usd2(pp_now)}</span>'
             f'<span class="note">{pp_note}</span></div>')
    if country_head:
        hero += (f'<div class="sub"><span>{_rate_txt(rate)}</span> <span class="note">projection from the official change over the latest {T["period"]} '
                 f'({_fd(cs[0]["prior_as_of"])} → {as_of}, {days} days); {E(rep)} reports {T["once"]}</span>'
                 + (f' <span class="note">{E(recent)}</span>' if recent else "")
                 + f' <span>Since you opened this page: <span class="num" id="hs">{CUR}0</span> {"more" if up_ else "less"} debt</span></div>')
    elif coarse and rate:
        hero += (f'<div class="sub"><span class="badge proj">PROJECTION</span> <span class="num" id="hp">{_usd0(proj)}</span> '
                 f'<span class="note">This smaller figure is a straight line from the {E(as_of)} stock ({_rate_txt(rate)}). '
                 f'The large figure above is the official stock and does not tick. {E(rep)} reports {T["once"]}, so the projection is not an official total.</span></div>')
    elif rate:
        hero += (f'<div class="sub"><span>{_rate_txt(rate)}</span> <span class="note">projection: official change over the latest {T["period"]} ({_fd(cs[0]["prior_as_of"])} → {as_of}, {days} days); {E(rep)} reports {T["once"]}</span>'
                 + (f' <span class="note">{E(recent)}</span>' if recent else "") + f' <span>Since you opened this page: <span class="num" id="hs">{CUR}0</span> {"more" if up_ else "less"} debt</span></div>')
    else:
        fixed_note = "STALE · shown fixed, not ticking" if c.get("stale") else ("shown fixed, not ticking" if c.get("held") else "one official figure available")
        hero += f'<div class="sub"><span>as of {E(as_of)}</span> <span class="note">{E(rep)} reports {T["once"]}; {fixed_note}</span></div>'
    trio_x = [(x["short"] + " · official " + _fd(x["as_of"]), _usd0(x["value"])) for x in cs[:2]] if len(cs) > 1 else \
             [(f"Official · {_fd(c['as_of'])}", _usd0(c["total"]))]
    trio_x += [(h["label"], h["value"]) for h in p.get("hero_extra", [])]
    hero += ('<div class="trio">'
             + "".join(f'<div><span class="l">{E(l)}</span><span class="num">{E(v)}</span></div>' for l, v in trio_x[:2]) + "</div>"
             + (f'<div class="sec2"><span class="l">{E(sec2["label"])} · official {E(_fd(sec2["as_of"]))}</span> <b class="num">{_usd0(sec2["value"])}</b> '
                f'<span class="note">{E(sec2["publisher"])}. {E(prose_for_clock(sec2["scope"], bool(rate)))}</span></div>' if sec2 else "")
             + f'<div class="meta" style="margin-top:10px">{proj_badge if live_head else fix_badge(c["as_of"])}{ann_badge}'
             + ('<span class="badge ann">STALE</span>' if c.get("stale") else "")
             + f'<span class="badge">source: {E(pub)}</span></div>'
             + sampling_note(p)
             + '</div>')
    intro = (f'<section class="intro" id="intro"><p class="quote asof">{h1_html}</p><h1>{E(keyword)}</h1>{crumb}'
             f'<p>{E(T["subject"])} owed <b>{_usd0(c["total"])}</b> ({_b(c["total"])}) '
             + (f'on <b>{as_of}</b>' if T["periodic"] else f'in Census survey year {fy} (dated <b>{as_of}</b>)' if p.get("year_label") else f'at the end of fiscal year {fy} (<b>{as_of}</b>)') + ', according to '
             + " and ".join(("" if n_.startswith("Eurostat") else "the ") + f'<a href="{E(u_)}" rel="noopener">{E(n_)}</a>' for u_, n_ in dict.fromkeys((x["source_url"], x["source_name"].split(" (")[0]) for x in cs))
             + (f': {parts}' if len(cs) > 1 else '') + f'. {E(prose_for_clock(p.get("scope_note", ""), bool(rate)))}{" " if p.get("scope_note") else ""}That is <b>{_usd2(pp_off)} per {E(dem)}</b>: the debt divided by {E(T["pop_pos"])} estimate of {pop["value"]:,} {E(T['noun_full'])} on {_fd(pop["as_of"])}. {proj_txt}</p>'
             + ("" if is_state else f'<p>Source tier: {"harmonized official dataset" if ("Eurostat" in pub or p.get("source_tier") == "harmonized") else "official national series"}. As of {as_of}. Coverage: {E(p.get("world_measure") or p.get("headline_long") or T["head"])}.</p>')
             + (f'<p>{E(prose_for_clock(p["intro_extra"], bool(rate)))}</p>' if p.get("intro_extra") else "")
             + (_world_line(p, name, pub, as_of) if not is_state else "")
             + '</section>')

    # ---- What changed: official annual figures, newest first, with a NOW card (mirrors the US recent-closes strip)
    wc = ""
    if all(x.get("history") for x in cs):
        ds = sorted(set.intersection(*[{h[0] for h in x["history"]} for x in cs]), reverse=True)
        H = {d_: [dict(map(tuple, x["history"]))[d_] for x in cs] for d_ in ds}
        def dl(v): return f'<span class="{"up" if v > 0 else "dn" if v < 0 else ""}">{"+" if v >= 0 else "−"}{_short(abs(v))}</span>'
        cards = ""
        # Latest official total and its one-year change only. Older years stay off the page.
        for i, d_ in enumerate(ds[:1]):
            tot = sum(H[d_]); prev = ds[i + 1] if i + 1 < len(ds) else None
            cards += (f'<div class="wcc"><div class="d">{_when(p, d_)} · {_fd(d_)}</div><div class="v num">{_short(tot)}</div>'
                      + (f'<div class="x">{"change" if T["periodic"] else "year"} {dl(tot - sum(H[prev]))}{_gap(T, prev, d_)}</div>' + ("".join(f'<div class="x">{E(x["short"].split()[0].lower())} {dl(H[d_][k] - H[prev][k])}</div>' for k, x in enumerate(cs)) if len(cs) > 1 else "") if prev else f'<div class="x">earliest {T["unit"]} shown</div>')
                      + (f'<div class="x">per {E(dem)} <b>{_usd0(tot / pop["value"])}</b></div>' if d_ == pop.get("debt_match_date", c["as_of"]) else "") + "</div>")
        now_card = (f'<div class="wcc now"><div class="d">NOW · projected</div><div class="v num" id="wcn">{_short(proj)}</div>'
                    f'<div class="x">vs last official <span class="num" id="wcd">{_sg(proj - c["total"])}{_short(abs(proj - c["total"]))}</span></div>'
                    f'<div class="x">per {E(dem)} <span class="num" data-pp="{pop["value"]}">{_usd0(proj / pop["value"])}</span></div></div>') if rate else ""
        wc = (f'<section id="changed"><div class="sh"><span class="bar" style="background:var(--red)"></span><h2>What changed</h2>'
              f'<span class="h2n">Latest official total and the one-year change · {E(pub)} · published {T["once"]}{T["after"]}</span></div>'
              f'<div class="wc">{now_card}{cards}</div>'
              f'<div class="legend">{E(prose_for_clock(p.get("legend") or f"{name} debt is reported once a year, at fiscal year-end. Real borrowing happens in lumps when bonds are sold and is repaid on schedules, so the live number is a straight-line projection between official reports, shown here next to the official totals.", bool(rate)))}</div></section>')

    # ---- Debt overview tiles (mirror the US "National debt" grid where Texas has an equivalent)
    tiles = [tile_html("combined", f"{name} {T['head']}", _usd0(proj if ticks else c["total"]), ACC[0], proj_badge if ticks else fix_badge(c["as_of"]), _rate_txt(rate) if ticks else f"as of {as_of}",
                       pp=[(f"Per {dem} ({'projected total ÷ ' if ticks else ''}{T['pop_tag']} pop.)", _usd2((proj if ticks else c['total']) / pop["value"]), pop["value"] if ticks else None), ("Official total", _short(c["total"]), None)],
                       tick=(c["total"], rate, t0) if ticks else None,
                       dlg=dlg(f"{name} {T['head']}", "Sum of the official state and local totals." if len(cs) > 1 else T["sum_note"], pub, cs[0]["source_url"], base=c["total"], r=rate if ticks else None, official=f"{_usd0(c['total'])} as of {as_of}"))]
    for i, x in enumerate(cs if len(cs) > 1 else []):
        r_ = c["rates"][i]
        part_tick = bool(r_) and not coarse
        tiles.append(tile_html(f"{x['key']}_total", x["label"], _usd0(x["value"] + (r_ * (now - t0) if part_tick else 0)), ACC[i + 1],
                               proj_badge if part_tick else fix_badge(x["as_of"]), _rate_txt(r_) if part_tick else f"as of {_fd(x['as_of'])}",
                               pp=[(f"Per {dem} ({T['pop_tag']} pop.)", _usd2((x["value"] + (r_ * (now - t0) if part_tick else 0)) / pop["value"]), pop["value"] if part_tick else None), ("Official", _short(x["value"]), None)],
                               tick=(x["value"], r_, t0) if part_tick else None,
                               dlg=dlg(x["label"], x.get("includes", ""), x["source_name"], x["source_url"], x.get("source_locator", ""), base=x["value"], r=r_, official=f"{_usd0(x['value'])} official, {_fd(x['as_of'])}")))
    if sec2:
        tiles.append(tile_html("secondary", sec2["label"], _usd0(sec2["value"]), ACC[4], fix_badge(sec2["as_of"]), f"{_when(p, sec2['as_of'])} · not added to the total",
                               pp=[(f"Per {dem}", _usd2(sec2["value"] / pop["value"]), None), ("Published by", sec2.get("publisher_short", sec2["publisher"]), None)],
                               dlg=dlg(sec2["label"], sec2["scope"] + " " + sec2.get("includes", ""), sec2["source_name"], sec2["source_url"], sec2.get("source_locator", ""), official=f"{_usd0(sec2['value'])} official, {_fd(sec2['as_of'])}")))
    if rate:
        tiles.append(tile_html("yr_change", f"Change over the latest official {T['period']}", _sg(yr_change) + _usd0(abs(yr_change)), ACC[3], fix_badge(c["as_of"]),
                               f"{_fd(cs[0]['prior_as_of'])} → {as_of}",
                               pp=([(x["short"], _sg(x["value"] - x["prior_value"]) + _short(abs(x["value"] - x["prior_value"])), None) for x in cs[:2]] if len(cs) > 1 else
                                   [(f"Per {dem}", _sg(yr_change) + _usd2(abs(yr_change) / pop["value"]), None), ("Change", f"{yr_change / prior_total * 100:+.1f}%", None)]),
                               dlg=dlg(f"Change over the latest official {T['period']}", f"Official total {as_of} ({_usd0(c['total'])}) minus official total {_fd(cs[0]['prior_as_of'])} ({_usd0(prior_total)}).", pub, cs[0]["source_url"])))
        tiles.append(tile_html("per_day", "Projected " + ("growth" if up_ else "decline") + " per day", _sg(rate) + _usd0(abs(rate) * 86400), ACC[3], proj_badge, f"{_sg(rate)}{_usd2(abs(rate))}/sec",
                               pp=[(f"Per {T['period']} (official)", _sg(yr_change) + _short(abs(yr_change)), None), (f"Per {dem} per {T['period']}", _sg(yr_change) + _usd2(abs(yr_change) / pop["value"]), None)],
                               dlg=dlg("Projected " + ("growth" if up_ else "decline") + " per day", f"Latest official {T['period']}'s change ÷ {days} days. This is the rate the clock ticks at; it is not an official daily figure.", pub, cs[0]["source_url"])))
    debt_sec = (f'<section id="debt"><div class="sh"><span class="bar" style="background:var(--red)"></span><h2>{E(p.get('debt_heading', name + ' government debt'))}</h2>'
                f'<span class="h2n">{E(pub)} · as of {as_of} · {("headline is a projection from the official stock" if country_head else "projection labelled" if coarse else "projected at " + T["pace"].replace("'", "&#39;") + " between " + T["report"]) if rate else "fixed until the next report"}</span></div>'
                f'<div class="grid">{"".join(tiles)}</div></section>')

    # ---- one section per component: its breakdown and facts as fixed tiles (dense grid, like the US detail grids)
    comp_secs = ""
    sec_parts = (sec2 or {}).get("parts", [])  # the secondary source's own parts (e.g. Texas BRB state and local reports): fixed tiles, never added
    for i, x in enumerate(cs + sec_parts):
        tl = ""
        for j, b in enumerate(x.get("breakdown", [])):
            share = b["value"] / (b.get("of") or x["value"]) * 100
            tl += tile_html(f"{x['key']}_{j}", b.get("tile_label", b["label"].strip()), _usd0(b["value"]), ACC[i + 1], fix_badge(x["as_of"]), f"{share:.1f}% of {b.get('of_label', x['short'].lower())}",
                            pp=[(f"Per {dem}", _usd2(b["value"] / pop["value"]), None)],
                            dlg=dlg(b["label"].strip(), x.get("includes", ""), x["source_name"], x["source_url"], x.get("source_locator", ""), official=f"{_usd0(b['value'])} official, {_fd(x['as_of'])}"))
        for j, f in enumerate(x.get("facts", [])):
            v = _usd0(f["value"]) if f.get("kind") == "usd" else f"{f['value']:.2f}%" if f.get("kind") == "pct" else f"{f['value']:,}"
            tl += tile_html(f"{x['key']}_f{j}", f["label"], v, ACC[i + 1], fix_badge(f["as_of"]), f.get("sub", "fixed"),
                            dlg=dlg(f["label"], f.get("note", ""), f.get("source_name", x["source_name"]), f.get("source_url", x["source_url"]), f.get("source_locator", ""), official=f"{v} official, {_fd(f['as_of'])}"))
        comp_secs += (f'<section id="{x["key"]}"><div class="sh"><span class="bar" style="background:{ACC[i + 1]}"></span><h2>{E(x["label"])}</h2>'
                      f'<span class="h2n">{E(x["source_name"])} · official, {_fd(x["as_of"])} · fixed</span></div><div class="grid dense">{tl}</div></section>')

    # ---- per person & population (mirrors the US "Ratios & economy" grid)
    pt = [tile_html("pp_total", f"Debt per {dem}", _usd2((proj if ticks else c["total"]) / pop["value"]), "var(--teal)", proj_badge if ticks else fix_badge(c["as_of"]),
                    (f"{_sg(rate)}{_usd2(abs(rate) * 86400 / pop['value'])}/day" if ticks else f"as of {as_of}"), pp=[("Official basis", _usd2(pp_off), None), ("Population", f"{pop['value']:,}", None)],
                    tick=(c["total"] / pop["value"], rate / pop["value"], t0) if ticks else None,
                    dlg=dlg(f"Debt per {dem}", f"{'Projected total' if ticks else 'Official total'} ÷ {pop['value']:,} {T['noun']} ({T['pop_tag']} estimate for {_fd(pop['as_of'])}). The citable figure is the {as_of} total ÷ the same population: {_usd2(pp_off)}.", pop["source_name"], pop["source_url"]))]
    pt += [tile_html(f"pp_{x['key']}", f"{x['short']} per {dem}", _usd2(x["value"] / pop["value"]), "var(--teal)", fix_badge(x["as_of"]), "official basis",
                     dlg=dlg(f"{x['short']} per {dem}", f"Official {x['short'].lower()} ({_usd0(x['value'])}) ÷ {pop['value']:,} {T['noun']}.", x["source_name"], x["source_url"])) for x in (cs if len(cs) > 1 else [])]
    pt.append(tile_html("population", f"{name} population", f"{pop['value']:,}", "var(--teal)", fix_badge(pop["as_of"]),
                        (f"{_sg(pop['value'] - pop['prior_value'])}{abs(pop['value'] - pop['prior_value']):,} in the prior year" if pop.get("prior_value") else "fixed"),
                        dlg=dlg(f"{name} population", f"{pop.get('method_short', 'Census Bureau Vintage estimate')} for {_fd(pop['as_of'])}. Used as-is (not projected) for every per-{dem} figure.", pop["source_name"], pop["source_url"])))
    people = (f'<section id="people"><div class="sh"><span class="bar" style="background:var(--teal)"></span><h2>Per {E(dem)}</h2>'
              f'<span class="h2n">{E(pop["source_name"])} · {_fd(pop["as_of"])}</span></div><div class="grid dense">{"".join(pt)}</div></section>')

    # Year-by-year history tiles and tables are not published. The growth chart stays in the facts section.
    hist = ""

    # ---- Details: the long tables, below the fold (like the US detail sections)
    def comp_table(x):
        rows, g = "", None
        for b in x.get("breakdown", []):
            if b.get("group") and b["group"] != g:
                g = b["group"]; rows += f'<tr><th colspan="2">{E(g)}</th></tr>'
            rows += f'<tr{" class=sub" if b.get("sub") else ""}><td>{E(b["label"].strip())}</td><td class="num">{_usd0(b["value"])}</td></tr>'
        return (f'<h3>{E(x["label"])}: {_usd0(x["value"])}</h3><p class="dnote">Official, {T["end"]} {_fd(x["as_of"])} · <a href="{E(x["source_url"])}" rel="noopener">{E(x["source_name"])}</a>'
                f'{" (" + E(x.get("source_locator", "")) + ")" if x.get("source_locator") else ""}</p>'
                f'<table class="v"><tr><th>Part</th><th>Amount</th></tr>{rows}<tr><td><b>Total</b></td><td class="num"><b>{_usd0(x["value"])}</b></td></tr></table><p class="dnote">{E(prose_for_clock(x.get("includes", ""), bool(rate)))}</p>')
    details = (f'<section id="details"><div class="sh"><span class="bar" style="background:var(--mut)"></span><h2>Details</h2><span class="h2n">Full official tables</span></div>'
               f'<div class="sk foot">{"".join(comp_table(x) for x in cs)}{comp_table(sec2) if sec2 else ""}{"".join(comp_table(x) for x in sec_parts)}</div></section>')

    # ---- How it works (mirrors the US method panel)
    if rate:
        if country_head:
            lead = ("<p><b>The large figure is a projection from the official stock.</b> It is not an official daily total. "
                    "The published figure, its date, and its source are under the clock.</p>")
        elif coarse:
            lead = "<p><b>The large figure is the official stock and does not tick.</b> The projection beside it is a straight line. The projection method is unchanged.</p>"
        else:
            lead = ""
        meth = (lead + f'<p><b>The live number</b> = latest official total + ({T["rate_phrase"]} × seconds since that total). '
                f'{E(rep)} publishes {E(rep_its)} debt {T["once"]}, not daily, so this is a projection between {T["report"]}, not an official figure.</p>'
                f'<p><code>projected = {c["total"]:,.0f} + {rate:,.4f} × (seconds since {as_of} 11:59:59 PM CT)</code></p>'
                + (f'<p>The rate is each part\'s official change over its latest {T["period"]}, added up: ' + "; ".join(f'{E(x["short"].lower())} {_usd0(x["value"])} − {_usd0(x["prior_value"])} = {_usd0(x["value"] - x["prior_value"])}' for x in cs) + '; combined '
                   if len(cs) > 1 else f'<p>The rate is the official change from {_fd(cs[0]["prior_as_of"])} to {as_of}: {_usd0(c["total"])} − {_usd0(prior_total)} = ')
                + f'{_usd0(yr_change)} over {days} days = {_usd2(rate)} per second. {E(p.get("trend_why", "")) + " " if p.get("trend_why") else ""}The actual path is lumpy (bonds are sold in batches and repaid on schedules), so the projection will drift; '
                f'when new {T["report"]} come out, the clock re-bases to the new official figures.</p>')
    else:
        if c.get("held") and c.get("hold_why"):
            why = c["hold_why"].strip().rstrip(".")
            why = why[:1].upper() + why[1:]
            meth = f"<p><b>Why this number doesn't tick.</b> {E(why)}. {HELD_FIXED}</p>"
        else:
            meth = f"<p><b>Why this number doesn't tick.</b> Only one official figure is available, so there is no trend to extend. {HELD_FIXED}</p>"
    per_move = (f"It is not projected forward, so the live per-{E(dem)} figure {'rises' if rate >= 0 else 'falls'} only with the debt."
                if rate else f"It is not projected forward. {HELD_FIXED}")
    meth += (f'<p><b>How often it\'s published.</b> {E(p.get("cadence", ""))} {E(p.get("next_update", ""))}</p>'
             f'<p><b>Per {E(dem)}</b> divides by {E(T["pop_pos"])} estimate of {pop["value"]:,} {T["noun"]} on {_fd(pop["as_of"])}. {per_move}</p>'
             + "".join(f"<p><b>Note.</b> {E(prose_for_clock(n, bool(rate)))}</p>" for n in p.get("notes", []) + [p.get("fiscal_year_end_note", "")] if n)
             + "<p><b>Note.</b> Figures from source tables may not add exactly because of rounding in the source.</p>"
             + "<p><b>Sources:</b> " + " · ".join(f'<a href="{E(u)}" target="_blank" rel="noopener">{E(n)}</a>' for n, u in src_list) + "</p>"
             + f"<p>Page built {E(stamp)} from the official figures above.</p>")
    method = (f'<section id="method"><div class="sh"><span class="bar" style="background:var(--mut)"></span><h2>How it works</h2>'
              f'<span class="h2n">Official {T["freq"]} figures · {"projection labelled" if rate else "shown fixed"} · sources linked</span></div><div class="sk foot">{meth}</div></section>')

    country_faq = ""
    if not is_state and _src_url:
        pp_words = _usd2(pp_off)
        pop_when = _fd(pop["as_of"])
        if rate:
            q3 = (f"Is the {name} debt clock an official daily figure?",
                  f"No. The clock starts from the official {as_of} total and projects forward between reports. "
                  f"Source: {pub}; the ticking number is a projection, not a new official release.")
        else:
            q3 = (f"Is the {name} debt clock an official daily figure?",
                  f"The clock shows the official {as_of} total and does not tick it forward. Source: {pub}.")
        pairs = [
            (f"How much is {name} {T['head_long']}?",
             f"As of {as_of}, {name} {T['head_long']} is {_b(c['total'])}. Source: {pub}."),
            (f"How much is {name} debt per {dem}?",
             f"{name} debt was {pp_words} per {dem} as of {as_of}, the official total divided by the population estimate of {pop['value']:,} on {pop_when}. "
             f"Source: {pub} and {pop.get('source_name', T['pop_pub'])}."),
            q3,
        ]
        country_faq = ('<section class="faq" id="faq"><div class="sh"><h2>Questions</h2></div>'
                       + "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in pairs) + "</section>")
        ld += '<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org", "@type": "FAQPage", "dateModified": c["as_of"][:10],
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs],
        }).replace("</", "<\\/") + "</script>"
    WL2 = '<li><a href="../../world/">World debt clock</a></li>' if WORLD else ""
    links = (f'<section class="answers" id="answers"><div class="sh"><h2>More clocks</h2></div><ul>'
             f'<li><a href="../../">US national debt clock (live, checked daily against Treasury)</a></li>'
             f'<li><a href="../../states/">All {E(hub_label(places))}</a></li>{WL2}</ul>'
             + ('<div class="sh"><h2>Other places</h2></div><ul>' + "".join(f'<li><a href="../../{dict((k, d) for k, d, _, _ in SECTIONS)[o["kind"]]}/{o["slug"]}/">{E(o["name"])} debt clock</a></li>' for o in sorted(others, key=lambda x: x["name"])) + '</ul>' if others else '')
             + '</section>')

    script = f"""<script>(function(){{const nf0=new Intl.NumberFormat('en-US',{{maximumFractionDigits:0}}),nf2=new Intl.NumberFormat('en-US',{{minimumFractionDigits:2,maximumFractionDigits:2}});
const C='{CUR}',usd=(v,d)=>(v<0?'−':'')+C+(d?nf2:nf0).format(Math.abs(v)),short=v=>{{const a=Math.abs(v);return (v<0?'−':'')+C+(a>=1e12?(a/1e12).toFixed(2)+'T':a>=1e9?(a/1e9).toFixed(2)+'B':(a/1e6).toFixed(1)+'M')}},sg=v=>v<0?'−':'+';
const now=()=>Date.now()/1000,OPENED=now(),H=document.getElementById('t-total'),B=+H.dataset.b,R=+H.dataset.r,T0=+H.dataset.t,tot=t=>B+R*(t-T0);
const ticks=[...document.querySelectorAll('.tile[data-r]')].map(e=>({{v:e.querySelector('.val'),b:+e.dataset.b,r:+e.dataset.r,t:+e.dataset.t,pp:e.id==='t-pp_total'||e.id==='t-fed_pp',ppx:[...e.querySelectorAll('[data-pp]')]}}));
const hv=document.getElementById('hv'),hs=document.getElementById('hs'),wcn=document.getElementById('wcn'),wcd=document.getElementById('wcd'),pps=[...document.querySelectorAll('.hero [data-pp],.hero-follow [data-pp],.wcc [data-pp]')];
const dlg=document.getElementById('dlg');let mt=null;
function open(e){{const d=JSON.parse(e.dataset.d);const x='https://x.com/intent/post?text='+encodeURIComponent(d.l+': '+(d.r?short(d.b+d.r*(now()-d.t0))+' and ticking (projected from official data)':d.o))+'&url='+encodeURIComponent(d.share);
dlg.innerHTML='<h3></h3><div class="big num" id="mv"></div><p class="mo"></p><p><b>Method.</b> <span class="mm"></span></p>'+(d.r?'<div class="math"><b>Show the math</b><table><tr><td>Base (official)</td><td class="num">'+usd(d.b,d.cents?2:0)+'</td></tr><tr><td>Rate per second</td><td class="num">'+usd(d.r,d.cents?6:2)+'</td></tr></table><p><b>Now</b> = base + rate × (now − t0) = <span class="num" id="mf">—</span></p></div>':'')+
'<p><b>Source.</b> <a target="_blank" rel="noopener"></a> <span class="ml"></span></p><p><b>Share:</b> <a class="sl"></a></p><p class="shr"><button id="cp">Copy link</button><a class="btn" target="_blank" rel="noopener" id="px">Post on X</a><a class="btn" target="_blank" id="pi">Share image</a></p><p><button id="cl">Close</button></p>';
dlg.querySelector('h3').textContent=d.l;dlg.querySelector('.mo').textContent=d.o||'';dlg.querySelector('.mm').textContent=d.m||'';const a=dlg.querySelector('p a');a.href=d.u;a.textContent=d.s;dlg.querySelector('.ml').textContent=d.loc?'('+d.loc+')':'';
const sl=dlg.querySelector('.sl');sl.href=d.share;sl.textContent=d.share;dlg.querySelector('#px').href=x;dlg.querySelector('#pi').href=d.img;
const mv=dlg.querySelector('#mv'),mf=dlg.querySelector('#mf');mt=t=>{{const v=d.r?d.b+d.r*(t-d.t0):null;mv.textContent=v==null?(d.o||'').split(' ')[0]:usd(v,d.cents?2:0);if(mf)mf.textContent=usd(d.b,d.cents?2:0)+' + '+usd(d.r,d.cents?6:4)+' × '+nf0.format(Math.round(t-d.t0))+' s = '+usd(v,d.cents?2:0)}};
dlg.querySelector('#cl').onclick=()=>dlg.close();dlg.querySelector('#cp').onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(d.share);dlg.showModal()}}
dlg.addEventListener('close',()=>mt=null);document.querySelectorAll('[data-d]').forEach(e=>e.onclick=()=>open(e));
(function f(){{const t=now(),x=tot(t),coarse=H.dataset.coarse==='1';if(R){{if(!coarse){{const hk=document.querySelector('.k[data-live]');if(hk)hk.textContent=hk.dataset.live;hv.textContent=usd(x);if(hs)hs.textContent=(R<0?'':'+')+usd(Math.abs(x-tot(OPENED)));}}
const hp=document.getElementById('hp');if(hp)hp.textContent=usd(x);if(wcn)wcn.textContent=short(x);if(wcd)wcd.textContent=sg(x-B)+short(Math.abs(x-B));
pps.forEach(e=>{{if(coarse&&e.closest('.hero'))return;e.textContent=usd(x/+e.dataset.pp,e.closest('.hero, .hero-follow')?2:0)}});}}
ticks.forEach(k=>{{const v=k.b+k.r*(t-k.t);if(k.v)k.v.textContent=k.pp?usd(v,2):usd(v);k.ppx.forEach(e=>e.textContent=usd(v/+e.dataset.pp,2))}});
if(mt)mt(t);requestAnimationFrame(f)}})()}})()</script>"""

    explore_html = ex.explore("../../", places, calc, cur=p, gdp=GDP_BY_SLUG)
    profile = ""
    if not is_state:
        import country_profile as cp
        profile = cp.official_section(R, p)
    import fund_data
    funds_html = fund_data.block(p, FUND_BY_PLACE.get(p["slug"]) or [])
    page = (meta_head(SITE, url, title, desc, img, 2, PL_CSS, ld).replace("<body>", '<body class="srclead">', 1)
            + '<main id="app">' + hero + intro + federal_html + facts_html + wc + debt_sec + comp_secs + people + hist + details + profile + method + country_faq + funds_html
            + '</main>' + header + ex.search_box("../../") + '<dialog id="dlg"></dialog>' + explore_html + links + _site_footer("../../", "Every Debt Clock · official data, " + ("projection labelled" if rate else "shown fixed")) + script + "</body></html>")
    os.makedirs(f"{R}/{sec_dir}/{p['slug']}", exist_ok=True)
    open(f"{R}/{sec_dir}/{p['slug']}/index.html", "w").write(with_analytics(page))
    _cur({})
    return url

def index_page(R, SITE, with_analytics, PAGE_CSS, ANS_CSS, kind, sec_dir, lab, desc_, live, places, now):
    """Hub of every live place (all kinds), driven by the same index as api/places.json. /states/ is the main hub;
    /countries/ (once a country is live) gets the same hub with countries first. Tiles tick; a sort control reorders them client-side."""
    url = f"{SITE}/{sec_dir}/"
    ix = index(places, now)["places"]
    up = "../"
    order = sorted(SECTIONS, key=lambda s_: s_[0] != kind)
    secs = ""
    for k, d, lab_, desc2 in order:
        items = [x for x in ix if x["kind"] == k]
        tiles = ""
        for x in items:
            if x["kind"] == "country":
                stock_label = ("STALE · as of " if x.get("stale") else "Official as of ") + _fd(x["base_date"])
                tiles += hub_tile(site_href(x["url"], up), x["name"], x["label"], x["sym"], x["base"], x["rate"], x["t0"], x["population"],
                                  x["demonym"], now, stock_label, _src_short(x.get("publisher") or ""), x.get("tier") or "", stale=bool(x.get("stale")))
                continue
            _cur({"currency": {"symbol": x["sym"]}})
            coarse = coarse_series(x.get("frequency"))
            v = x["base"] if coarse or not x["rate"] else x["base"] + x["rate"] * (now - x["t0"])
            coarse_attr = ' data-coarse="1"' if coarse else ""
            tiles += (f'<a class="tile hubt" href="{site_href(x["url"], up)}" style="--acc:var(--red);display:block;color:inherit" data-name="{E(x["name"])}" data-b="{x["base"]}" data-r="{x["rate"]}" data-t="{x["t0"]}" data-pop="{x["population"]}" data-sym="{E(x["sym"])}"{coarse_attr}>'
                      f'<div class="lab"><span>{E(x["name"])}</span><span>{E(x["label"])}</span></div>'
                      f'<div class="val num">{_usd0(v)}</div><div class="pp"><div><span class="l">Per {E(x["demonym"])}</span><span class="num hpp">{_usd2(v / x["population"])}</span></div>'
                      f'<div><span class="l">As of {_fd(x["base_date"])}</span><span class="num">{_short(x["base"])}</span></div></div>'
                      f'<div class="meta"><span class="rate{" up" if x["rate"] > 0 and not coarse else ""}">{_rate_txt(x["rate"]) if x["rate"] and not coarse else "as of " + _fd(x["base_date"])}</span>'
                      f'<span class="badge {"proj" if x["rate"] and not coarse else "fix"}">{"PROJECTION" if x["rate"] and not coarse else "AS OF " + _fd(x["base_date"])}</span></div></a>')
        _cur({})
        if not items: continue
        heading, blurb = lab_, ""
        if kind == "country" and k == "country":
            heading = "Official sources"
            blurb = ('<p class="dnote">National releases and Eurostat. The large number is a projection from the published stock. '
                     'The stock, its date, and its source are on the card. A STALE card stays on that stock.</p>')
        secs += (f'<section id="{d}"><div class="sh"><span class="bar" style="background:var(--red)"></span><h2>{E(heading)}</h2>'
                 f'<span class="h2n">{len(items)}</span></div>{blurb}<div class="grid hub">{tiles}</div></section>')
    state_ld = ""
    state_faq = ""
    per_person = ""
    if kind == "state":
        import state_facts
        blurb, state_faq, state_ld = state_facts.index_parts(R)
        per_person = blurb
    ns, nc = sum(1 for x in ix if x["kind"] == "state"), sum(1 for x in ix if x["kind"] == "country")
    n_off, n_rest = country_clock_counts(R, places)
    n_all = n_off + n_rest
    if kind == "state":
        title, h1, desc = "US State Debt Clocks: Debt of Every State, Official Data", "US State Debt Clocks", f"State and local debt of {ns - 1} US states and DC, from official Census figures, with sources. Each state ticks forward only where its trend is reliable; otherwise the official figure is shown as published. Also {n_all} country debt clocks."
    else:
        if WEO:
            title, h1, desc = "Country Debt Clocks: National Debt by Country", "Country Debt Clocks: National Debt by Country", f"Debt clocks for {n_all} countries. {n_off} use an official or Eurostat figure. {n_rest} use a harmonized quarterly stock or an IMF estimate. A ticking headline is a projection, with the published figure and its source underneath. Also {ns} US state debt clocks."
        else:
            title, h1, desc = "Country Debt Clocks: National Debt by Country, Official Data", "Country Debt Clocks: National Debt by Country", f"National debt of {nc} countries: a live debt clock for each, projected from official government and central-bank figures, with sources and as-of dates. Also {ns} US state debt clocks."
    header = (f'<header class="top"><div class="topin"><a class="brand" href="../">EVERY <b>DEBT</b> CLOCK</a>{nav_html(places, 1, kind, "plnav")}'
              f'<span class="live"><span class="dot"></span><span>official data</span></span></div></header>')
    sort = ('<div class="hubsort"><label>Sort <select id="hsort"><option value="name">A–Z</option><option value="total">Total debt</option>'
            '<option value="pp">Debt per resident</option></select></label></div>')
    script = """<script>(function(){const nf0=new Intl.NumberFormat('en-US',{maximumFractionDigits:0}),nf2=new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const usd=(v,d,c)=>(v<0?'−':'')+(c||'$')+(d?nf2:nf0).format(Math.abs(v)),T=[...document.querySelectorAll('.hubt')].map(e=>({e,v:e.querySelector('.val'),p:e.querySelector('.hpp'),b:+e.dataset.b,r:+e.dataset.r,t:+e.dataset.t,pop:+e.dataset.pop,c:e.dataset.sym,on:true}));
const val=k=>k.b+k.r*(Date.now()/1000-k.t);
document.getElementById('hsort').onchange=function(ev){const m=ev.target.value;document.querySelectorAll('.grid.hub').forEach(function(g){const ts=T.filter(function(k){return k.e.parentNode===g});
ts.sort(function(a,b){if(m==='name')return a.e.dataset.name.localeCompare(b.e.dataset.name);if(m==='total')return val(b)-val(a);const ap=a.pop?val(a)/a.pop:0,bp=b.pop?val(b)/b.pop:0;return bp-ap});
ts.forEach(function(k){g.appendChild(k.e)})})};
if(window.IntersectionObserver){const io=new IntersectionObserver(function(es){es.forEach(function(x){const k=T.find(function(t){return t.e===x.target});if(k)k.on=x.isIntersecting})},{rootMargin:'300px'});T.forEach(function(k){io.observe(k.e)})}
;(function f(){const t=Date.now()/1000;T.forEach(function(k){if(!k.r||k.e.dataset.coarse||!k.on)return;const v=k.b+k.r*(t-k.t);if(k.v)k.v.textContent=usd(v,0,k.c);if(k.p&&k.pop)k.p.textContent=usd(v/k.pop,2,k.c)});requestAnimationFrame(f)})()})()</script>"""
    WL1 = '<li><a href="../world/">World debt clock</a> (general government gross debt)</li>' if WORLD else ""
    if kind == "country" and WORLD and WEO:
        WTXT = (' What this list counts: the first section is each country\'s own published figure, in its own currency. '
                'Harmonized rows are Eurostat Maastricht general-government debt or a World Bank/IMF QPSD general-government stock. The IMF section is the World Economic Outlook estimate where no general-government stock is on this site. '
                'The <a href="../world/">World Debt Clock</a> adds general government gross debt once per economy. A narrower series on a country page is not added again.')
    elif WORLD:
        WTXT = ' The <a href="../world/">World Debt Clock</a> adds one stock per economy in US dollars, using the best source available.'
    else:
        WTXT = ""
    explore_html = ex.explore("../", places, calc, kind_hint=("states" if kind == "state" else "countries"), gdp=GDP_BY_SLUG)
    sum_html = ""
    if kind == "state":
        import quotable
        dates = {calc(p)["as_of"] for p in live}
        if len(dates) == 1:
            sum_html = f'<p class="quote asof">{E(quotable.states_sum(sum(calc(p)["total"] for p in live), dates.pop()))}</p>'
    h1_html = f'<h1>{E(h1)}</h1>'
    if kind == "country" and WEO:
        lead_p = (f'Debt clocks for {n_all} countries. The headline on each country card is a projection from a published figure, and it is labelled as a projection. '
                  f'The published figure, its date, and its source are on the card. A series that is too old, or whose trend is held, stays on the published figure and does not tick. '
                  f'The Checked date on this page is the newest source check among the country pages. Each country page keeps its own Checked date. '
                  f'State cards show the Census figure and tick only where that trend is reliable. Countries are shown in their own currency.{WTXT}')
    else:
        lead_p = (f'Every place with a debt clock, built from figures its own government publishes. A clock ticks only where the official trend is reliable; otherwise the official figure is shown as published. Each clock shows who publishes the numbers and how often, '
                  f'with every number linked to its source. Most of these governments report their debt once a year or once a month, so the ticking numbers are labelled projections from the latest official figures. Each tile says what it counts: state clocks count state and local government debt (cities, counties, school and special districts included), and countries are shown in their own currency.{WTXT}')
    intro_html = (f'<section class="intro">{h1_html}{sum_html}<div class="crumb"><a href="../">← US national debt clock</a></div><p>{lead_p}</p>{per_person}</section>')
    rest = (f'<main id="app">{sort}{secs}' + ('<!--WEOCOUNTRIES-->' if WEO and kind == "country" else '') + '</main>'
            + explore_html +
            f'<section class="answers"><ul><li><a href="../">US national debt clock</a></li>{WL1}<li><a href="../api/places.json">All places as JSON</a></li></ul></section>{state_faq}{_site_footer("../")}{script}</body></html>')
    if kind == "state":
        body = intro_html + header + ex.search_box("../") + rest
    else:
        body = header + ex.search_box("../") + intro_html + rest
    hub_css = PL_CSS + ".hubsort{display:flex;justify-content:flex-end;margin:4px 2px -14px;font-size:12px;color:var(--mut)}.hubsort select{margin-left:6px;background:var(--panel2);color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:4px 8px;font:inherit;font-size:12px}.tile.hubt .lab span:last-child{font-size:11px;color:var(--dim)}.tile.hubt .off{font-size:11px;color:var(--dim);line-height:1.35;margin-top:6px}.tile.hubt .badge.tier{color:var(--mut)}"
    head = meta_head(SITE, url, title, desc, "og/home.png", 1, hub_css, state_ld)
    if kind == "state":
        head = head.replace("<body>", '<body class="srclead">', 1)
    page = head + body
    os.makedirs(f"{R}/{sec_dir}", exist_ok=True)
    open(f"{R}/{sec_dir}/index.html", "w").write(with_analytics(page))
    return url
