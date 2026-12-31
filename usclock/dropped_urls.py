#!/usr/bin/env python3
"""Write the inactive dropped-URL plan for switch time. Does not change Cloudflare."""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = {"/", "/embed/", "/methodology/", "/about/", "/contact/", "/privacy/", "/terms/"}
HOME = "https://everydebtclock.com/"


def classify(path: str) -> str:
    if path.startswith("/countries/") or path == "/countries/" or path == "/world/" or path.startswith("/world/"):
        return "country_or_world"
    if path.startswith("/states/") or path == "/states/":
        return "state"
    return "other"


def row_for(loc: str, path: str, variant: str) -> dict:
    kind = classify(path)
    if variant == "states_301" and kind == "state":
        return {
            "url": loc,
            "path": path,
            "action": "301",
            "target": HOME,
            "reason": "State page redirects to the US national debt clock.",
            "active": False,
        }
    if kind == "country_or_world":
        reason = "Country and world pages have no US national-debt equivalent."
    elif kind == "state":
        reason = "State and local debt is not the US national debt clock."
    else:
        reason = "No true US national-debt equivalent."
    return {
        "url": loc,
        "path": path,
        "action": "410",
        "target": None,
        "reason": reason,
        "active": False,
    }


def sitemap_paths() -> list[tuple[str, str]]:
    text = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    rows = []
    for loc in re.findall(r"<loc>(.*?)</loc>", text):
        path = loc.replace("https://everydebtclock.com", "")
        if path in KEEP:
            continue
        rows.append((loc, path))
    return rows


def extras() -> list[dict]:
    return [
        {
            "url": "https://everydebtclock.com/countries/united-states/",
            "path": "/countries/united-states/",
            "action": "301",
            "target": HOME,
            "reason": "This URL is the US national debt clock.",
            "active": False,
            "in_239": False,
        }
    ]


def variant_rows(variant: str) -> list[dict]:
    return [row_for(loc, path, variant) for loc, path in sitemap_paths()]


def counts(rows: list[dict]) -> dict:
    return {
        "dropped": len(rows),
        "status_410": sum(1 for r in rows if r["action"] == "410"),
        "status_301": sum(1 for r in rows if r["action"] == "301"),
        "states": sum(1 for r in rows if r["path"].startswith("/states")),
    }


def plan() -> tuple[list[dict], list[dict], dict]:
    all_410 = variant_rows("all_410")
    states_301 = variant_rows("states_301")
    variants = {
        "all_410": {
            "label": "410 every dropped sitemap URL",
            "dropped_sitemap_urls": all_410,
            "counts": counts(all_410),
        },
        "states_301": {
            "label": "301 the 52 state pages to /, 410 country and world pages",
            "dropped_sitemap_urls": states_301,
            "counts": counts(states_301),
        },
    }
    return all_410, extras(), variants


def main():
    rows, extra, variants = plan()
    if len(rows) != 239:
        raise SystemExit(f"expected 239 dropped sitemap URLs, found {len(rows)}")
    state_rows = [r for r in variants["states_301"]["dropped_sitemap_urls"] if r["path"].startswith("/states")]
    if len(state_rows) != 52:
        raise SystemExit(f"expected 52 state URLs, found {len(state_rows)}")
    if any(r["action"] != "301" or r["target"] != HOME for r in state_rows):
        raise SystemExit("state variant must 301 every state page to /")
    country = [
        r for r in variants["states_301"]["dropped_sitemap_urls"]
        if classify(r["path"]) == "country_or_world"
    ]
    if not country or any(r["action"] != "410" for r in country):
        raise SystemExit("state variant must keep 410 for country and world pages")
    out = {
        "active": False,
        "note": "Not active. Wes chooses a variant at switch time. This file does not change Cloudflare.",
        "chosen_variant": None,
        "variants": variants,
        "dropped_sitemap_urls": rows,
        "extra_us_equivalents": extra,
        "counts": counts(rows),
    }
    path = os.path.join(ROOT, "usclock", "dropped-urls.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    md = os.path.join(ROOT, "usclock", "dropped-urls.md")
    lines = [
        "# Dropped URL plan (not active)",
        "",
        "This plan is not live. It does not change Cloudflare, DNS, or GitHub Pages.",
        "Wes chooses one variant at switch time. Nothing here is applied by this repository.",
        "",
        "## Variant A: 410 every dropped URL",
        "",
        "All 239 dropped sitemap URLs return 410. Country, world, and state pages are gone.",
        "",
        "## Variant B: state pages 301 to /",
        "",
        "The 52 US state pages 301 to `https://everydebtclock.com/`. Country and world pages stay 410.",
        "",
        "A 301 is also listed for `/countries/united-states/`, which is the US clock itself. That URL is not one of the 239 sitemap drops.",
        "",
        f"Dropped sitemap URLs: {len(rows)}. All are marked inactive.",
        "",
        "### Variant A",
        "",
        "| Path | Action | Target |",
        "|---|---|---|",
    ]
    for r in variants["all_410"]["dropped_sitemap_urls"]:
        lines.append(f"| `{r['path']}` | {r['action']} | {r['target'] or ''} |")
    lines += ["", "### Variant B", "", "| Path | Action | Target |", "|---|---|---|"]
    for r in variants["states_301"]["dropped_sitemap_urls"]:
        lines.append(f"| `{r['path']}` | {r['action']} | {r['target'] or ''} |")
    lines += ["", "## True US equivalent, not in the 239", "", "| Path | Action | Target |", "|---|---|---|"]
    for r in extra:
        lines.append(f"| `{r['path']}` | {r['action']} | {r['target']} |")
    with open(md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {len(rows)} inactive dropped URLs in two variants")


if __name__ == "__main__":
    main()
