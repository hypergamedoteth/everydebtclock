#!/usr/bin/env python3
"""Write the inactive dropped-URL plan for switch time. Does not change Cloudflare."""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = {"/", "/embed/", "/methodology/", "/about/", "/contact/", "/privacy/", "/terms/"}


def plan() -> list[dict]:
    text = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    rows = []
    for loc in re.findall(r"<loc>(.*?)</loc>", text):
        path = loc.replace("https://everydebtclock.com", "")
        if path in KEEP:
            continue
        if path.startswith("/countries/") or path == "/countries/" or path == "/world/" or path.startswith("/world/"):
            action, target, reason = "410", None, "Country and world pages have no US national-debt equivalent."
        elif path.startswith("/states/") or path == "/states/":
            action, target, reason = "410", None, "State and local debt is not the US national debt clock."
        else:
            action, target, reason = "410", None, "No true US national-debt equivalent."
        rows.append({"url": loc, "path": path, "action": action, "target": target, "reason": reason, "active": False})
    # True US equivalents that are not in the 239-URL sitemap drop list.
    extras = [
        {
            "url": "https://everydebtclock.com/countries/united-states/",
            "path": "/countries/united-states/",
            "action": "301",
            "target": "https://everydebtclock.com/",
            "reason": "This URL is the US national debt clock.",
            "active": False,
            "in_239": False,
        }
    ]
    return rows, extras


def main():
    rows, extras = plan()
    if len(rows) != 239:
        raise SystemExit(f"expected 239 dropped sitemap URLs, found {len(rows)}")
    out = {
        "active": False,
        "note": "Not active. Apply only after Wes approves the homepage switch and the later URL step. This file does not change Cloudflare.",
        "dropped_sitemap_urls": rows,
        "extra_us_equivalents": extras,
        "counts": {
            "dropped": len(rows),
            "status_410": sum(1 for r in rows if r["action"] == "410"),
            "status_301": sum(1 for r in rows if r["action"] == "301"),
        },
    }
    path = os.path.join(ROOT, "usclock", "dropped-urls.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    md = os.path.join(ROOT, "usclock", "dropped-urls.md")
    lines = [
        "# Dropped URL plan (not active)",
        "",
        "This plan is not live. It does not change Cloudflare, DNS, or GitHub Pages.",
        "Country, world, and state pages are 410 because they are not the US national debt clock.",
        "A 301 is used only where the old URL is the US clock itself.",
        "",
        f"Dropped sitemap URLs: {len(rows)}. All are marked inactive.",
        "",
        "| Path | Action | Target |",
        "|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| `{r['path']}` | {r['action']} | {r['target'] or ''} |")
    lines += ["", "## True US equivalent, not in the 239", "", "| Path | Action | Target |", "|---|---|---|"]
    for r in extras:
        lines.append(f"| `{r['path']}` | {r['action']} | {r['target']} |")
    with open(md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {len(rows)} inactive dropped URLs")


if __name__ == "__main__":
    main()
