"""Sovereign-fund figures shared by the country and state clocks.

The records live in wealth_src/funds.json. wealth_build.py still renders /wealth/
from this loader. Another change can drop those pages, the nav links, and the
sitemap entries without deleting this module or the JSON file.

Nothing here ticks. The file has a published total and a date, not a per-second
rate. The wealth pages say the same thing.
"""
import html
import json
import os

E = html.escape
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wealth_src", "funds.json")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _date(s):
    try:
        p = s.split("-")
        if len(p) == 3:
            return f"{MONTHS[int(p[1]) - 1]} {int(p[2])}, {p[0]}"
        if len(p) == 2:
            return f"{MONTHS[int(p[1]) - 1]} {p[0]}"
    except Exception:
        pass
    return s


def _check_fx(slug, a):
    if a.get("local") and a.get("fx"):
        want = a["local"]["amount_bn"] * a["fx"]["rate"]
        if abs(want - a["usd_bn"]) > 0.0006 * want:
            raise SystemExit(
                f"wealth: {slug} usd_bn {a['usd_bn']} != {a['local']['amount_bn']} x {a['fx']['rate']} = {want:.3f}"
            )


def _prep_entry(f):
    a = f["assets"]
    f["usd"] = a["usd_bn"] * 1e9
    pop = f.get("pop") or {}
    f["pp"] = (f["usd"] / pop["value"]) if pop.get("value") else None
    _check_fx(f["slug"], a)
    if f.get("display"):
        _check_fx(f["slug"] + " display", f["display"])


def load():
    """Same checks the wealth pages use. Returns (doc, ranked funds)."""
    d = json.load(open(SRC, encoding="utf-8"))
    funds = d["funds"]
    for f in funds:
        _prep_entry(f)
    funds.sort(key=lambda f: -f["assets"]["usd_bn"])
    for i, f in enumerate(funds, 1):
        f["rank"] = i
    comps = d.get("comparisons") or []
    slugs = {f["slug"] for f in funds}
    for f in comps:
        f["comparison"] = True
        _prep_entry(f)
        if f["slug"] in slugs:
            raise SystemExit(f"wealth: comparison slug {f['slug']} collides with a ranked fund")
        if f.get("swf_rank"):
            raise SystemExit(f"wealth: comparison {f['slug']} must not set swf_rank")
        if f.get("pp") is not None:
            raise SystemExit(f"wealth: comparison {f['slug']} must not carry a per-citizen figure")
        slugs.add(f["slug"])
    if [f["rank"] for f in funds] != list(range(1, len(funds) + 1)):
        raise SystemExit("wealth: sovereign ranks are not 1..n")
    d["comparisons"] = comps
    extras = d.get("place_funds") or []
    for f in extras:
        _prep_entry(f)
        if f["slug"] in slugs:
            raise SystemExit(f"wealth: place fund {f['slug']} collides with a ranked fund")
        basis = (f.get("assets") or {}).get("basis")
        if basis not in ("official", "official_converted"):
            raise SystemExit(f"wealth: place fund {f['slug']} needs an official or fund-published basis")
        slugs.add(f["slug"])
    d["place_funds"] = extras
    return d, funds


def _place_indexes(places):
    by_slug = {p["slug"]: p for p in places}
    by_iso = {}
    by_name = {}
    for p in places:
        iso = p.get("iso3")
        if iso and iso not in by_iso:
            by_iso[iso] = p
        by_name.setdefault(p["name"].casefold(), p)
    return by_slug, by_iso, by_name


# Funds whose published total is the fund's own (or an official converter of it).
# Third-party estimates stay off the country page until a fund or official source
# publishes a dated total. Dubai vehicles are shown on the UAE page.
_ISO_PAGES = {
    "ARE": ("mubadala", "investment-corporation-of-dubai"),
    "KAZ": ("samruk-kazyna",),
    "NZL": ("new-zealand-superannuation-fund",),
}
# Dubai Holding's impact report gives a rounded total and no balance-sheet date.
NO_EXACT_DATE = {"dubai-holding"}


def map_funds(places, funds=None):
    """Place slug -> funds that belong on that clock. Also the funds with no clock page.

    place_slug wins. Then the country name. Then iso3, except USA, because that
    code is on state funds (Alaska) and there is no United States country page.
    place_funds (state permanent funds) are included. They are not in the
    sovereign ranking.
    """
    if funds is None:
        d, funds = load()
        funds = list(funds) + list(d.get("place_funds") or [])
    by_slug, by_iso, by_name = _place_indexes(places)
    mapped = {}
    unmapped = []
    for f in funds:
        place = None
        ps = f.get("place_slug")
        if ps and ps in by_slug:
            place = by_slug[ps]
        elif f.get("country") and f["country"].casefold() in by_name:
            place = by_name[f["country"].casefold()]
        elif f.get("iso3") and f["iso3"] != "USA" and f["iso3"] in by_iso:
            place = by_iso[f["iso3"]]
        if place is None:
            unmapped.append(f)
            continue
        mapped.setdefault(place["slug"], []).append(f)
    for slug in mapped:
        mapped[slug].sort(key=lambda f: -f["assets"]["usd_bn"])
    return mapped, unmapped


def for_iso(iso):
    """Dated official or fund-published totals for a country that has no places/*.json clock.

    Estimate-only records (Global SWF and similar) are not returned.
    """
    want = _ISO_PAGES.get(iso or "")
    if not want:
        return []
    d, funds = load()
    by = {f["slug"]: f for f in funds}
    out = []
    for slug in want:
        f = by.get(slug)
        if not f:
            continue
        if (f.get("assets") or {}).get("basis") not in ("official", "official_converted"):
            continue
        out.append(f)
    out.sort(key=lambda f: -f["assets"]["usd_bn"])
    return out


def _usd(n):
    sign = "−" if n < 0 else ""
    a = abs(n)
    if a >= 1e12:
        return sign + f"${a / 1e12:,.2f} trillion"
    if a >= 1e9:
        return sign + f"${a / 1e9:,.2f} billion"
    return sign + f"${a:,.0f}"


def _usd0(n):
    return ("−" if n < 0 else "") + f"${abs(n):,.0f}"


def _dated(s):
    """A month or a day. A bare year, such as '2025', is not a disclosure date."""
    parts = (s or "").split("-")
    if len(parts) < 2 or not all(part.isdigit() for part in parts[:2]):
        return False
    return len(parts[0]) == 4 and 1 <= int(parts[1]) <= 12


def _owner_people(place, fund):
    """Population of the government that owns the fund.

    A fund record whose owner is a different government than the page (Dubai on
    the UAE clock, Queensland on the Australia clock) uses that owner's population.
    Otherwise the page's own population is that government's figure.
    """
    own = fund.get("pop") or {}
    page = place.get("population") or {}
    owner = (fund.get("owner") or fund.get("country") or "").casefold()
    page_name = (place.get("name") or "").casefold()
    if own.get("value") and owner and owner != page_name:
        return own.get("value"), own.get("as_of") or "", own.get("source") or ""
    if page.get("value"):
        return page.get("value"), page.get("as_of") or "", page.get("source_name") or page.get("source") or ""
    if own.get("value"):
        return own.get("value"), own.get("as_of") or "", own.get("source") or ""
    return None, "", ""


def _section_title(funds):
    labels = [f.get("clock_label") for f in funds]
    if labels and all(x == "State endowment fund" for x in labels):
        return "State endowment funds"
    return "Sovereign wealth"


def block(place, funds):
    """HTML for the fund clocks on one state or country page. Empty when there are none."""
    if not funds:
        return ""
    dem = place.get("demonym") or "person"
    cards = []
    for f in funds:
        a = f.get("display") or f["assets"]
        pop, pop_as, pop_src = _owner_people(place, f)
        if not _dated(a.get("as_of")) or not pop:
            print(f"fund tile omitted: {f['slug']} (as of {a.get('as_of') or 'none'}, population {'yes' if pop else 'no'})")
            continue
        shown = a["usd_bn"] * 1e9
        src = a.get("source") or {}
        when = _date(a.get("as_of") or "")
        basis = "Estimate" if a.get("basis") == "estimate" else "Official disclosure"
        kind = f.get("clock_label")
        if a.get("figure"):
            basis = a["figure"]
        link = ""
        if src.get("url"):
            link = f' <a href="{E(src["url"])}" rel="noopener">{E(src.get("name") or "Source")}</a>'
        dated = f" on {_date(pop_as)}" if pop_as and _dated(pop_as) else (f" ({E(pop_as)})" if pop_as else "")
        who = f", {E(pop_src)}" if pop_src else ""
        per = (f'<p class="fundpp"><span class="l">Per {E(dem)}</span> '
               f'<b class="num">{_usd0(shown / pop)}</b>'
               f'<span class="note">This figure ÷ {pop:,.0f}{dated}{who}. Shown beside the debt, not subtracted from it.</span></p>')
        kind_bit = f"{E(kind)} · " if kind else ""
        cards.append(
            f'<article class="fundclock" id="fund-{E(f["slug"])}">'
            f'<h3>{E(f.get("nick") or f["name"])}</h3>'
            f'<p class="fundv num">{_usd(shown)}</p>'
            f'<p class="fundmeta">{kind_bit}{E(basis)} · as of {E(when)}.{link} '
            f'This figure does not tick: the disclosure has no per-second rate.</p>'
            f'{per}</article>'
        )
    if not cards:
        return ""
    return (
        '<section id="funds" class="funds"><div class="sh"><span class="bar" style="background:var(--teal)"></span>'
        f'<h2>{E(_section_title(funds))}</h2><span class="h2n">Latest disclosure · does not tick</span></div>'
        + "".join(cards) + "</section>"
    )


FUND_CSS = """.funds{margin:8px 0 22px}.fundclock{border:1px solid var(--line);border-radius:14px;background:#121925;padding:12px 14px;margin:0 0 10px}
.fundclock h3{margin:0 0 4px;font-size:16px}.fundv{font-size:clamp(22px,6vw,36px);font-weight:750;color:#fff;margin:2px 0 4px;line-height:1.1}
.fundmeta,.fundpp{color:var(--mut);font-size:13px;margin:4px 0}.fundpp .l{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase}
.fundpp b{color:#fff;font-size:clamp(18px,4.8vw,26px);font-weight:700}.fundpp .note{display:block;font-size:12px}
"""
