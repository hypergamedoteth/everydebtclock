"""Every retired URL ends at a real page in one hop.

Covers /t/hist_* and every loc from the sitemaps of 12, 13 and 19 November 2026
(pipeline/old_sitemap_urls.json, taken from git). A redirect whose target is
another redirect is a chain and fails. The last page must exist and must not
itself refresh.
"""
import json
import os
import re
import sys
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

def candidates(path, root=None):
    root = ROOT if root is None else root
    rel = path.lstrip("/")
    out = []
    if rel == "":
        out.append(os.path.join(root, "index.html"))
    else:
        direct = os.path.join(root, rel)
        out.append(direct)
        if rel.endswith("/"):
            out.append(os.path.join(root, rel, "index.html"))
        else:
            out.append(direct + "/index.html")
            if not rel.endswith(".html"):
                out.append(direct + ".html")
    return out

def locate(path, root=None):
    for cand in candidates(path, root):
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

def follow(path, root=None):
    """Return (hops, final_path). hops is the number of refresh stubs crossed."""
    hops = []
    seen = set()
    current = path
    for _ in range(6):
        if current in seen:
            raise Broken(f"redirect loop at {path} via {' -> '.join(hops + [current])}")
        seen.add(current)
        found = locate(current, root)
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

def site_dir():
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if args:
        return os.path.abspath(args[0])
    staged = os.path.join(ROOT, "_site")
    if os.path.isfile(os.path.join(staged, "index.html")):
        return staged
    return ROOT

def main():
    test_redirect_checks()
    root = site_dir()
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
            hops, _final = follow(path, root)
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
    check_deployed_stubs(root)

def pending_redirects():
    """The HTML refresh URLs that still return 200, and the final page each stub names.

    The brief listed these as 25 new URLs on top of 32. The URLs it named are 24,
    so the file has 56 rules. /index.html is not one of them.
    """
    rules = {
        "/privacy.html": "/privacy/",
        "/privacy": "/privacy/",
        "/t/debt_per_household.html": "/",
        "/t/debt_per_household/": "/",
        "/t/debt_per_household": "/",
        "/t/taxpayers.html": "/t/tax_returns.html",
        "/t/taxpayers": "/t/tax_returns.html",
        "/t/taxpayers/": "/t/tax_returns.html",
        "/t/tax_returns/": "/t/tax_returns.html",
        "/countries/united-states/": "/",
        "/texas/": "/states/texas/",
        "/uk/": "/countries/united-kingdom/",
        "/global-debt-clock/": "/world/",
        "/world-government-debt/": "/world/",
    }
    for year in HIST_YEARS:
        for kind in ("hist_debt_gdp", "hist_def_gdp"):
            rules[f"/t/{kind}_{year}.html"] = "/"
            rules[f"/t/{kind}_{year}/"] = "/"
            rules[f"/t/{kind}_{year}"] = "/"
    return rules

def load_redirect_file(path=None):
    path = path or os.path.join(ROOT, "_redirects")
    if not os.path.isfile(path):
        fail("missing _redirects")
    got = {}
    for lineno, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 3 or parts[2] != "301":
            fail(f"_redirects:{lineno} is not 'from to 301'")
        src, dst, _code = parts
        if src in got:
            fail(f"_redirects repeats {src}")
        got[src] = dst
    return got

def load_edge_redirects(path=None):
    path = path or os.path.join(ROOT, "pipeline", "cloudflare_edge_redirects.json")
    if not os.path.isfile(path):
        fail("missing pipeline/cloudflare_edge_redirects.json")
    data = json.load(open(path, encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        fail("cloudflare edge redirect list is empty")
    return data

def stub_public_url(root, path):
    rel = os.path.relpath(path, root).replace("\\", "/")
    if rel.endswith("/index.html"):
        url = "/" + os.path.dirname(rel) + "/"
        if url == "/./":
            url = "/"
        return url.replace("//", "/")
    return "/" + rel

def urls_that_must_be_covered(stub_url):
    """Every URL that would serve this stub on GitHub Pages.

    A .html stub is also served at the extensionless path. A directory stub is
    served at /foo/ and at /foo/index.html. The slashless /foo is not listed:
    GitHub Pages 301s it to /foo/ when the only file is foo/index.html.
    /index.html stays out even if a caller passes it.
    """
    if stub_url in ("/index.html", "/index", "/"):
        return set()
    need = {stub_url}
    if stub_url.endswith(".html") and not stub_url.endswith("/index.html"):
        need.add(stub_url[:-5])
    if stub_url.endswith("/") and stub_url != "/":
        need.add(stub_url + "index.html")
    return need

def deployed_stubs(root):
    found = {}
    skip = {".git", "cache", "pipeline", "__pycache__", "node_modules", ".wrangler", "_site"}
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")]
        for name in files:
            if not name.endswith(".html"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, encoding="utf-8", errors="replace").read(4000)
            target = refresh_target(text)
            if not target:
                continue
            url = stub_public_url(root, path)
            nxt = site_path(urljoin(base_of(url), target))
            found[url] = nxt
    return found

def graph_problems(rules):
    """Chains and loops. A target that is itself a source is already a second hop."""
    problems = []
    for src, dst in sorted(rules.items()):
        if not dst or dst == src:
            problems.append(f"loop at {src}")
            continue
        if dst not in rules:
            continue
        nxt = rules[dst]
        trail = f"{src} -> {dst} -> {nxt}"
        if nxt == src or nxt in {src, dst}:
            problems.append(f"loop {trail}")
        else:
            problems.append(f"chain {trail}")
    return problems

def is_dynamic(src):
    return "*" in src or re.search(r"(^|/):[A-Za-z]", src) is not None

# Workers static assets and Pages share this _redirects budget.
# https://developers.cloudflare.com/workers/static-assets/redirects/
STATIC_LIMIT = 2000
DYNAMIC_LIMIT = 100

def limit_problems(rules):
    dynamic = [src for src in rules if is_dynamic(src)]
    static_count = len(rules) - len(dynamic)
    problems = []
    if static_count > STATIC_LIMIT:
        problems.append(f"{static_count} static redirects exceeds the {STATIC_LIMIT} limit")
    if len(dynamic) > DYNAMIC_LIMIT:
        problems.append(f"{len(dynamic)} dynamic redirects exceeds the {DYNAMIC_LIMIT} limit")
    if dynamic:
        problems.append(f"dynamic redirects are not served exactly: {dynamic[:4]}")
    return problems

def required_redirects(root):
    """The _redirects map: edge 301s, the 56 still-200 stubs, and each stub alias."""
    problems = []
    rules = {}

    def put(src, dst, why):
        if not src or not dst or not str(src).startswith("/"):
            problems.append(f"{why} bad rule {src} -> {dst}")
            return
        if src in rules and rules[src] != dst:
            problems.append(f"{src} from {why} is {dst}, already {rules[src]}")
            return
        rules[src] = dst

    edge = load_edge_redirects()
    pending = pending_redirects()
    for src, dst in edge.items():
        put(src, dst, "edge")
    for src, dst in pending.items():
        put(src, dst, "pending")
    stubs = deployed_stubs(root)
    for url, target in stubs.items():
        if not target:
            problems.append(f"{url} refreshes off-site")
            continue
        for need in urls_that_must_be_covered(url):
            put(need, target, f"stub {url}")
    if "/index.html" in rules or "/index.html" in edge:
        problems.append("/index.html must stay out of the redirect lists")
    problems.extend(limit_problems(rules))
    problems.extend(graph_problems(rules))
    return rules, problems, stubs, edge

REDIRECT_HEADER = """# Retired URLs. worker/index.js reads this file and answers with the status on
# each line. GitHub Pages does not. One line is `source destination 301`.
# A line starting with # is a comment.
# The sources are the 56 pages that still return 200 on GitHub Pages, the 581
# Cloudflare edge redirects, and /dir/index.html for each directory stub.
# /index.html is not a source.
"""

def write_redirect_file(root=None):
    root = site_dir() if root is None else root
    rules, problems, _stubs, _edge = required_redirects(root)
    if problems:
        for row in problems[:40]:
            print(row)
        fail(f"{len(problems)} problems writing _redirects from {root}")
    lines = [REDIRECT_HEADER.rstrip("\n")]
    for src in sorted(rules):
        lines.append(f"{src} {rules[src]} 301")
    path = os.path.join(ROOT, "_redirects")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"wrote {len(rules)} redirects from {root}")

def check_deployed_stubs(root):
    rules, problems, stubs, edge = required_redirects(root)
    got = load_redirect_file()
    missing = sorted(set(rules) - set(got))
    extra = sorted(set(got) - set(rules))
    if missing or extra:
        problems.append(
            f"_redirects has {len(got)} rules, expected {len(rules)}; missing {missing[:8]} extra {extra[:8]}"
        )
    for src in sorted(set(rules) & set(got)):
        if got[src] != rules[src]:
            problems.append(f"{src} goes to {got[src]}, expected {rules[src]}")
    # debt_per_household must land on the homepage, which publishes no per-household figure.
    home = locate("/", root)
    if home:
        low = open(home, encoding="utf-8", errors="replace").read().lower()
        for needle in ("debt_per_household", "per household", "per-household"):
            if needle in low and any(src.startswith("/t/debt_per_household") for src in got):
                problems.append(f"debt_per_household lands on per-household content ({needle})")
                break
    if problems:
        for row in problems[:40]:
            print(row)
        fail(f"{len(problems)} redirect coverage problems")
    print(f"stub coverage ok: {len(stubs)} deployed stubs, {len(got)} _redirects rules, {len(edge)} edge URLs, 0 chains")

def test_redirect_checks():
    """Chains, loops, and an uncovered extensionless alias fail. A covered stub passes."""
    rules = {"/a": "/b", "/b": "/c"}
    bad = graph_problems(rules)
    if not any(row.startswith("chain") for row in bad):
        fail(f"chain test did not fail: {bad}")
    looped = graph_problems({"/a": "/b", "/b": "/a"})
    if not any("loop" in row for row in looped):
        fail(f"loop test did not fail: {looped}")
    if graph_problems({"/old": "/new"}):
        fail("a single hop should pass")
    need = urls_that_must_be_covered("/privacy.html")
    if need != {"/privacy.html", "/privacy"}:
        fail(f"privacy aliases: {need}")
    if urls_that_must_be_covered("/index.html"):
        fail("/index.html must not be required")
    if urls_that_must_be_covered("/texas/") != {"/texas/", "/texas/index.html"}:
        fail("a directory stub must cover its trailing-slash path and index.html")
    # Exactly 6% is not this module. The hand list must not include /embed/41-trillion/.
    # The edge list does, and the generated file keeps that edge rule.
    if "/embed/41-trillion/" in pending_redirects():
        fail("/embed/41-trillion/ is not part of the hand-listed redirects")
    too_many = {f"/{i}": "/" for i in range(STATIC_LIMIT + 1)}
    if not any("2000" in row for row in limit_problems(too_many)):
        fail("2001 static redirects should exceed the limit")
    if not any("dynamic" in row for row in limit_problems({"/a/*": "/b"})):
        fail("a splat redirect should fail")
    if limit_problems({"/old": "/new"}):
        fail("one static redirect should pass the limit")

if __name__ == "__main__":
    if "--write" in sys.argv:
        write_redirect_file()
    else:
        main()
