"""Noindex HTML refresh stubs. GitHub Pages cannot send an HTTP 301.

Same shape as the aliases already on the site: canonical, noindex, meta refresh,
and location.replace. These files are not sitemap URLs.
"""
import os

import html as _html

E = _html.escape


def write_redirect(root, rel_dir, canonical, refresh, title="Moved | Every Debt Clock", blurb="This page moved."):
    """Write index.html (or a .html file when rel_dir ends in .html)."""
    rel_dir = rel_dir.strip("/")
    if rel_dir.endswith(".html"):
        path = os.path.join(root, rel_dir)
        os.makedirs(os.path.dirname(path), exist_ok=True)
    else:
        path = os.path.join(root, rel_dir, "index.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<link rel="canonical" href="{E(canonical)}"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={E(refresh)}">
<script>location.replace("{E(refresh)}")</script></head>
<body><p>{E(blurb)} <a href="{E(refresh)}">{E(refresh)}</a>.</p></body></html>
"""
    open(path, "w", encoding="utf-8").write(page)
    return path


def is_redirect(path):
    if not os.path.isfile(path):
        return False
    text = open(path, encoding="utf-8", errors="replace").read()
    return 'http-equiv="refresh"' in text and "noindex" in text and "location.replace" in text
