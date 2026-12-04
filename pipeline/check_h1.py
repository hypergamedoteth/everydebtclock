#!/usr/bin/env python3
"""Each sitemap page has exactly one keyword H1, and lastmod is not before first publish.

Raw /data/ downloads are not indexable URLs. The /data/ hub page is.
"""
import os
import re
import sys
from html import unescape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import freshness

H1_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.S | re.I)
LOC_RE = re.compile(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>")
TAG_RE = re.compile(r"<[^>]+>")
RAW_EXT = (".csv", ".json", ".png", ".svg")


def _text(inner):
    text = TAG_RE.sub(" ", inner)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def phrase(path):
    """Substring the single H1 must contain. None means any non-dated heading."""
    if path == "/":
        return "US Debt Clock"
    if path == "/world/":
        return "World Debt Clock"
    if path == "/states/":
        return "State Debt Clock"
    if path == "/countries/":
        return "Debt Clock"
    if path == "/states/debt-per-person/":
        return "Debt Per Person"
    if re.fullmatch(r"/states/[^/]+/debt-by-year/", path):
        return "Debt by Year"
    if re.fullmatch(r"/states/[^/]+/", path):
        return "Debt Clock"
    if re.fullmatch(r"/countries/[^/]+/debt-by-year/", path):
        return "Debt by Year"
    if re.fullmatch(r"/countries/[^/]+/", path):
        return "National Debt Clock"
    if path == "/national-debt-by-year/":
        return "National Debt by Year"
    if path == "/how-much-is-the-national-debt/":
        return "National Debt"
    if path == "/debt-limit/":
        return "Debt Limit"
    if path == "/national-debt-per-person/":
        return "National Debt Per Person"
    if path == "/facts/":
        return "Debt Facts"
    if path == "/your-share/":
        return "Your Share"
    if path == "/41-trillion/":
        return "When Will the US Debt Hit"
    if path == "/press/":
        return "Press"
    if path == "/national-debt-by-president/":
        return "National Debt by President"
    if path.startswith("/national-debt-by-president/"):
        return "National Debt Under"
    if path == "/interest-on-the-national-debt/":
        return "Interest on the National Debt"
    if path == "/methodology/":
        return "Methodology"
    if path == "/embed/":
        return "debt clock"
    if path == "/data/":
        return "Debt Data"
    if path == "/wealth/":
        return "Sovereign Wealth"
    if path.startswith("/wealth/"):
        return None
    if path == "/reports/" or path.startswith("/reports/"):
        return "National Debt"
    if path == "/about/":
        return "Debt Clock"
    if path == "/advertise/":
        return "Advertise"
    if path == "/contact/":
        return "Contact"
    if path == "/privacy/":
        return "Privacy"
    if path == "/terms/":
        return "Terms"
    return "UNMAPPED"


def _file(path):
    if path == "/":
        return os.path.join(ROOT, "index.html")
    rel = path.strip("/")
    if rel.endswith(".html"):
        return os.path.join(ROOT, rel)
    return os.path.join(ROOT, rel, "index.html")


def check(root=None):
    global ROOT
    if root:
        ROOT = root
    sm_path = os.path.join(ROOT, "sitemap.xml")
    text = open(sm_path, encoding="utf-8").read()
    rows = LOC_RE.findall(text)
    if not rows:
        raise SystemExit("h1 check: sitemap has no URLs")
    bad = []
    site = ""
    for loc, lastmod in rows:
        if "://" in loc:
            site = loc.split("://", 1)[0] + "://" + loc.split("://", 1)[1].split("/", 1)[0]
            path = "/" + loc.split("://", 1)[1].split("/", 1)[1]
        else:
            path = loc if loc.startswith("/") else "/" + loc
        low = path.lower()
        if low.endswith(RAW_EXT) or "/data/charts/" in low:
            bad.append(f"{path}: raw data file is in the sitemap")
            continue
        pub = freshness.first_publish(path)
        if freshness._newer(pub, lastmod):
            bad.append(f"{path}: lastmod {lastmod} is earlier than first publish {pub}")
        page_path = _file(path)
        if not os.path.exists(page_path):
            bad.append(f"{path}: no HTML file")
            continue
        page = open(page_path, encoding="utf-8", errors="replace").read()
        if 'name="robots" content="noindex"' in page or "content='noindex'" in page:
            bad.append(f"{path}: indexable sitemap URL is noindex")
        h1s = H1_RE.findall(page)
        if len(h1s) != 1:
            bad.append(f"{path}: {len(h1s)} H1 elements")
            continue
        heading = _text(h1s[0])
        if re.match(r"(?i)(as of|official:)\b", heading):
            bad.append(f"{path}: H1 is a dated sentence: {heading[:120]}")
            continue
        need = phrase(path)
        if need == "UNMAPPED":
            bad.append(f"{path}: no keyword phrase is defined for this URL")
        elif need and need.lower() not in heading.lower():
            bad.append(f"{path}: H1 {heading!r} does not contain {need!r}")
    if bad:
        raise SystemExit("keyword H1 check failed:\n" + "\n".join(bad[:40]))
    print(f"h1 check ok: {len(rows)} indexable pages, one keyword H1 each")


if __name__ == "__main__":
    check()
