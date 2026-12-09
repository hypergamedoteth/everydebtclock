"""Replace retired sections with noindex refresh stubs.

Kept clocks: /, /states/<slug>/, /countries/<slug>/, /states/, /countries/, /world/,
legal pages, /methodology/, /embed/ clock widgets, /api/.
/wealth/ is left to another change.
"""
import os
import re

import site_redirect as sr

HOME_FOLDERS = (
    "national-debt-by-year",
    "national-debt-per-person",
    "how-much-is-the-national-debt",
    "interest-on-the-national-debt",
    "facts",
    "debt-limit",
    "41-trillion",
    "when-will-debt-hit-41-trillion",
    "press",
    "advertise",
    "national-debt-by-president",
    "reports",
    "data",
    "your-share",
)


def _slug(name):
    s = name.lower().replace(".", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def president_slugs():
    import sys
    root = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(root, "pipeline"))
    import series
    seen = []
    for name, _n, _start, _end in series.TERMS:
        s = _slug(name)
        if s not in seen:
            seen.append(s)
    series._chain_ok()
    return seen


def write_all(R, site):
    home = site.rstrip("/") + "/"
    for folder in HOME_FOLDERS:
        sr.write_redirect(R, folder, home, "/", title="Moved | Every Debt Clock",
                          blurb="This page moved to the US debt clock.")
    sr.write_redirect(R, "your-share.html", home, "/", title="Moved | Every Debt Clock",
                      blurb="This page moved to the US debt clock.")
    for slug in president_slugs():
        sr.write_redirect(R, f"national-debt-by-president/{slug}", home, "/",
                          blurb="This page moved to the US debt clock.")
    pres = os.path.join(R, "national-debt-by-president")
    if os.path.isdir(pres):
        for name in os.listdir(pres):
            if os.path.isdir(os.path.join(pres, name)) and not name.startswith("."):
                sr.write_redirect(R, f"national-debt-by-president/{name}", home, "/",
                                  blurb="This page moved to the US debt clock.")
    for sec in ("states", "countries"):
        base = os.path.join(R, sec)
        if not os.path.isdir(base):
            continue
        for slug in os.listdir(base):
            dy = os.path.join(base, slug, "debt-by-year")
            if not os.path.isdir(dy):
                continue
            target = f"/{sec}/{slug}/"
            sr.write_redirect(R, f"{sec}/{slug}/debt-by-year", site.rstrip("/") + target, target,
                              blurb="This page moved to the debt clock.")
    sr.write_redirect(R, "states/debt-per-person", site.rstrip("/") + "/states/", "/states/",
                      blurb="This page moved to the state debt clocks.")
    reports = os.path.join(R, "reports")
    if os.path.isdir(reports):
        for name in os.listdir(reports):
            if os.path.isdir(os.path.join(reports, name)):
                sr.write_redirect(R, f"reports/{name}", home, "/",
                                  blurb="This page moved to the US debt clock.")
    share = os.path.join(R, "your-share")
    if os.path.isdir(share):
        for dirpath, dirs, _files in os.walk(share):
            dirs[:] = [d for d in dirs if d != "og"]
            rel = os.path.relpath(dirpath, R)
            sr.write_redirect(R, rel, home, "/", blurb="This page moved to the US debt clock.")
    print("retired pages: refresh stubs written")


def write_embed_redirects(R, site):
    """Old countdown and your-share embeds. Clock embeds stay."""
    embed = site.rstrip("/") + "/embed/"
    for folder in ("embed/41-trillion", "embed/your-share"):
        sr.write_redirect(R, folder, embed, "/embed/",
                          title="Moved | Every Debt Clock",
                          blurb="This embed moved to the embed directory.")


def check(R, site):
    home = site.rstrip("/") + "/"
    for folder in HOME_FOLDERS:
        path = os.path.join(R, folder, "index.html")
        text = open(path, encoding="utf-8").read()
        if f'href="{home}"' not in text or "noindex" not in text or 'url=/' not in text:
            raise SystemExit(f"redirect stub missing pieces: {folder}")
    sm = open(os.path.join(R, "sitemap.xml"), encoding="utf-8").read()
    for bit in ("/debt-by-year/", "/national-debt-by-president/", "/national-debt-by-year/",
                "/your-share/", "/reports/", "/facts/", "/data/", "/41-trillion/",
                "/states/debt-per-person/", "/press/", "/advertise/", "/debt-limit/"):
        if f"{site.rstrip('/')}{bit}" in sm or f"{site}{bit.lstrip('/')}" in sm:
            # /data/ as a prefix of nothing else in the sitemap except the hub.
            if bit == "/data/" and "/data/" not in sm.split("<loc>"):
                continue
            if bit == "/data/":
                # A download URL is not the hub. Flag only the hub loc.
                if f"<loc>{site.rstrip('/')}/data/</loc>" in sm:
                    raise SystemExit("sitemap still lists /data/")
                continue
            raise SystemExit(f"sitemap still lists {bit}")
    print("retired redirect check ok")
