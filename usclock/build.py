#!/usr/bin/env python3
"""Build the US-only static site into preview-site/ (or --out)."""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import os
import shutil
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from usclock.holidays import at_least_one_business_day_behind
from usclock.households import load_households
from usclock.net import get_json
from usclock.model import D, money, per_person

SNAPSHOT = os.path.join(ROOT, "data", "us_clock.json")
STATIC = os.path.join(ROOT, "usclock", "static")
ANALYTICS_PATH = os.path.join(ROOT, "analytics.html")
SITE = "https://everydebtclock.com"
# Same GoatCounter site code the previous site used. Do not invent a new one.
GOATCOUNTER_SNIPPET = (
    '<script data-goatcounter="https://everydebtclock.goatcounter.com/count" '
    'async src="//gc.zgo.at/count.js"></script>'
)
MODE = "preview"
# Bump when clock.js, site.css, or embed.js changes so phones do not keep a cached copy.
ASSET_V = "20261231e"
# Heights sized to each widget on a narrow phone, with a little room so nothing clips.
EMBED_HEIGHT = 560
EMBED_CHOICES = (
    {"id": "total", "label": "Total", "suffix": "total/", "height": 172, "title": "US national debt"},
    {"id": "debt-limit-room", "label": "Debt-limit room", "suffix": "debt-limit-room/", "height": 168, "title": "US debt-limit room left"},
    {"id": "per-household", "label": "Per household", "suffix": "per-household/", "height": 168, "title": "US debt per household"},
    {"id": "per-person", "label": "Per person", "suffix": "per-person/", "height": 152, "title": "US debt per person"},
    {"id": "all", "label": "All", "suffix": "", "height": EMBED_HEIGHT, "title": "US National Debt Ticker"},
)


def is_preview() -> bool:
    return MODE != "production"


def goatcounter_snippet() -> str:
    """Return the committed GoatCounter tag. Main pages only; widgets stay untracked."""
    with open(ANALYTICS_PATH, encoding="utf-8") as f:
        snippet = f.read().strip()
    if snippet != GOATCOUNTER_SNIPPET:
        raise SystemExit("analytics.html does not match the stored GoatCounter snippet")
    return snippet


PENNY_LATEST = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=1"
    "&fields=record_date,tot_pub_debt_out_amt"
)


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def fmt_usd(v) -> str:
    n = D(v)
    sign = "-" if n < 0 else ""
    q = abs(n)
    whole, frac = f"{q:.2f}".split(".")
    grouped = f"{int(whole):,}"
    return f"{sign}${grouped}.{frac}"


def fmt_usd_short(v) -> str:
    n = float(v)
    if abs(n) >= 1e12:
        return f"${n/1e12:.2f} trillion"
    if abs(n) >= 1e9:
        return f"${n/1e9:.1f} billion"
    return fmt_usd(v)


def fmt_date(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return d.strftime("%b %-d, %Y")


def treasury_latest() -> str | None:
    try:
        return get_json(PENNY_LATEST, timeout=20)["data"][0]["record_date"]
    except Exception:
        return None


def load_annual() -> list[tuple[int, float]]:
    path = os.path.join(ROOT, "data", "us-debt-annual.csv")
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            year = int(r["fiscal_year"])
            if year >= 1980:
                rows.append((year, float(r["total_public_debt_outstanding_usd"])))
    return rows


def chart_svg(points: list[tuple[int, float]]) -> str:
    if len(points) < 2:
        return ""
    w, h, pad = 720, 280, 36
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    minx, maxx = min(xs), max(xs)
    maxy = max(ys) * 1.05
    def X(x):
        return pad + (x - minx) / (maxx - minx) * (w - 2 * pad)
    def Y(y):
        return h - pad - (y / maxy) * (h - 2 * pad)
    poly = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in points)
    return (
        f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="US national debt by fiscal year, 1980 to {maxx}">'
        f'<polyline fill="none" stroke="currentColor" stroke-width="2.2" points="{poly}"/>'
        f'<text x="{pad}" y="{h-10}" fill="currentColor" font-size="12">{minx}</text>'
        f'<text x="{w-pad}" y="{h-10}" text-anchor="end" fill="currentColor" font-size="12">{maxx}</text>'
        f'<text x="{pad}" y="18" fill="currentColor" font-size="12">Chart scale top {fmt_usd_short(maxy)}, not today\'s debt</text>'
        f"</svg>"
    )


def layout(title: str, body: str, path: str, description: str, extra_head: str = "", noindex: bool | None = None) -> str:
    if noindex is None:
        noindex = is_preview()
    robots = '<meta name="robots" content="noindex,nofollow">' if noindex else ""
    canon = SITE + (path if path != "/404.html" else "/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canon)}">
{robots}
<meta property="og:type" content="website">
<meta property="og:site_name" content="US National Debt Ticker">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canon)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<script type="application/ld+json">{json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "name": "US National Debt Ticker", "url": SITE + "/"},
            {"@type": "WebSite", "name": "US National Debt Ticker", "url": SITE + "/"},
        ],
    })}</script>
<meta name="theme-color" content="#0c0b0a">
<link rel="icon" href="{rel(path)}icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{rel(path)}site.css?v={ASSET_V}">
{goatcounter_snippet()}
{extra_head}
</head>
<body>
<div class="wrap">
<header class="top">
  <a class="brand" href="{rel(path) or './'}">US National Debt Ticker</a>
  <nav class="top-nav" aria-label="Site">
    <a class="embed-link" href="{embed_href(path)}">Embed</a>
    <button class="theme" id="theme" type="button" aria-pressed="false">Light mode</button>
  </nav>
</header>
{body}
<footer class="site-foot">
  <a href="{rel(path)}methodology/">Methodology</a> ·
  <a href="{rel(path)}about/">About</a> ·
  <a href="{rel(path)}privacy/">Privacy</a> ·
  <a href="{rel(path)}terms/">Terms</a> ·
  <a href="{rel(path)}contact/">Contact</a><br>
  US National Debt Ticker · Independent site, not affiliated with the U.S. government.
</footer>
</div>
<script src="{rel(path)}clock.js?v={ASSET_V}"></script>
</body>
</html>
"""


def rel(path: str) -> str:
    if path == "/":
        return ""
    depth = path.strip("/").count("/") + 1
    return "../" * depth


def embed_href(path: str) -> str:
    if path == "/":
        return "#put-on-your-site"
    return rel(path) + "embed/"


def embed_src(theme: str | None = None, show: str | None = None, suffix: str = "") -> str:
    query = []
    if theme == "light":
        query.append("theme=light")
    if show:
        query.append("show=" + show)
    return f"{SITE}/embed/us/{suffix}" + (("?" + "&".join(query)) if query else "")


def embed_snippet(theme: str | None = None, suffix: str = "", height: int | None = None, title: str = "US National Debt Ticker") -> str:
    return (
        f'<iframe src="{embed_src(theme, suffix=suffix)}" title="{esc(title)}" width="100%" '
        f'height="{height or EMBED_HEIGHT}" style="border:0;max-width:100%" loading="lazy"></iframe>\n'
        f'<a href="{SITE}/">US National Debt Ticker</a>'
    )


def embed_choice_payload(preview_base: str) -> dict:
    base = preview_base if preview_base.endswith("/") else preview_base + "/"
    choices = {}
    for item in EMBED_CHOICES:
        preview = base + item["suffix"]
        choices[item["id"]] = {
            "height": item["height"],
            "darkSrc": preview,
            "lightSrc": preview + "?theme=light",
            "darkCode": embed_snippet(suffix=item["suffix"], height=item["height"], title=item["title"]),
            "lightCode": embed_snippet("light", suffix=item["suffix"], height=item["height"], title=item["title"]),
        }
    return choices


def embed_panel(preview_base: str) -> str:
    choices = embed_choice_payload(preview_base)
    default = choices["all"]
    buttons = "".join(
        f'<button type="button" class="embed-choice-btn" data-embed-choice="{esc(item["id"])}" '
        f'aria-pressed="{"true" if item["id"] == "all" else "false"}">{esc(item["label"])}</button>'
        for item in EMBED_CHOICES
    )
    return f"""
    <div class="embedbox" id="embed-box">
      <p class="embed-lead">Free. The widget sets no cookies and loads no tracking. The credit link stays on the widget, and it works on mobile.</p>
      <div class="embed-choices" role="group" aria-label="Which number to embed">
        {buttons}
      </div>
      <div class="embed-theme" role="group" aria-label="Embed colors">
        <button type="button" class="embed-theme-btn" data-embed-theme="dark" aria-pressed="true">Dark</button>
        <button type="button" class="embed-theme-btn" data-embed-theme="light" aria-pressed="false">Light</button>
      </div>
      <iframe id="embed-preview" class="embed-preview" src="{esc(default["darkSrc"])}" title="Live preview of the US National Debt Ticker embed" width="100%" height="{default["height"]}" style="border:0"></iframe>
      <button class="copy" id="copy-embed" type="button">Copy embed code</button>
      <textarea id="embed-code" readonly spellcheck="false" aria-label="Embed code">{esc(default["darkCode"])}</textarea>
      <script type="application/json" id="embed-choices">{json.dumps(choices)}</script>
      <ol class="embed-steps">
        <li>Copy the code.</li>
        <li>Paste it into your site’s HTML, or an HTML/Embed block in WordPress, Squarespace, Wix, Webflow, Ghost, or Substack-style editors.</li>
        <li>Done. It updates itself every day.</li>
      </ol>
    </div>
"""


def write(out: str, path: str, text: str) -> None:
    full = os.path.join(out, path.lstrip("/"))
    os.makedirs(os.path.dirname(full) or out, exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


def daily_payload(snap: dict, latest: str | None) -> dict:
    stale = at_least_one_business_day_behind(snap["treasury_record_date"], latest or snap["treasury_record_date"])
    c = snap.get("crossing_41t") or {}
    return {
        "schema_version": 3,
        "built_at": snap["built_at"],
        "built_at_utc": snap["built_at_utc"],
        "as_of": {
            "debt_to_penny": snap["inputs"]["debt_to_penny"]["as_of"],
            "dts_table_iiic": snap["inputs"]["dts_table_iiic"]["as_of"],
            "census_population": snap["inputs"]["census_population"]["as_of"],
        },
        "treasury_record_date": snap["treasury_record_date"],
        "treasury_latest_seen": latest,
        "total_debt_official": float(snap["total_debt_official"]),
        "total_debt_official_exact": snap["total_debt_official"],
        "debt_held_public": float(snap["debt_held_public"]),
        "intragovernmental": float(snap["intragovernmental"]),
        "live_estimate_is_estimate": True,
        "per_second_rate": round(snap["rate_per_second"], 2),
        "pace_per_day": round(snap["pace_per_day"], 2),
        "t0": snap["t0"],
        "held_at_debt_limit": snap["held_at_debt_limit"],
        "per_second_rate_method": "90-day least-squares trend of Debt to the Penny",
        "debt_per_person_official": float(snap["debt_per_person_official"]),
        "census_population_official": snap["census_population_official"],
        "census_population_vintage": snap["census_population_vintage"],
        "census_population_date": snap["census_population_date"],
        "per_person_basis": "Official Treasury total divided by Census Vintage 2026 resident population. Per person only.",
        "debt_subject_to_limit": float(snap["debt_subject_to_limit"]),
        "statutory_limit": float(snap["statutory_limit"]),
        "dts_record_date": snap["dts_record_date"],
        "debt_limit_headroom": float(snap["debt_limit_headroom"]),
        "stale": stale,
        "stale_rule": "stale is true when treasury_record_date is one or more US federal business days behind Treasury's latest Debt to the Penny record. Weekends and federal holidays do not count. This file is static between builds; compare treasury_record_date with Treasury, and read built_at.",
        "source_url": snap["inputs"]["debt_to_penny"]["source_url"],
        "source_api": snap["inputs"]["debt_to_penny"]["source_api"],
        "site_url": SITE,
        "total_debt_41t_crossing": c,
        "preview": is_preview(),
    }


def homepage(snap: dict, daily: dict) -> str:
    hh = load_households()
    official = fmt_usd(snap["total_debt_official"])
    date = fmt_date(snap["treasury_record_date"])
    pp = fmt_usd(snap["debt_per_person_official"])
    ph = fmt_usd(per_person(D(snap["total_debt_official"]), int(hh["households"])))
    headroom = fmt_usd(snap["debt_limit_headroom"])
    pop = f"{snap['census_population_official']:,}"
    households = f"{int(hh['households']):,}"
    census_date = fmt_date(snap["census_population_date"])
    dts_date = fmt_date(snap["dts_record_date"])
    stale_hidden = "" if daily["stale"] else " hidden"
    cross = snap.get("crossing_41t") or {}
    if cross.get("already_crossed"):
        cross_html = "<p>The official total is already at or above $41 trillion.</p>"
    elif cross.get("date"):
        cross_html = (
            f"<p>At the recent pace, total public debt is projected to cross <b>$41 trillion</b> on "
            f"<b>{esc(cross['date_label'])}</b>, around {esc(cross['time_label'])}. "
            f"That date is a projection from the latest official close, not a Treasury forecast. "
            f"It is total public debt, not debt subject to the statutory limit.</p>"
        )
    else:
        cross_html = "<p>A $41 trillion projection is not available from the current pace.</p>"
    chart = chart_svg(load_annual())
    body = f"""
<main>
  <section class="hero">
    <p class="kicker">Live estimate</p>
    <h1>US National Debt Ticker: Live National Debt</h1>
    <p class="live num" id="live">{esc(official)}</p>
    <p class="quiet">Live estimate · Official: {esc(official)} as of {esc(date)} · U.S. Treasury, Debt to the Penny</p>
    <p class="notice" id="stale-notice"{stale_hidden}>Update pending: Treasury has published a newer figure. The official amount on this page is {esc(official)} as of {esc(date)}.</p>
    <noscript>
      <p>The official US national debt is {esc(official)} as of {esc(date)}. Debt-limit room left is {esc(headroom)} as of {esc(dts_date)}. Per household is {esc(ph)}. Per person is {esc(pp)}. Source: U.S. Treasury and the Census Bureau. The live estimates need JavaScript.</p>
    </noscript>
  </section>
  <section class="facts" aria-label="Live estimates">
    <div class="fact"><span class="lbl" id="headroom-label">Debt-limit room left</span><span class="val num" id="headroom">{esc(headroom)}</span><span class="when">Official: {esc(headroom)}, Daily Treasury Statement, {esc(dts_date)}. The official limit uses debt subject to the limit, not total public debt.</span></div>
    <div class="fact"><span class="lbl" id="per-household-label">Per household</span><span class="val num" id="per-household">{esc(ph)}</span><span class="when">Official: {esc(ph)}, Treasury {esc(date)} ÷ Census HH-1 {esc(households)} households, 2026</span></div>
    <div class="fact"><span class="lbl" id="per-person-label">Per person</span><span class="val num" id="per-person">{esc(pp)}</span><span class="when">Official: {esc(pp)}, Treasury {esc(date)} ÷ Census {esc(pop)} residents on {esc(census_date)}</span></div>
  </section>
  <section class="block">
    <h2>Official figure</h2>
    <p>As of {esc(date)}, total public debt outstanding was <b>{esc(official)}</b>. Debt held by the public was {esc(fmt_usd(snap['debt_held_public']))}. Intragovernmental holdings were {esc(fmt_usd(snap['intragovernmental']))}. Source: <a href="https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny" rel="noopener">U.S. Treasury, Debt to the Penny</a>.</p>
    <p>The large number above is a live estimate. It starts from that official close and moves at the recent pace until Treasury publishes the next business day. On weekends and federal holidays there is no new official record, so the as-of date stays on the last business-day close.</p>
  </section>
  <section class="block">
    <h2>History by year</h2>
    {chart}
    <p class="note">Fiscal-year totals from Treasury Historical Debt Outstanding. Source file: <a href="data/us-debt-annual.csv">us-debt-annual.csv</a>.</p>
  </section>
  <section class="block">
    <h2>$41 trillion</h2>
    {cross_html}
  </section>
  <section class="block" id="put-on-your-site">
    <h2>Put this clock on your site</h2>
    {embed_panel("embed/us/")}
    <p class="note"><a href="embed/">Embed help and FAQ</a>.</p>
  </section>
</main>
<script type="application/json" id="clock-data">{json.dumps({
        "treasury_record_date": snap["treasury_record_date"],
        "total_debt_official": snap["total_debt_official"],
        "t0": snap["t0"],
        "rate_per_second": snap["rate_per_second"],
        "held_at_debt_limit": snap["held_at_debt_limit"],
        "census_population_official": snap["census_population_official"],
        "debt_per_person_official": snap["debt_per_person_official"],
        "census_households_official": int(load_households()["households"]),
        "debt_limit_headroom": snap["debt_limit_headroom"],
        "pace_per_day": snap["pace_per_day"],
        "stale": daily["stale"],
        "treasury_latest_seen": daily.get("treasury_latest_seen"),
    })}</script>
"""
    desc = (
        f"US national debt clock. Official total {official} as of {date}, "
        f"{pp} per person. Live figure is an estimate from Treasury Debt to the Penny."
    )
    return layout(
        "US National Debt Ticker: Live National Debt | US National Debt Ticker",
        body,
        "/",
        desc,
    )


def simple_page(path: str, title: str, heading: str, inner: str) -> str:
    body = f'<main class="prose"><h1>{esc(heading)}</h1>{inner}</main>'
    return layout(title, body, path, heading)


def methodology(snap: dict) -> str:
    v = snap["validation"]
    rows = "".join(
        f"<tr><td>{esc(fmt_date(r['to']))}</td><td class='num'>{esc(fmt_usd(r['projected']))}</td>"
        f"<td class='num'>{esc(fmt_usd(r['official']))}</td><td class='num'>{r['error_pct']:+.3f}%</td></tr>"
        for r in v["rows"][-10:]
    )
    inner = f"""
<p class="muted">Built {esc(snap['built_at'])}. Three official inputs, each with its own date.</p>
<h2>Sources</h2>
<ul>
<li><b>Total public debt</b>, held by the public, and intragovernmental holdings: <a href="https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/debt-to-the-penny">Treasury Debt to the Penny</a>, as of {esc(fmt_date(snap['treasury_record_date']))}.</li>
<li><b>Debt subject to the limit</b> and the statutory limit: <a href="https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/debt-subject-to-limit">Daily Treasury Statement Table III-C</a>, as of {esc(fmt_date(snap['dts_record_date']))}. Headroom is the limit minus debt subject to the limit. Table III-C amounts are published in millions of dollars.</li>
<li><b>Population</b>: Census Vintage 2026, {snap['census_population_official']:,} residents on {esc(fmt_date(snap['census_population_date']))}, released {esc(fmt_date(snap['inputs']['census_population']['released']))}. Per person is the official Treasury total divided by that count. The population is not projected.</li>
<li><b>Households</b>: Census Table HH-1, {int(load_households()['households']):,} households in 2026, published as {int(load_households()['published_total_households_thousands']):,} thousand. Source: <a href="{esc(load_households()['source_url'])}">HH-1 spreadsheet</a>, from the <a href="{esc(load_households()['table_url'])}">Historical Households Tables</a>. Per household is the official Treasury total divided by that count. The household count is not projected. HH-1 counts households from the CPS ASEC, not housing units.</li>
</ul>
<p>Total public debt and debt subject to the limit are different measures. The $41 trillion date uses total public debt. Headroom uses debt subject to the limit. Neither date is an X-date.</p>
<h2>Live estimate</h2>
<p><code>value(now) = latest official close + rate × (now − end of that record day, 11:59:59 PM Eastern)</code>. The rate is the 90-day least-squares slope of Debt to the Penny, currently {esc(fmt_usd_short(snap['pace_per_day']))} a day. When Treasury publishes a new record, the base resets. If debt subject to the limit reaches the statutory limit, the clock stops projecting growth and holds at the official figure.</p>
<p>Weekends and federal holidays have no Debt to the Penny record. The clock keeps projecting from the last business-day close, and the as-of date stays on that close. Freshness is counted in business days.</p>
<section class="block backtest" id="backtest">
<h2>Backtest</h2>
<p>Each of the last {v['n']} business days is projected from the previous close and its then-trailing 90-day slope, then compared with the official figure. Average absolute error {v['mean_abs_error_pct']:.3f}%. Largest {v['max_abs_error_pct']:.3f}%. Threshold {v['threshold_pct']}%.</p>
<div class="table-scroll"><table><thead><tr><th>Projected for</th><th>Projection</th><th>Treasury actual</th><th>Error</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>The daily log is <a href="../data/validation_log.csv">validation_log.csv</a>.</p>
</section>
<h2>Revisions and missing days</h2>
<p>Each refresh re-downloads recent Debt to the Penny history. If Treasury revised an earlier record, the stored series is updated and the change is logged. If a source cannot be read, the build stops rather than publishing a guessed figure.</p>
"""
    return simple_page("/methodology/", "Methodology | US National Debt Ticker", "Methodology", inner)


def about() -> str:
    inner = """
<p>US National Debt Ticker is an independent site run by Hypergame LLC, a Texas limited liability company. It publishes one US national debt clock from official figures.</p>
<p>The live number is an estimate. The official Treasury figure and its date sit beside it. Per person uses the Census resident population. Debt-limit room left uses the Daily Treasury Statement.</p>
<p>We are not affiliated with the U.S. government. Nothing here is financial advice.</p>
"""
    return simple_page("/about/", "About | US National Debt Ticker", "About", inner)


def privacy() -> str:
    if is_preview():
        host = "If this preview is hosted on a public file mirror, that host may keep ordinary request logs. The production site, when published, is delivered through GitHub Pages and Cloudflare, which process IP addresses to serve pages."
    else:
        host = "The site is delivered through GitHub Pages and Cloudflare, which process IP addresses to serve pages."
    inner = f"""
<p>The main pages use <a href="https://www.goatcounter.com/" rel="noopener">GoatCounter</a>, a privacy-focused analytics service. It does not use cookies and does not track you across other websites. It records the page you viewed, the site that referred you, your browser and operating system type, screen size, your browser’s language setting, and an approximate country. Your IP address is used only to work out the country and to avoid counting the same visit twice; GoatCounter does not store it. We see only totals, such as how many people viewed a page today. See <a href="https://www.goatcounter.com/help/privacy" rel="noopener">GoatCounter’s privacy policy</a>.</p>
<p>The embed widgets under <code>/embed/us/</code> set no cookies and load no analytics, so a visit on another site is not counted here.</p>
<p>This site does not use advertising cookies.</p>
<p>The main clock can store a light or dark preference in your browser’s local storage, under the key <code>edc.theme</code>. That stays on your device.</p>
<p>{host}</p>
<p>Questions: <a href="../contact/">contact</a>.</p>
"""
    return simple_page("/privacy/", "Privacy | US National Debt Ticker", "Privacy", inner)


def terms() -> str:
    inner = """
<p>US National Debt Ticker is operated by Hypergame LLC. The site is information only. It is not financial, investment, tax, or legal advice.</p>
<p>Figures come from official sources named on the methodology page. A live clock is a projection from the latest official number, not a new official release.</p>
<p>You may embed the US clock if you keep the credit link. Do not present it as an official government display.</p>
<p>These terms are governed by the laws of the State of Texas.</p>
"""
    return simple_page("/terms/", "Terms | US National Debt Ticker", "Terms", inner)


def contact() -> str:
    inner = """
<p>Email <a href="mailto:hello@everydebtclock.com">hello@everydebtclock.com</a>.</p>
<p>Use this address for questions about the figures, corrections, or the free embed. If you are writing about a number, include the figure and its date.</p>
"""
    return simple_page("/contact/", "Contact | US National Debt Ticker", "Contact", inner)


def embed_index(snap: dict) -> str:
    inner = f"""
<p>Pick one number, or all of them. The preview below is exactly what visitors will see.</p>
{embed_panel("us/")}
<p class="muted">Official close {esc(fmt_usd(snap['total_debt_official']))} as of {esc(fmt_date(snap['treasury_record_date']))}.</p>
<h2>WordPress</h2>
<p>In WordPress, add a Custom HTML block and paste the code into that block.</p>
<h2>FAQ</h2>
<h3>Is it free?</h3>
<p>Yes. You can put the clock on your site at no cost.</p>
<h3>Does it update automatically?</h3>
<p>Yes. The live estimates tick on their own, and the official figures refresh when this site updates each day.</p>
<h3>Can I change the size?</h3>
<p>Yes. Each snippet already has a height that fits that widget. You can change the iframe height and keep <code>width="100%"</code> so it fits the page.</p>
<h3>Dark or light?</h3>
<p>Use the Dark and Light buttons above. Light adds <code>?theme=light</code> to the embed address, and the code updates with it.</p>
<h3>What does it show?</h3>
<p>You can embed the live total, debt-limit room left, debt per household, debt per person, or all of them together. Each live figure is an estimate. The official figure and date sit under it. The all-in-one widget stays at <code>{esc(embed_src())}</code>.</p>
<h3>Where do the numbers come from?</h3>
<p>Total debt comes from U.S. Treasury Debt to the Penny. Debt-limit room comes from the Daily Treasury Statement. Per person uses the Census Vintage 2026 resident population. Per household uses Census Table HH-1, 137,100,000 households in 2026.</p>
"""
    return simple_page("/embed/", "Put the US debt clock on your site | US National Debt Ticker", "Put this clock on your site", inner)


def embed_widget(snap: dict) -> str:
    payload = {
        "base": snap["total_debt_official"],
        "rate": snap["rate_per_second"],
        "t0": snap["t0"],
        "held": snap["held_at_debt_limit"],
        "as_of": snap["treasury_record_date"],
        "official": snap["total_debt_official"],
        "population": snap["census_population_official"],
        "per_person_official": snap["debt_per_person_official"],
        "households": int(load_households()["households"]),
        "headroom": snap["debt_limit_headroom"],
        "dts_date": snap["dts_record_date"],
        "pace_per_day": snap["pace_per_day"],
        "census_date": snap["census_population_date"],
    }
    official = fmt_usd(snap["total_debt_official"])
    date = fmt_date(snap["treasury_record_date"])
    pp = fmt_usd(snap["debt_per_person_official"])
    hh = load_households()
    ph = fmt_usd(per_person(D(snap["total_debt_official"]), int(hh["households"])))
    headroom = fmt_usd(snap["debt_limit_headroom"])
    dts_date = fmt_date(snap["dts_record_date"])
    pop = f"{snap['census_population_official']:,}"
    households = f"{int(hh['households']):,}"
    census_date = fmt_date(snap["census_population_date"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>US National Debt Ticker</title>
<script>
(function(){{
  var q=new URLSearchParams(location.search);
  if(q.get("theme")==="light")document.documentElement.classList.add("light");
  var show=(q.get("show")||"total,room,per-person,per-household").split(",");
  document.documentElement.setAttribute("data-show", show.join(","));
}})();
</script>
<style>
:root{{color-scheme:dark;--bg:#0c0b0a;--fg:#f4efe6;--mut:#b3aa9c;--accent:#e0b15a;--line:#2a2620}}
html.light{{color-scheme:light;--bg:#f6f1e7;--fg:#1c1812;--mut:#5e564b;--accent:#8a5a12;--line:#ddd2c0}}
*{{box-sizing:border-box}}html,body{{margin:0;background:var(--bg);color:var(--fg)}}
body{{font:13px/1.35 ui-sans-serif,system-ui,sans-serif}}
.w{{display:flex;flex-direction:column;gap:8px;padding:12px 14px;border-left:3px solid var(--accent)}}
.n{{color:var(--mut);font-size:12px}}
.v{{color:var(--accent);font:700 clamp(18px,6vw,28px)/1.15 ui-sans-serif,system-ui,sans-serif;font-variant-numeric:tabular-nums;letter-spacing:-.03em;word-break:break-word}}
.r,.s{{color:var(--mut);font-variant-numeric:tabular-nums}}
.stats{{display:grid;gap:8px;margin-top:4px}}
.stat{{padding-top:8px;border-top:1px solid var(--line)}}
.stat .lbl{{display:block;color:var(--mut);font-size:11px;letter-spacing:.08em;text-transform:uppercase}}
.stat .val{{display:block;color:var(--accent);font:700 18px/1.2 ui-sans-serif,system-ui,sans-serif;font-variant-numeric:tabular-nums;margin-top:3px}}
#per-person,#per-household{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums;letter-spacing:0}}
a{{color:var(--accent)}}
html[data-show="total"] .stats{{display:none}}
html:not([data-show*="per-person"]) #stat-per-person{{display:none}}
html:not([data-show*="room"]) #stat-room{{display:none}}
html:not([data-show*="per-household"]) #stat-per-household{{display:none}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
</head>
<body>
<div class="w">
  <div class="n">US national debt · live estimate</div>
  <div class="v" id="v">{esc(official)}</div>
  <div class="r" id="r"></div>
  <div class="s">Official: {esc(official)} as of {esc(date)}</div>
  <div class="stats">
    <div class="stat" id="stat-room">
      <span class="lbl" id="headroom-label">Debt-limit room left</span>
      <span class="val" id="headroom">{esc(headroom)}</span>
      <span class="s">Official: {esc(headroom)}, Daily Treasury Statement, {esc(dts_date)}. The official limit uses debt subject to the limit, not total public debt.</span>
    </div>
    <div class="stat" id="stat-per-household">
      <span class="lbl" id="per-household-label">Per household</span>
      <span class="val" id="per-household">{esc(ph)}</span>
      <span class="s">Official: {esc(ph)}, Treasury {esc(date)} ÷ Census HH-1 {esc(households)} households, 2026</span>
    </div>
    <div class="stat" id="stat-per-person">
      <span class="lbl" id="per-person-label">Per person</span>
      <span class="val" id="per-person">{esc(pp)}</span>
      <span class="s">Official: {esc(pp)}, Treasury {esc(date)} ÷ Census {esc(pop)} residents on {esc(census_date)}</span>
    </div>
  </div>
  <div class="s"><a href="{SITE}/" target="_blank" rel="noopener">US National Debt Ticker</a></div>
</div>
<script type="application/json" id="c">{json.dumps(payload)}</script>
<script src="embed.js?v={ASSET_V}"></script>
</body>
</html>
"""


def embed_payload(snap: dict) -> dict:
    return {
        "base": snap["total_debt_official"],
        "rate": snap["rate_per_second"],
        "t0": snap["t0"],
        "held": snap["held_at_debt_limit"],
        "as_of": snap["treasury_record_date"],
        "official": snap["total_debt_official"],
        "population": snap["census_population_official"],
        "per_person_official": snap["debt_per_person_official"],
        "households": int(load_households()["households"]),
        "headroom": snap["debt_limit_headroom"],
        "dts_date": snap["dts_record_date"],
        "pace_per_day": snap["pace_per_day"],
        "census_date": snap["census_population_date"],
    }


def embed_single(snap: dict, kind: str) -> str:
    official = fmt_usd(snap["total_debt_official"])
    date = fmt_date(snap["treasury_record_date"])
    pp = fmt_usd(snap["debt_per_person_official"])
    headroom = fmt_usd(snap["debt_limit_headroom"])
    dts_date = fmt_date(snap["dts_record_date"])
    pop = f"{snap['census_population_official']:,}"
    census_date = fmt_date(snap["census_population_date"])
    hh = load_households()
    ph = fmt_usd(per_person(D(snap["total_debt_official"]), int(hh["households"])))
    households = f"{int(hh['households']):,}"
    if kind == "total":
        title = "US national debt"
        body = f"""
  <div class="n">US national debt · live estimate</div>
  <div class="v" id="v">{esc(official)}</div>
  <div class="r" id="r"></div>
  <div class="s">Official: {esc(official)} as of {esc(date)}</div>"""
    elif kind == "per-person":
        title = "US debt per person"
        body = f"""
  <div class="n" id="per-person-label">Per person</div>
  <div class="v" id="per-person">{esc(pp)}</div>
  <div class="s">Official: {esc(pp)}, Treasury {esc(date)} ÷ Census {esc(pop)} residents on {esc(census_date)}</div>"""
    elif kind == "debt-limit-room":
        title = "US debt-limit room left"
        body = f"""
  <div class="n" id="headroom-label">Debt-limit room left</div>
  <div class="v" id="headroom">{esc(headroom)}</div>
  <div class="s">Official: {esc(headroom)}, Daily Treasury Statement, {esc(dts_date)}. The official limit uses debt subject to the limit, not total public debt.</div>"""
    elif kind == "per-household":
        title = "US debt per household"
        body = f"""
  <div class="n" id="per-household-label">Per household</div>
  <div class="v" id="per-household">{esc(ph)}</div>
  <div class="s">Official: {esc(ph)}, Treasury {esc(date)} ÷ Census HH-1 {esc(households)} households, 2026</div>"""
    else:
        raise ValueError(kind)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{esc(title)}</title>
<script>if(new URLSearchParams(location.search).get("theme")==="light")document.documentElement.classList.add("light")</script>
<style>
:root{{color-scheme:dark;--bg:#0c0b0a;--fg:#f4efe6;--mut:#b3aa9c;--accent:#e0b15a;--line:#2a2620}}
html.light{{color-scheme:light;--bg:#f6f1e7;--fg:#1c1812;--mut:#5e564b;--accent:#8a5a12;--line:#ddd2c0}}
*{{box-sizing:border-box}}html,body{{margin:0;background:var(--bg);color:var(--fg)}}
body{{font:13px/1.35 ui-sans-serif,system-ui,sans-serif}}
.w{{display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-left:3px solid var(--accent)}}
.n{{color:var(--mut);font-size:12px}}
.v{{color:var(--accent);font:700 clamp(18px,6vw,28px)/1.15 ui-sans-serif,system-ui,sans-serif;font-variant-numeric:tabular-nums;letter-spacing:-.03em;word-break:break-word}}
#per-person,#per-household{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums;letter-spacing:0}}
.r,.s{{color:var(--mut);font-variant-numeric:tabular-nums}}
a{{color:var(--accent)}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
</head>
<body>
<div class="w">{body}
  <div class="s"><a href="{SITE}/" target="_blank" rel="noopener">US National Debt Ticker</a></div>
</div>
<script type="application/json" id="c">{json.dumps(embed_payload(snap))}</script>
<script src="../embed.js?v={ASSET_V}"></script>
</body>
</html>
"""


def retired_added_today() -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Embed options | US National Debt Ticker</title>
</head>
<body>
<p>This embed is no longer available. See the current <a href="{SITE}/embed/">embed options</a>.</p>
</body>
</html>
"""


def widget_js() -> str:
    return f"""(function(){{
  var nodes=document.querySelectorAll('[data-everydebtclock="us"]');
  if(!nodes.length)return;
  nodes.forEach(function(el){{
    var f=document.createElement('iframe');
    f.src='https://everydebtclock.com/embed/us/';
    f.title='US National Debt Ticker';
    f.width='100%'; f.height='{EMBED_HEIGHT}'; f.style.border='0'; f.style.maxWidth='100%'; f.loading='lazy';
    el.appendChild(f);
  }});
}})();
"""


def llms(snap: dict) -> str:
    return f"""# US National Debt Ticker
https://everydebtclock.com/

US national debt clock. Official total {fmt_usd(snap['total_debt_official'])} as of {fmt_date(snap['treasury_record_date'])} (U.S. Treasury, Debt to the Penny). The live ticking figure is an estimate. Per person is {fmt_usd(snap['debt_per_person_official'])}, the official total divided by Census Vintage 2026 ({snap['census_population_official']:,} residents on {fmt_date(snap['census_population_date'])}).

## Data
- /api/daily.json
- /data/us-debt-daily.csv
- /data/us-debt-annual.csv
- /data/validation_log.csv
- /methodology/

Independent site, not affiliated with the U.S. government.
"""


def sitemap(snap: dict) -> str:
    day = snap["treasury_record_date"]
    urls = ["/", "/embed/", "/methodology/", "/about/", "/privacy/", "/terms/", "/contact/"]
    items = "\n".join(
        f"<url><loc>{SITE}{u}</loc><lastmod>{day}</lastmod></url>" for u in urls
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n'


def openapi() -> str:
    return json.dumps(
        {
            "openapi": "3.0.3",
            "info": {
                "title": "US National Debt Ticker US feeds",
                "version": "3.0.0",
                "description": "Static JSON and CSV files. Free. Attribution: US National Debt Ticker, from U.S. Treasury Debt to the Penny.",
            },
            "paths": {
                "/api/daily.json": {"get": {"summary": "Latest official US total, dates, headroom, per person"}},
                "/data/us-debt-daily.csv": {"get": {"summary": "Debt to the Penny history"}},
                "/data/validation_log.csv": {"get": {"summary": "Backtest of the live estimate"}},
            },
        },
        indent=2,
    )


def build(out: str) -> dict:
    with open(SNAPSHOT, encoding="utf-8") as f:
        snap = json.load(f)
    latest = treasury_latest()
    daily = daily_payload(snap, latest)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    shutil.copy(os.path.join(STATIC, "site.css"), os.path.join(out, "site.css"))
    shutil.copy(os.path.join(STATIC, "clock.js"), os.path.join(out, "clock.js"))
    shutil.copy(os.path.join(ROOT, "icon.svg"), os.path.join(out, "icon.svg"))
    # GitHub Pages custom domain. Without this file the production deploy drops everydebtclock.com.
    shutil.copy(os.path.join(ROOT, "CNAME"), os.path.join(out, "CNAME"))
    write(out, "index.html", homepage(snap, daily))
    write(out, "methodology/index.html", methodology(snap))
    write(out, "about/index.html", about())
    write(out, "privacy/index.html", privacy())
    write(out, "terms/index.html", terms())
    write(out, "contact/index.html", contact())
    write(out, "embed/index.html", embed_index(snap))
    os.makedirs(os.path.join(out, "embed", "us"), exist_ok=True)
    write(out, "embed/us/index.html", embed_widget(snap))
    shutil.copy(os.path.join(STATIC, "embed.js"), os.path.join(out, "embed", "us", "embed.js"))
    write(out, "embed/us/widget.js", widget_js())
    for kind in ("total", "debt-limit-room", "per-person", "per-household"):
        write(out, f"embed/us/{kind}/index.html", embed_single(snap, kind))
    write(out, "embed/us/added-today/index.html", retired_added_today())
    os.makedirs(os.path.join(out, "api"), exist_ok=True)
    with open(os.path.join(out, "api", "daily.json"), "w", encoding="utf-8") as f:
        json.dump(daily, f, indent=2)
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    for name in ("us-debt-daily.csv", "us-debt-daily.json", "us-debt-annual.csv", "us-debt-annual.json", "us-debt-by-year.csv"):
        src = os.path.join(ROOT, "data", name)
        if os.path.exists(src):
            text = open(src, encoding="utf-8").read().replace("Every Debt Clock", "US National Debt Ticker")
            with open(os.path.join(out, "data", name), "w", encoding="utf-8") as f:
                f.write(text)
    val_src = os.path.join(ROOT, "data", "us_validation_log.csv")
    if os.path.exists(val_src):
        shutil.copy(val_src, os.path.join(out, "data", "validation_log.csv"))
    write(out, "llms.txt", llms(snap))
    write(out, "sitemap.xml", sitemap(snap))
    if is_preview():
        write(out, "robots.txt", "User-agent: *\nDisallow: /\n")
    else:
        write(
            out,
            "robots.txt",
            "User-agent: *\nAllow: /\nDisallow: /embed/us/\nSitemap: https://everydebtclock.com/sitemap.xml\n",
        )
    write(out, "openapi.json", openapi())
    write(out, "404.html", not_found_page())
    # Guard: preview output must not contain country or state pages.
    for dirpath, dirnames, filenames in os.walk(out):
        for name in dirnames + filenames:
            low = name.lower()
            if low in {"countries", "states", "world"}:
                raise SystemExit(f"preview output contains dropped path {name}")
    print(f"built {out} official {snap['total_debt_official']} as of {snap['treasury_record_date']} stale={daily['stale']}")
    return daily


def not_found_page() -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Not found | US National Debt Ticker</title>
<meta name="description" content="Page not found">
<link rel="canonical" href="https://everydebtclock.com/">
<meta name="robots" content="noindex,nofollow">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/site.css?v={ASSET_V}">
{goatcounter_snippet()}
</head>
<body>
<div class="wrap">
<header class="top">
  <a class="brand" href="/">US National Debt Ticker</a>
  <nav class="top-nav" aria-label="Site">
    <a class="embed-link" href="/embed/">Embed</a>
    <button class="theme" id="theme" type="button" aria-pressed="false">Light mode</button>
  </nav>
</header>
<main class="prose"><h1>Page not found</h1><p>This address is not a page on US National Debt Ticker. The US national debt clock is on the <a href="/">homepage</a>.</p></main>
<footer class="site-foot">
  <a href="/methodology/">Methodology</a> ·
  <a href="/about/">About</a> ·
  <a href="/privacy/">Privacy</a> ·
  <a href="/terms/">Terms</a> ·
  <a href="/contact/">Contact</a><br>
  US National Debt Ticker · Independent site, not affiliated with the U.S. government.
</footer>
</div>
<script src="/clock.js?v={ASSET_V}"></script>
</body>
</html>
"""


def main():
    global MODE
    out = os.path.join(ROOT, "preview-site")
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    if "--mode" in sys.argv:
        MODE = sys.argv[sys.argv.index("--mode") + 1]
    else:
        MODE = os.environ.get("DEBTCLOCK_BUILD_MODE", "preview")
    if MODE not in {"preview", "production"}:
        raise SystemExit("mode must be preview or production")
    build(out)


if __name__ == "__main__":
    main()
