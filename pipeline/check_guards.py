#!/usr/bin/env python3
"""Fail the build when a known accuracy or ops failure is back.

Each check matches a fix: awards filter, stale clocks, Norway's hold, the IMF gap
note, one per-person basis, visible Census sampling error, projection copy, and labels.
A held clock (stale, fixed, or no rate) must not say that it projects or ticks.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))

import places_build
import world_sources

FORBIDDEN_CAPTION = "Not most salaries or benefit checks"
MEDICARE = ("93.770", "93.773", "93.774")
SS = ("96.001", "96.002", "96.004", "96.006", "96.007")
ERRORS = []


def fail(msg):
    ERRORS.append(msg)


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)


def page(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        fail(f"missing page {rel}")
        return ""
    return open(path, encoding="utf-8").read()


def money0(cents):
    n = int(round(cents / 100))
    return f"${n:,}"


def check_awards():
    doc = load("data/state_federal.json")["usaspending"]
    listed = doc.get("exclude_cfda") or []
    for code in MEDICARE + SS:
        if code not in listed:
            fail(f"USAspending denylist missing {code}")
    gross, net, med, excluded = (doc.get(k) or {} for k in (
        "states_gross_cents", "states_cents", "states_medicare_cents", "states_excluded_cents"))
    if len(net) != 51:
        fail(f"USAspending net states {len(net)}")
    golden = load("pipeline/awards_golden.json")
    for slug, g in gross.items():
        cut = excluded.get(slug)
        shown = net.get(slug)
        if cut is None or shown is None or shown != g - cut:
            fail(f"{slug}: displayed awards are not gross minus the CFDA denylist")
            continue
        share = (med.get(slug) or 0) / g if g else 0
        html = page(f"states/{slug}/index.html")
        if FORBIDDEN_CAPTION in html:
            fail(f"{slug}: caption still says benefit checks are excluded without the denylist")
        if "Excludes Medicare fee-for-service (CFDA 93.770, 93.773, 93.774)" not in html:
            fail(f"{slug}: awards caption does not name the Medicare fee-for-service exclusion")
        if "Social Security benefit payments (CFDA 96.001, 96.002, 96.004, 96.006, 96.007)" not in html:
            fail(f"{slug}: awards caption does not name the Social Security exclusion")
        if money0(shown) not in html:
            fail(f"{slug}: page is missing the filtered award total {money0(shown)}")
        if (med.get(slug) or 0) > (cut or 0):
            fail(f"{slug}: Medicare fee-for-service is not fully inside the excluded amount")
        if share >= 0.25 and "contractor's place of performance" not in html:
            fail(f"{slug}: Medicare is {share:.0%} of the unfiltered total and the page has no contractor place-of-performance note")
    for slug, spec in golden.items():
        if net.get(slug) != spec["cents"]:
            fail(f"golden {slug}: displayed {net.get(slug)} cents, snapshot {spec['cents']}")
        g = gross.get(slug) or 0
        share = (med.get(slug) or 0) / g if g else 0
        if share < spec["medicare_share_min"]:
            fail(f"golden {slug}: stored Medicare share {share:.1%} is below {spec['medicare_share_min']:.0%} (filter not applied to the snapshot)")


def check_stale_and_holds(places_api):
    by_slug = {p["slug"]: p for p in places_api["places"]}
    for fn in sorted(os.listdir(os.path.join(ROOT, "places"))):
        if not fn.endswith(".json"):
            continue
        place = json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8"))
        if place.get("status") != "live" or place.get("kind") != "country":
            continue
        fresh = places_build.freshness(place)
        row = by_slug.get(place["slug"])
        if not row:
            fail(f"api/places.json missing {place['slug']}")
            continue
        html = page(f"countries/{place['slug']}/index.html")
        if fresh["stale"]:
            if row["rate"] != 0:
                fail(f"{place['slug']} is stale ({fresh['age']} days, {fresh['freq']}) and still ticking at rate {row['rate']}")
            if "STALE" not in html:
                fail(f"{place['slug']} is stale and the page has no STALE label")
            if 'id="t-total"' in html:
                chunk = html[html.find('id="t-total"'):html.find('id="t-total"') + 400]
                if 'data-r="0"' not in chunk:
                    fail(f"{place['slug']} stale hero is still ticking")
        if place.get("hold_trend") and row["rate"] != 0:
            fail(f"{place['slug']} hold_trend is set and the clock rate is {row['rate']}")


def check_world_review():
    api = load("api/world.json")
    rows = {r["iso3"]: r for r in api["countries"]}
    review = api.get("review_over_25pct") or []
    if not review:
        fail("review_over_25pct is empty")
    for item in review:
        row = rows.get(item["iso3"])
        if not row:
            fail(f"review row {item['iso3']} missing from the world table")
            continue
        if row.get("trend") == "official" and row.get("trend_usd_per_sec"):
            fail(f"{item['iso3']} is on review_over_25pct and the world clock is still ticking it")
        if abs(row.get("trend_usd_per_sec") or 0) > 0 and row.get("trend") == "official":
            fail(f"{item['iso3']} official world trend is {row.get('trend_usd_per_sec')}")
    nor = rows.get("NOR")
    if nor and nor.get("projected_usd") != nor.get("debt_usd"):
        fail(f"Norway projected_usd {nor.get('projected_usd')} is not the anchored stock {nor.get('debt_usd')}")


def check_imf_explain():
    api = load("api/world.json")
    places = {}
    for fn in os.listdir(os.path.join(ROOT, "places")):
        if not fn.endswith(".json"):
            continue
        p = json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8"))
        iso = p.get("iso3")
        if iso:
            places[iso] = p
    for row in api["countries"]:
        gap = None
        # The review file stores gap on review rows only. Recompute from the two stocks on the row.
        imf = row.get("imf_debt_2026_usd")
        if imf:
            gap = row["debt_usd"] / imf - 1
        if gap is None or abs(gap) <= 0.15:
            continue
        place = places.get(row.get("iso3"))
        if not place:
            continue
        gg_clock = world_sources.is_gg_text(place.get("world_measure")) or world_sources.is_gg_text(place.get("headline_long"))
        measure = (row.get("measure") or "")
        if not (gg_clock and "general government" in measure.lower()):
            continue
        explain = (place.get("imf_explain") or "").strip()
        if not explain:
            fail(f"{place['slug']}: |IMF gap| {gap:.1%} and both sides are general government, but imf_explain is empty")
            continue
        raw = page(f"countries/{place['slug']}/index.html")
        visible = html.unescape(raw)
        if explain not in visible:
            fail(f"{place['slug']}: imf_explain is not on the page")
        if gg_clock and "when the clock is central or federal debt" in visible:
            fail(f"{place['slug']}: page still says the IMF figure is wider only when the clock is central")


def check_treasury_record_lag():
    """api/daily.json is stale when its Treasury date is at least one business day behind Debt to the Penny."""
    import seasonal
    api = load("api/daily.json")
    site = api.get("treasury_record_date") or ""
    url = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
           "?sort=-record_date&page%5Bsize%5D=1&fields=record_date")
    newest = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "everydebtclock-check/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            newest = json.load(r)["data"][0]["record_date"]
    except Exception:
        return
    if not seasonal.at_least_one_bday_behind(site, newest):
        return
    if not api.get("stale"):
        fail(f"api/daily.json treasury_record_date {site} is at least one business day behind {newest} but stale is false")
    home = page("index.html")
    if f"STALE · as of" not in home:
        fail(f"homepage does not show the STALE label while {site} is a business day behind Treasury {newest}")


def check_official_per_person_label():
    """The FAQ and the API must call the Treasury-close per-person figure official.

    The homepage clock ticks. This figure is the official close divided by the
    Census count, so an unlabelled dollar amount reads as the live hero.
    """
    api = load("api/daily.json")
    official = api.get("debt_per_person_official")
    rec = api.get("treasury_record_date") or ""
    label = api.get("debt_per_person_official_label") or ""
    if not isinstance(official, (int, float)) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", rec):
        fail("api/daily.json per-person official figure is missing its Treasury as-of")
        return
    low = label.lower()
    if "official" not in low or "per-person" not in low and "per person" not in low or rec not in label:
        fail("api/daily.json debt_per_person_official is not labelled as the official per-person figure")
    import datetime as dt
    shown = f"${official:,.2f}"
    home = page("index.html")
    if 'id="faq"' not in home:
        fail("homepage FAQ missing")
        return
    faq = home.split('id="faq"', 1)[1].split("</section>", 1)[0]
    text = html.unescape(re.sub(r"<[^>]+>", " ", faq))
    text = re.sub(r"\s+", " ", text)
    at = text.find(shown)
    if at < 0:
        fail(f"homepage FAQ is missing the official per-person figure {shown}")
        return
    window = text[max(0, at - 120):at + len(shown) + 180].lower()
    pretty = dt.date.fromisoformat(rec).strftime("%b %-d, %Y").lower()
    if "official" not in window or ("per-person" not in window and "per person" not in window) or pretty not in window:
        fail("homepage FAQ per-person figure is not labelled official")


def check_per_person():
    api = load("api/daily.json")
    if api.get("per_person_basis_code") != "official_census":
        fail(f"per_person_basis_code is {api.get('per_person_basis_code')!r}, expected official_census")
    official = api.get("debt_per_person_official")
    if not isinstance(official, (int, float)):
        fail("debt_per_person_official missing")
        return
    shown = f"${official:,.2f}"
    for fn in sorted(os.listdir(os.path.join(ROOT, "places"))):
        p = json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8"))
        if p.get("kind") != "state" or p.get("status") != "live":
            continue
        raw = page(f"states/{p['slug']}/index.html")
        start = raw.find('id="t-fed_pp"')
        end = raw.find('id="t-fed_share"', start if start >= 0 else 0)
        chunk = raw[start:end] if start >= 0 and end > start else ""
        if shown not in chunk:
            fail(f"{p['slug']}: federal debt per resident is not {shown}")
        if "data-r=" in chunk:
            fail(f"{p['slug']}: federal debt per resident is still ticking")


def check_sampling_and_copy(places_api):
    by_slug = {p["slug"]: p for p in places_api["places"]}
    for fn in sorted(os.listdir(os.path.join(ROOT, "places"))):
        p = json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8"))
        if p.get("kind") != "state" or p.get("status") != "live":
            continue
        html = page(f"states/{p['slug']}/index.html")
        hits = places_build._cv_hits(p)
        if hits and "High sampling error" not in html:
            fail(f"{p['slug']}: Census CV {hits} is not in a visible sampling-error note")
        row = by_slug.get(p["slug"])
        if row and row["rate"] and not p.get("hold_trend"):
            if "The large figure is the official" not in html or "does not tick" not in html:
                fail(f"{p['slug']}: ticking projection sits beside the official stock without saying the large figure does not tick")
        if "gross interest" not in html.lower():
            fail(f"{p['slug']}: interest share is not labelled gross")
        if "dated before the 2025 workforce cuts" not in html:
            fail(f"{p['slug']}: OPM federal civilian count is not dated before the 2025 workforce cuts")


def held_page_text(raw):
    """Visible copy plus attribute text. Scripts, styles, and the IMF comparison profile are set aside."""
    raw = re.sub(r'<section[^>]*\bid="profile"[\s\S]*?</section>', " ", raw)
    raw = re.sub(r"<script\b[^>]*>.*?</script>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<style\b[^>]*>.*?</style>", " ", raw, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", text)


def check_held_copy():
    """A held clock must not say it projects or ticks. The world table must say which rows are held."""
    for fn in sorted(os.listdir(os.path.join(ROOT, "places"))):
        if not fn.endswith(".json"):
            continue
        place = json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8"))
        if place.get("status") != "live":
            continue
        if places_build.calc(place)["rate"]:
            continue
        sec = "states" if place.get("kind") == "state" else "countries"
        raw = page(f"{sec}/{place['slug']}/index.html")
        if not raw:
            continue
        hits = places_build.projection_claims(held_page_text(raw))
        if hits:
            fail(f"{place['slug']}: held clock still says it projects or ticks ({hits[0]})")
        embed = f"embed/{sec}/{place['slug']}/index.html"
        embed_raw = page(embed) if os.path.exists(os.path.join(ROOT, embed)) else ""
        embed_hits = places_build.projection_claims(held_page_text(embed_raw)) if embed_raw else []
        if embed_hits:
            fail(f"{place['slug']}: held embed still says it projects or ticks ({embed_hits[0]})")
    world_path = os.path.join(ROOT, "api", "world.json")
    if not os.path.exists(world_path):
        fail("api/world.json is missing")
        return
    world = json.load(open(world_path, encoding="utf-8"))
    fixed = [r for r in (world.get("countries") or []) if r.get("trend") == "fixed"]
    if not fixed:
        return
    html_world = page("world/index.html")
    if "held fixed at the last official value" not in html_world or "not projected" not in html_world:
        fail("world table has held rows but does not say they stay fixed and are not projected")


def check_egypt_source():
    import fetch_egypt
    import fetch_taiwan
    if not getattr(fetch_taiwan, "URLS", None):
        fail("Taiwan fetcher has no URL list")
    if not getattr(fetch_egypt, "PAGES", None):
        fail("Egypt fetcher has no fallback URL list")
        return
    errors = []
    for url in fetch_egypt.PAGES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "everydebtclock-ci"})
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read().decode("utf-8", "replace")
            if "Budget_Sector_Statistical_Debt_Bulletin_" in body:
                return
            errors.append(f"{url}: no bulletin links")
        except Exception as e:
            errors.append(f"{url}: {e}")
    fail("Egypt bulletin URLs failed: " + "; ".join(errors))


# A URL token ending in an encoded quote. Crawlers that unescape &quot; request that path.
QUOTE_GLUE = re.compile(
    r"https?://[^\s<>\"']*(?:&quot;|&#34;|&#x22;|%22)(?=$|[\s<>\"'])",
    re.I,
)
LD_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.I | re.S)
SKIP_WALK = {".git", "cache", "pipeline", "__pycache__", "node_modules", ".venv", "venv", "wealth_src"}
AGENT_PAGES = (
    "index.html",
    "world/index.html",
    "countries/india/index.html",
    "countries/japan/index.html",
    "countries/egypt/index.html",
    "countries/russia/index.html",
)


def _walk_generated():
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_WALK and not d.startswith(".")]
        for name in files:
            if name.endswith((".html", ".xml", ".txt", ".json")):
                yield os.path.join(dirpath, name)


def check_stray_quotes():
    """Fail if a generated href, src, or url ends with a stray quote."""
    from html.parser import HTMLParser

    class Attrs(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.bad = []

        def handle_starttag(self, tag, attrs):
            d = {}
            for key, value in attrs:
                if key and value is not None:
                    d[key.lower()] = value
            for key in ("href", "src", "url"):
                value = d.get(key) or ""
                if value.endswith('"') or value.endswith("%22") or value.endswith("&quot;"):
                    self.bad.append(f"{tag} {key}={value[:160]}")
            prop = (d.get("property") or d.get("name") or "").lower()
            if prop in ("og:image", "og:url", "twitter:image") and d.get("content"):
                value = d["content"]
                if value.endswith('"') or value.endswith("%22") or value.endswith("&quot;"):
                    self.bad.append(f"{prop}={value[:160]}")

    for path in _walk_generated():
        rel = os.path.relpath(path, ROOT)
        # Daily snapshots are archives, not the pages crawlers read for links.
        if rel.startswith("data/data-"):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        for glue in QUOTE_GLUE.finditer(text):
            pre = text[max(0, glue.start() - 80):glue.start()]
            # Percent-encoded SVG favicons contain xmlns=%22http://www.w3.org/2000/svg%22.
            if "data:" in pre or "%3C" in pre or "xmlns=" in pre:
                continue
            fail(f"{rel}: URL ends with a stray quote ({glue.group(0)[:140]})")
            return
        if not rel.endswith(".html"):
            continue
        parser = Attrs()
        try:
            parser.feed(text)
        except Exception as exc:
            fail(f"{rel}: could not read attributes ({exc})")
            return
        if parser.bad:
            fail(f"{rel}: {parser.bad[0]}")
            return


def check_jsonld():
    """Every JSON-LD block must parse. The pages agents quote must carry a figure, a date, and a source."""
    for path in _walk_generated():
        if not path.endswith(".html"):
            continue
        rel = os.path.relpath(path, ROOT)
        text = open(path, encoding="utf-8", errors="replace").read()
        for block in LD_RE.findall(text):
            try:
                json.loads(block)
            except Exception as exc:
                fail(f"{rel}: JSON-LD does not parse ({exc})")
                return
    for rel in AGENT_PAGES:
        text = page(rel)
        if not text:
            continue
        if 'rel="canonical"' not in text:
            fail(f"{rel}: missing canonical")
        desc = re.search(r'<meta name="description" content="([^"]*)"', text)
        if not desc or not re.search(r"\d", html.unescape(desc.group(1))):
            fail(f"{rel}: meta description has no figure")
        blocks = LD_RE.findall(text)
        if not blocks:
            fail(f"{rel}: missing JSON-LD")
            continue
        kinds = []
        for block in blocks:
            try:
                kinds.append(json.loads(block).get("@type"))
            except Exception:
                kinds.append(None)
        if not any(k in ("Dataset", "FAQPage") for k in kinds):
            fail(f"{rel}: JSON-LD is not Dataset or FAQPage")
        visible = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.S | re.I)
        visible = re.sub(r"<style\b[^>]*>.*?</style>", " ", visible, flags=re.S | re.I)
        visible = html.unescape(re.sub(r"<[^>]+>", " ", visible))
        if not re.search(r"\bas of\b", visible, re.I):
            fail(f"{rel}: no as-of date in server-rendered text")
        if not re.search(r"\b(source|treasury|imf|census)\b", visible, re.I):
            fail(f"{rel}: no source in server-rendered text")
    return


# Debt is published per person. These names are the per-household debt fields and the
# daily-feed denominator fields that existed only to publish that figure.
HOUSEHOLD_DEBT_KEYS = (
    "debt_per_household",
    "debt_per_household_official",
    "debt_per_household_projected_now",
    "debt_per_household_usd",
    "households_official",
    "households_source",
)
PER_PERSON_KEYS = (
    "debt_per_person_official",
    "census_population_official",
    "census_population_vintage",
    "census_population_date",
    "debt_per_person_projected_now",
    "population_projected_now",
    "per_person_basis",
    "per_person_basis_code",
    "displayed_per_person",
    "displayed_per_person_note",
    "debt_per_person_official_label",
)
_HH_NEEDLES = (
    "debt_per_household",
    "households_official",
    "households_source",
)
_PUBLISHED = {".html", ".js", ".json", ".csv", ".txt", ".md"}


def check_no_household_debt():
    """Fail if a public file still carries a per-household debt field.

    Per-person fields stay, and debt_per_person_official must still be the
    Treasury close divided by the official Census count.
    """
    api = load("api/daily.json")
    present = [k for k in HOUSEHOLD_DEBT_KEYS if k in api]
    if present:
        fail("api/daily.json still has per-household fields: " + " ".join(present))
    missing = [k for k in PER_PERSON_KEYS if k not in api]
    if missing:
        fail("api/daily.json is missing per-person fields: " + " ".join(missing))
    official = api.get("debt_per_person_official")
    total = api.get("total_debt_official")
    pop = api.get("census_population_official")
    if isinstance(official, (int, float)) and isinstance(total, (int, float)) and isinstance(pop, (int, float)) and pop:
        if abs(official - round(total / pop, 2)) > 0.011:
            fail(f"debt_per_person_official {official} is not total_debt_official / census_population_official")
    else:
        fail("api/daily.json per-person official figure is not a number")
    if api.get("displayed_per_person") != "debt_per_person_official":
        fail("displayed_per_person changed")
    header = open(os.path.join(ROOT, "data", "us-debt-per-person.csv"), encoding="utf-8").readline()
    for col in ("households", "households_as_of", "debt_per_household_usd"):
        if col in header.split(","):
            fail(f"data/us-debt-per-person.csv still has column {col}")
    if "debt_per_person_usd" not in header.split(","):
        fail("data/us-debt-per-person.csv is missing debt_per_person_usd")
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_WALK and not d.startswith(".")]
        for name in files:
            ext = os.path.splitext(name)[1]
            if ext not in _PUBLISHED:
                continue
            path = os.path.join(dirpath, name)
            # The old /t/debt_per_household URL stays as a redirect. Its path is not a figure.
            rel = os.path.relpath(path, ROOT)
            if rel.startswith("t/debt_per_household"):
                continue
            text = open(path, encoding="utf-8", errors="replace").read()
            hit = next((n for n in _HH_NEEDLES if n in text), None)
            if hit:
                fail(f"{rel}: per-household field reappeared ({hit})")
                return


# October 31, 2026 is the earliest as-of this guard accepts (월간 재정동향 12월호).
# A later month-end passes when the total stays inside a band of the latest earlier
# history point. There is no second cap against the October stock: that cap would
# reject a slow drift made of ordinary monthly moves.
KR_FLOOR_AS_OF = "2026-10-31"


def korea_plausible(component):
    """Error string when the Korea stock is not a plausible newer fiscal-trends issue."""
    import datetime as dt
    import clocktime
    as_of = component.get("as_of") or ""
    value = component.get("value")
    try:
        as_of_d = dt.date.fromisoformat(as_of)
    except ValueError:
        return f"South Korea date check failed: as_of {as_of!r} is not an ISO date"
    if as_of < KR_FLOOR_AS_OF:
        return f"South Korea floor check failed: as_of {as_of} is before {KR_FLOOR_AS_OF}"
    today = clocktime.chicago_today()
    if as_of_d > today:
        return (f"South Korea future-date check failed: as_of {as_of} is after "
                f"Chicago today {today.isoformat()}")
    nxt = as_of_d.replace(day=28) + dt.timedelta(days=4)
    month_end = nxt - dt.timedelta(days=nxt.day)
    if as_of_d != month_end:
        return (f"South Korea month-end check failed: as_of {as_of} is not the month-end "
                f"{month_end.isoformat()}")
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        return f"South Korea value check failed: {value!r} is not a positive total"
    hist = [pair for pair in (component.get("history") or [])
            if isinstance(pair, (list, tuple)) and len(pair) >= 2 and pair[0] < as_of]
    if not hist:
        return f"South Korea history check failed: no point dated before {as_of}"
    prev_d, prev_v = max(hist, key=lambda pair: pair[0])
    if not isinstance(prev_v, (int, float)) or isinstance(prev_v, bool) or prev_v <= 0:
        return f"South Korea previous-value check failed: {prev_d} value {prev_v!r} is not a positive total"
    try:
        prev_dt = dt.date.fromisoformat(prev_d)
    except ValueError:
        return f"South Korea previous-date check failed: {prev_d!r} is not an ISO date"
    gap_days = (as_of_d - prev_dt).days
    if gap_days <= 0:
        return f"South Korea order check failed: as_of {as_of} is not after {prev_d}"
    # About 4% per month of gap, at least 6% for one month of issuance, capped at the fetcher's 25% jump.
    band = min(0.25, max(0.06, 0.04 * gap_days / 31))
    move = abs(value / prev_v - 1)
    if move > band:
        return (f"South Korea move check failed: {value} is {move:.1%} from {prev_d} {prev_v} "
                f"(band {band:.1%} over {gap_days} days)")
    return ""


# The Federal Finance Administration published the Q3 2026 GFS workbook on 22 Dec 2026.
# Until a refresh writes that quarter, the committed June stock is still a one-period
# reversal and must stay held. The September print continues a two-quarter decline
# after earlier quarters were revised, so that hold no longer applies. Later quarters
# are compared with the latest earlier history point, not pinned to the September stock.
CH_Q2_AS_OF = "2026-06-30"
CH_Q3_AS_OF = "2026-09-30"
CH_Q3_VALUE = 143710250108
CH_Q3_BAND = 0.01
CH_MOVE_BAND = 0.25


def switzerland_plausible(component):
    """Error string when the Swiss Confederation stock is not a plausible GFS quarter."""
    as_of = component.get("as_of") if isinstance(component, dict) else None
    if as_of is None:
        as_of = ""
    value = component.get("value") if isinstance(component, dict) else None
    as_of_d = _iso_day(as_of)
    if as_of_d is None:
        return f"Switzerland date check failed: as_of {as_of!r} is not a YYYY-MM-DD date"
    if as_of < CH_Q2_AS_OF:
        return f"Switzerland floor check failed: as_of {as_of} is before {CH_Q2_AS_OF}"
    if not _positive_finite(value):
        return f"Switzerland value check failed: as_of {as_of} value {value!r} is not a positive finite total"
    url = (component.get("source_url") or "") if isinstance(component, dict) else ""
    locator = (component.get("source_locator") or "") if isinstance(component, dict) else ""
    if "efv.admin.ch" not in url or "cgd_q-d.xlsx" not in locator:
        return "Switzerland source check failed: the stock is not cited to the EFV GFS workbook"
    if as_of == CH_Q3_AS_OF and abs(value / CH_Q3_VALUE - 1) > CH_Q3_BAND:
        return (f"Switzerland Q3 check failed: as_of {as_of} value {value} is not the EFV "
                f"30 Sep 2026 Bruttoschulden {CH_Q3_VALUE}")
    if as_of > CH_Q3_AS_OF:
        hist = [pair for pair in (component.get("history") or [])
                if isinstance(pair, (list, tuple)) and len(pair) >= 2 and isinstance(pair[0], str) and pair[0] < as_of]
        if not hist:
            return f"Switzerland history check failed: no point dated before {as_of}"
        prev_d, prev_v = max(hist, key=lambda pair: pair[0])
        if _iso_day(prev_d) is None:
            return f"Switzerland previous-date check failed: {prev_d!r} is not a YYYY-MM-DD date"
        if not _positive_finite(prev_v):
            return f"Switzerland previous-value check failed: {prev_d} value {prev_v!r} is not a positive finite total"
        move = abs(value / prev_v - 1)
        if move - CH_MOVE_BAND > 1e-9:
            return (f"Switzerland move check failed: as_of {as_of} value {value} is {move:.1%} from "
                    f"{prev_d} {prev_v}; band is {CH_MOVE_BAND:.0%}")
    return ""


# Nov 30, 2026 is the earliest as-of this guard accepts. Later rows are compared with
# the latest earlier history point, not with that November stock.
# The stored series' largest one-step moves are +3.73% (2026-01-31 to 2026-02-28)
# and -3.66% (2026-05-31 to 2026-06-30). A flat 6% lets one ordinary month through
# and rejects a jump of about 12%. The band does not widen with the gap: two missing
# months of ~3.7% would be about 7.5% and should be looked at.
TW_FLOOR_AS_OF = "2026-11-30"
TW_MOVE_BAND = 0.06


_ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def _iso_day(value):
    """A real calendar day, and only the strict YYYY-MM-DD form.

    datetime.date.fromisoformat also accepts YYYYMMDD on Python 3.11+, which this guard rejects.
    """
    import datetime as dt
    if not isinstance(value, str) or _ISO_DAY.fullmatch(value) is None:
        return None
    try:
        got = dt.date.fromisoformat(value)
    except ValueError:
        return None
    return got if got.isoformat() == value else None


def _positive_finite(value):
    import math
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def taiwan_plausible(component):
    """Error string when the Taiwan stock is not a plausible row on or after Nov 30, 2026."""
    import clocktime
    as_of = component.get("as_of") if isinstance(component, dict) else None
    if as_of is None:
        as_of = ""
    value = component.get("value") if isinstance(component, dict) else None
    as_of_d = _iso_day(as_of)
    if as_of_d is None:
        return f"Taiwan date check failed: as_of {as_of!r} is not a YYYY-MM-DD date"
    if as_of < TW_FLOOR_AS_OF:
        return f"Taiwan floor check failed: as_of {as_of} is before {TW_FLOOR_AS_OF}"
    today = clocktime.chicago_today()
    if as_of_d > today:
        return (f"Taiwan future-date check failed: as_of {as_of} is after "
                f"Chicago today {today.isoformat()}")
    if not _positive_finite(value):
        return f"Taiwan value check failed: as_of {as_of} value {value!r} is not a positive finite total"
    hist = [pair for pair in (component.get("history") or [])
            if isinstance(pair, (list, tuple)) and len(pair) >= 2 and isinstance(pair[0], str) and pair[0] < as_of]
    if not hist:
        return f"Taiwan history check failed: no point dated before {as_of}"
    prev_d, prev_v = max(hist, key=lambda pair: pair[0])
    if _iso_day(prev_d) is None:
        return f"Taiwan previous-date check failed: {prev_d!r} is not a YYYY-MM-DD date"
    if not _positive_finite(prev_v):
        return f"Taiwan previous-value check failed: {prev_d} value {prev_v!r} is not a positive finite total"
    move = abs(value / prev_v - 1)
    # Inclusive: a move of exactly 6% passes. A float that is 6% plus a rounding
    # crumb still passes; only a move clearly above 6% fails.
    if move - TW_MOVE_BAND > 1e-9:
        return (f"Taiwan move check failed: as_of {as_of} value {value} is {move:.1%} from "
                f"{prev_d} {prev_v}; band is {TW_MOVE_BAND:.0%} inclusive (<= {TW_MOVE_BAND:.0%})")
    return ""


def test_plausible_guards():
    """Future and malformed dates fail. A normal ~3.7% step passes. A large jump fails."""
    import datetime as dt
    import clocktime
    future = (clocktime.chicago_today() + dt.timedelta(days=40)).isoformat()
    tw_prev = 5871400000000
    tw_hist = [["2026-10-31", tw_prev]]
    tw_date = "2026-11-30"

    malformed = taiwan_plausible({"as_of": "2026-02-31", "value": tw_prev, "history": tw_hist})
    if "date check failed" not in malformed or "2026-02-31" not in malformed:
        fail(f"taiwan malformed date: {malformed!r}")
    ahead = taiwan_plausible({"as_of": future, "value": tw_prev, "history": tw_hist})
    if "future-date check failed" not in ahead or future not in ahead:
        fail(f"taiwan future date: {ahead!r}")
    normal_v = round(tw_prev * 1.037)
    ratio = normal_v / tw_prev - 1
    if not 0.036 <= ratio <= 0.038:
        fail(f"taiwan test step {ratio:.2%} is not about 3.7%")
    ok = taiwan_plausible({"as_of": tw_date, "value": normal_v, "history": tw_hist})
    if ok:
        fail(f"taiwan ~3.7% move should pass: {ok}")
    jump_v = round(tw_prev * 1.12)
    jumped = taiwan_plausible({"as_of": tw_date, "value": jump_v, "history": tw_hist})
    if "move check failed" not in jumped or str(jump_v) not in jumped or str(tw_prev) not in jumped:
        fail(f"taiwan 12% jump should fail with both values: {jumped!r}")
    exact = 106000000
    exact_prev = 100000000
    if abs(exact / exact_prev - 1 - 0.06) > 1e-12:
        fail("taiwan 6% fixture is not exact")
    boundary = taiwan_plausible({"as_of": tw_date, "value": exact, "history": [["2026-10-31", exact_prev]]})
    if boundary:
        fail(f"taiwan move of exactly 6% should pass: {boundary}")
    over = taiwan_plausible({"as_of": tw_date, "value": 106100000, "history": [["2026-10-31", exact_prev]]})
    if "move check failed" not in over or "inclusive" not in over:
        fail(f"taiwan move just above 6% should name the inclusive band: {over!r}")
    for bad_value in (float("nan"), float("inf"), float("-inf")):
        try:
            got = taiwan_plausible({"as_of": tw_date, "value": bad_value, "history": tw_hist})
        except Exception as exc:
            fail(f"taiwan non-finite value raised {exc!r}")
            continue
        if "value check failed" not in got:
            fail(f"taiwan non-finite value {bad_value!r}: {got!r}")
    compact = taiwan_plausible({"as_of": "20261130", "value": tw_prev, "history": tw_hist})
    if "date check failed" not in compact or "20261130" not in compact:
        fail(f"taiwan compact YYYYMMDD should fail the date check: {compact!r}")
    for raw in (20261130, None, b"2026-11-30"):
        try:
            got = taiwan_plausible({"as_of": raw, "value": tw_prev, "history": tw_hist})
        except Exception as exc:
            fail(f"taiwan non-string as_of {raw!r} raised {exc!r}")
            continue
        if "date check failed" not in got:
            fail(f"taiwan non-string as_of {raw!r}: {got!r}")
    bad_prior = taiwan_plausible({"as_of": "2026-12-11", "value": tw_prev, "history": [["19990101", tw_prev]]})
    if "previous-date check failed" not in bad_prior or "19990101" not in bad_prior:
        fail(f"taiwan compact prior date: {bad_prior!r}")
    bad_day = taiwan_plausible({"as_of": "2026-12-11", "value": tw_prev, "history": [["2026-11-31", tw_prev]]})
    if "previous-date check failed" not in bad_day or "2026-11-31" not in bad_day:
        fail(f"taiwan impossible prior date: {bad_day!r}")

    kr_floor = 1380500000000000
    kr_hist = [["2026-10-31", kr_floor]]
    kr_date = "2026-11-30"
    malformed = korea_plausible({"as_of": "2026-02-31", "value": kr_floor, "history": kr_hist})
    if "date check failed" not in malformed or "2026-02-31" not in malformed:
        fail(f"korea malformed date: {malformed!r}")
    ahead = korea_plausible({"as_of": future, "value": kr_floor, "history": kr_hist})
    if "future-date check failed" not in ahead or future not in ahead:
        fail(f"korea future date: {ahead!r}")
    kr_normal = round(kr_floor * 1.037)
    ok = korea_plausible({"as_of": kr_date, "value": kr_normal, "history": kr_hist})
    if ok:
        fail(f"korea ~3.7% move should pass: {ok}")
    kr_jump = round(kr_floor * 1.15)
    jumped = korea_plausible({"as_of": kr_date, "value": kr_jump, "history": kr_hist})
    if "move check failed" not in jumped or str(kr_jump) not in jumped or str(kr_floor) not in jumped:
        fail(f"korea 15% jump should fail with both values: {jumped!r}")
    # 21% above the October stock, but only 3% past the previous point. The old
    # fixed cap would reject this. The moving band should not.
    drifted = round(kr_floor * 1.21)
    near = round(drifted / 1.03)
    ok = korea_plausible({"as_of": kr_date, "value": drifted, "history": [["2026-10-31", near]]})
    if ok:
        fail(f"korea slow drift past the old October cap should pass: {ok}")

    ch_src = {
        "source_url": "https://www.efv.admin.ch/de/fs-daten",
        "source_locator": "cgd_q-d.xlsx on data.finance.admin.ch, row Bruttoschulden",
    }
    q2 = switzerland_plausible({**ch_src, "as_of": "2026-06-30", "value": 177553647048})
    if q2:
        fail(f"switzerland June 2026 stock should pass: {q2}")
    q3 = switzerland_plausible({**ch_src, "as_of": "2026-09-30", "value": CH_Q3_VALUE})
    if q3:
        fail(f"switzerland September 2026 stock should pass: {q3}")
    old = switzerland_plausible({**ch_src, "as_of": "2026-03-31", "value": 181380400109})
    if "floor check failed" not in old:
        fail(f"switzerland March 2026 stock should fail the floor: {old!r}")
    wrong_q3 = switzerland_plausible({**ch_src, "as_of": "2026-09-30", "value": 177553647048})
    if "Q3 check failed" not in wrong_q3 or str(CH_Q3_VALUE) not in wrong_q3:
        fail(f"switzerland unrevised June stock dated September should fail: {wrong_q3!r}")
    later_ok = switzerland_plausible({
        **ch_src, "as_of": "2026-12-31", "value": round(CH_Q3_VALUE * 1.04),
        "history": [["2026-09-30", CH_Q3_VALUE]],
    })
    if later_ok:
        fail(f"switzerland 4% move after Q3 should pass: {later_ok}")
    later_jump = switzerland_plausible({
        **ch_src, "as_of": "2026-12-31", "value": round(CH_Q3_VALUE * 1.30),
        "history": [["2026-09-30", CH_Q3_VALUE]],
    })
    if "move check failed" not in later_jump:
        fail(f"switzerland 30% jump after Q3 should fail: {later_jump!r}")


def check_this_pass():
    """The accuracy pass: root-relative feed urls, the two US dates, rate holds, Taiwan, links."""
    import datetime as dt
    places = []
    for fn in os.listdir(os.path.join(ROOT, "places")):
        if fn.endswith(".json"):
            places.append(json.load(open(os.path.join(ROOT, "places", fn), encoding="utf-8")))
    by = {p["slug"]: p for p in places}
    ee = by.get("estonia")
    if not ee:
        fail("estonia place file missing")
    else:
        fresh_jan = places_build.freshness(ee, dt.date(2027, 1, 2))
        fresh_after = places_build.freshness(ee, dt.date(2027, 1, 23))
        if fresh_jan["stale"]:
            fail(f"Estonia is stale on 2027-01-02 (age {fresh_jan['age']}, threshold {fresh_jan['stale_after']})")
        if not fresh_after["stale"]:
            fail("Estonia Q2 2026 is still current on 2027-01-23, after the Eurostat Q3 release window")
    jp = by.get("japan")
    if not jp or not places_build.freshness(jp)["reversal"] or places_build.calc(jp)["rate"]:
        fail("Japan is still ticking a rate dominated by one quarter")
    tw = by.get("taiwan")
    twc = (tw or {}).get("components", [{}])[0]
    bad_tw = taiwan_plausible(twc) if tw else "Taiwan place file missing"
    if bad_tw:
        fail(bad_tw)
    if "nta.gov.tw/singlehtml/17" not in twc.get("source_url", ""):
        fail("Taiwan source URL is not the treasury clock page")
    kr = page("countries/south-korea/index.html")
    krp = by.get("south-korea")
    krc = (krp or {}).get("components", [{}])[0]
    if not krp:
        fail("South Korea place file missing")
    else:
        bad = korea_plausible(krc)
        if bad:
            fail(bad)
        url = krc.get("source_url") or ""
        if "mpb.go.kr/web/main/bbs" in kr or "mpb.go.kr/web/main/bbs" in url:
            fail("South Korea still cites the retired publications path")
        pst = (urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("pstSn") or [""])[0]
        if "key=2607150044" not in url or not pst.isdigit() or f"pstSn={pst}" not in kr:
            fail("South Korea page does not cite the Monthly Fiscal Trends issue in the place file")
        parts = (krc.get("as_of") or "").split("-")
        if len(parts) == 3 and all(part.isdigit() for part in parts):
            row = f"row {int(parts[0])}.{int(parts[1])}"
            if row not in (krc.get("source_locator") or "") or row not in kr:
                fail(f"South Korea citation does not name section 5 {row}")
    for rel in ("places/chile.json", "places/india.json", "data/debt_by_year.json"):
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        if "http://www.ine.gob.cl" in text or "http://dea.gov.in" in text:
            fail(f"{rel} still has a plain-http source link")
    search = load("api/search.json")
    for hit in search["places"]:
        if not str(hit.get("u") or "").startswith("/"):
            fail(f"search url for {hit.get('n')} is not root-relative")
    places_api = load("api/places.json")
    for row in places_api["places"]:
        if not str(row.get("url") or "").startswith("/"):
            fail(f"places.json url for {row.get('slug')} is not root-relative")
    standalone = page("dist/debtclock-standalone.html")
    if 'id="pcl" href="https://everydebtclock.com/states/' not in standalone and 'id="pcl" href="https://everydebtclock.com/countries/' not in standalone:
        fail("standalone homepage card is not an absolute place url")
    if 'href="states/' in standalone or 'href="countries/' in standalone:
        fail("standalone file still has a relative place link")
    world = page("world/index.html")
    if "Treasury federal gross debt" not in world or "IMF general government, end-2025" not in world:
        fail("world US row does not label the Treasury total and the IMF general-government stock")
    nauru = page("countries/nauru/index.html")
    nauru_rate = re.search(r'data-r="([^"]+)"', nauru)
    if not nauru_rate or float(nauru_rate.group(1)) == 0 or "Shown fixed" in nauru:
        fail("Nauru is still held; a same-sign move over 25% should tick")
    if "The IMF series jumps" not in nauru:
        fail("Nauru is missing the large-move caveat")
    if "whipsaw" in nauru.lower() or "whipsaw" in world.lower():
        fail("a page still says whipsaw")
    sudan = page("countries/sudan/index.html")
    if 'id="method"' in sudan:
        sudan_method = sudan.split('id="method"', 1)[-1].split("</section>", 1)[0]
    else:
        sudan_method = ""
        for para in re.findall(r"<p\b[^>]*>.*?</p>", sudan, re.S):
            if "That straight line is not drawn" in para:
                sudan_method = para
                break
    if 'data-r="0"' not in sudan or "reverses the prior trend" not in sudan or "Shown fixed" not in sudan:
        fail("Sudan is not held for a reversal of the prior trend")
    if sudan_method.lower().count("more than 25%") != 1:
        fail("Sudan's held paragraph says more than 25% more than once")
    import fetch_korea
    fetch_korea.test_citation_idempotent()
    import fetch_argentina
    fetch_argentina.test_bulletin_links_relative_and_absolute()
    daily = open(os.path.join(ROOT, "api", "daily.txt"), encoding="utf-8").read()
    if "11:59:59 PM Eastern" not in daily or "10:59:59 PM Central" not in daily:
        fail("daily.txt does not say when the days-to-limit count starts")
    import rate_rule
    weo = load("data/world_weo_debt.json")
    by_iso = {e["iso3"]: e for e in weo["economies"]}
    for iso, should_hold in (
        ("MHL", True), ("SDN", True),
        ("NRU", False), ("BWA", False), ("NGA", False), ("KAZ", False), ("BTN", False), ("IRQ", False),
        ("KWT", False), ("COD", False), ("SWZ", False), ("GUY", False), ("RUS", False),
    ):
        e = by_iso[iso]
        d = rate_rule.decide(e.get("debt_2024_usd"), e["debt_2025_usd"], e["debt_2026_usd"], e["rate_usd_per_sec"])
        if d["held"] != should_hold:
            fail(f"{e['name']} held={d['held']} ({d['kind']}); expected held={should_hold}")
    mx, ar = by.get("mexico"), by.get("argentina")
    if not mx or places_build.release_lag_days(mx) != 60:
        fail("Mexico release lag is not 60 days")
    if places_build.freshness(mx, dt.date(2026, 12, 16))["stale"]:
        fail("Mexico is stale on 2026-12-16; the 60-day lag should still cover September")
    if not ar:
        fail("Argentina place file missing")
    else:
        arc = ar["components"][0]
        # September 30 is 77 days old on Dec 16, past the 76-day window. October is still inside it.
        if arc.get("as_of", "") < "2026-10-31":
            fail(f"Argentina as_of {arc.get('as_of')} is before the October 2026 bulletin")
        if places_build.freshness(ar, dt.date(2026, 12, 16))["stale"]:
            fail("Argentina is stale on 2026-12-16; the October bulletin should still be inside the 76-day window")
        sept = 486628000000
        if not (0.5 * sept <= (arc.get("value") or 0) <= 2 * sept):
            fail(f"Argentina {arc.get('value')} is outside a plausible band of the September 2026 stock")
    ch = by.get("switzerland")
    chc = (ch or {}).get("components", [{}])[0]
    bad_ch = switzerland_plausible(chc) if ch else "Switzerland place file missing"
    if bad_ch:
        fail(bad_ch)
    # June 2026 is still the committed stock until the refresh writes Q3. That window
    # is a one-period reversal. September 2026 is not: Q2 and Q3 both fell.
    if ch and (chc.get("as_of") or "") < CH_Q3_AS_OF and not places_build.freshness(ch)["reversal"]:
        fail("switzerland is no longer held because one period dominates")
    for slug in ("japan", "denmark", "ireland", "portugal", "slovenia", "peru"):
        p = by.get(slug)
        if not p or not places_build.freshness(p)["reversal"]:
            fail(f"{slug} is no longer held because one period dominates")
    jp_page = page("countries/japan/index.html")
    if "single period" not in jp_page:
        fail("Japan page does not say the rate is dominated by one period")


def main():
    test_plausible_guards()
    places_api = load("api/places.json")
    check_no_household_debt()
    check_treasury_record_lag()
    check_awards()
    check_stale_and_holds(places_api)
    check_world_review()
    check_imf_explain()
    check_official_per_person_label()
    check_per_person()
    check_sampling_and_copy(places_api)
    check_held_copy()
    check_this_pass()
    check_egypt_source()
    check_stray_quotes()
    check_jsonld()
    if ERRORS:
        print(f"check_guards: {len(ERRORS)} failure(s)", file=sys.stderr)
        for msg in ERRORS[:40]:
            print("check_guards:", msg, file=sys.stderr)
        sys.exit(1)
    print("check_guards ok")


if __name__ == "__main__":
    main()
