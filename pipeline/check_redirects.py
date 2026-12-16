"""Every retired URL ends at a real page in one hop.

Covers /t/hist_* and every loc from the sitemaps of 12, 13 and 19 November 2026
(pipeline/old_sitemap_urls.json, taken from git). A redirect whose target is
another redirect is a chain and fails. The last page must exist and must not
itself refresh.
"""
import json
import os
import re
from urllib.parse import urljoin, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://everydebtclock.com"
HIST_YEARS = (1960, 1980, 1990, 2000, 2010, 2020, 2025)
REFRESH = re.compile(r"""http-equiv=["']refresh["'][^>]*content=["'][^"']*url=([^"'\s>]+)""", re.I)
REFRESH_REV = re.compile(r"""content=["'][^"']*url=([^"'\s>]+)["'][^>]*http-equiv=["']refresh["']""", re.I)

def fail(msg):
    raise SystemExit("check_redirects: " + msg)

def site_path(loc):
    loc = loc.strip()
    if loc.startswith(SITE):
        path = loc[len(SITE):] or "/"
    elif loc.startswith("http"):
        parsed = urlparse(loc)
        if parsed.netloc not in ("everydebtclock.com", "www.everydebtclock.com"):
            return None
        path = parsed.path or "/"
    else:
        path = loc if loc.startswith("/") else "/" + loc
    path = path.split("#", 1)[0].split("?", 1)[0]
    return path or "/"

def candidates(path):
    rel = path.lstrip("/")
    out = []
    if rel == "":
        out.append(os.path.join(ROOT, "index.html"))
    else:
        direct = os.path.join(ROOT, rel)
        out.append(direct)
        if rel.endswith("/"):
            out.append(os.path.join(ROOT, rel, "index.html"))
        else:
            out.append(direct + "/index.html")
            if not rel.endswith(".html"):
                out.append(direct + ".html")
    return out

def locate(path):
    for cand in candidates(path):
        if os.path.isfile(cand):
            return cand
    return None

def refresh_target(text):
    m = REFRESH.search(text) or REFRESH_REV.search(text)
    if not m:
        return None
    return m.group(1).replace("&amp;", "&")

def base_of(path):
    if path.endswith("/"):
        return SITE + path
    parent = path.rsplit("/", 1)[0]
    return SITE + parent + "/"

class Broken(Exception):
    pass

def follow(path):
    """Return (hops, final_path). hops is the number of refresh stubs crossed."""
    hops = []
    seen = set()
    current = path
    for _ in range(6):
        if current in seen:
            raise Broken(f"redirect loop at {path} via {' -> '.join(hops + [current])}")
        seen.add(current)
        found = locate(current)
        if not found:
            trail = " -> ".join(hops + [current])
            raise Broken(f"{path} does not resolve ({trail})")
        text = open(found, encoding="utf-8", errors="replace").read()
        target = refresh_target(text) if found.endswith((".html", ".htm")) else None
        if not target:
            if len(hops) > 1:
                raise Broken(f"redirect chain: {' -> '.join(hops)} -> {current}")
            return len(hops), current
        nxt = site_path(urljoin(base_of(current), target))
        if nxt is None:
            raise Broken(f"{current} refreshes off-site to {target}")
        hops.append(current)
        current = nxt
    raise Broken(f"too many redirects from {path}")

def main():
    spec = json.load(open(os.path.join(ROOT, "pipeline", "old_sitemap_urls.json"), encoding="utf-8"))
    paths = []
    for day, row in spec["sitemaps"].items():
        got = [site_path(p) for p in row["paths"]]
        got = [p for p in got if p]
        print(f"sitemap {day} ({row['commit']}): {len(got)} urls")
        paths.extend(got)
    for year in HIST_YEARS:
        for kind in ("hist_debt_gdp", "hist_def_gdp"):
            paths.append(f"/t/{kind}_{year}.html")
            paths.append(f"/t/{kind}_{year}/")
    # The three hubs this change keeps as stubs, even if an old sitemap missed one.
    paths.extend(["/press/", "/advertise/", "/data/"])
    unique = []
    seen = set()
    for p in paths:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    chains = direct = live = 0
    problems = []
    for path in unique:
        try:
            hops, _final = follow(path)
        except Broken as exc:
            problems.append(str(exc))
            continue
        if hops == 0:
            live += 1
        elif hops == 1:
            direct += 1
        else:
            chains += 1
    if problems or chains:
        for row in problems[:40]:
            print(row)
        if len(problems) > 40:
            print(f"... {len(problems) - 40} more")
        fail(f"{len(problems)} unresolved, {chains} chains")
    print(f"redirects ok: {len(unique)} urls, {live} already live, {direct} one-hop, 0 chains")
    check_edge_redirects()

def edge_rules():
    """Legacy URLs that still returned HTTP 200 HTML refresh stubs on 2026-12-16.

    The other retired URLs already 301 at the Cloudflare edge. These are the ones
    that still reached GitHub Pages. Each rule is a single 301 to a real page.
    """
    rules = {
        "/privacy.html": "/privacy/",
        "/t/debt_per_household.html": "/",
        "/t/debt_per_household/": "/",
        "/t/taxpayers.html": "/t/tax_returns.html",
    }
    for year in HIST_YEARS:
        for kind in ("hist_debt_gdp", "hist_def_gdp"):
            rules[f"/t/{kind}_{year}.html"] = "/"
            rules[f"/t/{kind}_{year}/"] = "/"
    return rules

def load_redirect_file():
    path = os.path.join(ROOT, "_redirects")
    if not os.path.isfile(path):
        fail("missing _redirects")
        return {}
    got = {}
    for lineno, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 3 or parts[2] != "301":
            fail(f"_redirects:{lineno} is not 'from to 301'")
            continue
        src, dst, _code = parts
        if src in got:
            fail(f"_redirects repeats {src}")
        got[src] = dst
    return got

def page_text(path):
    found = locate(path)
    if not found:
        raise Broken(f"{path} is not a file")
    text = open(found, encoding="utf-8", errors="replace").read()
    if refresh_target(text):
        raise Broken(f"{path} is still a refresh stub")
    return text

def check_edge_redirects():
    want = edge_rules()
    got = load_redirect_file()
    missing = sorted(set(want) - set(got))
    extra = sorted(set(got) - set(want))
    if missing or extra:
        fail(f"_redirects mismatch: missing {missing[:8]} extra {extra[:8]}")
    problems = []
    for src, dst in sorted(want.items()):
        if got.get(src) != dst:
            problems.append(f"{src} goes to {got.get(src)}, expected {dst}")
            continue
        try:
            text = page_text(dst)
        except Broken as exc:
            problems.append(f"{src} -> {dst}: {exc}")
            continue
        if src.startswith("/t/debt_per_household"):
            if dst != "/":
                problems.append(f"{src} does not land on /")
            low = text.lower()
            for needle in ("debt_per_household", "per household", "per-household"):
                if needle in low:
                    problems.append(f"{src} lands on per-household content ({needle})")
    if problems:
        for row in problems[:40]:
            print(row)
        fail(f"{len(problems)} _redirects problems")
    print(f"edge redirects ok: {len(want)} rules, each one hop to a real page")

if __name__ == "__main__":
    main()
