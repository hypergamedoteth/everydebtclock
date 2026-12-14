#!/usr/bin/env python3
"""The about page names the editor from one config value.

A production deploy sets DEBTCLOCK_SHIP=1 and build.py refuses to publish while
that value is still TODO-EDITOR-NAME / TODO-EDITOR-BIO. This check, used on pull
requests, only confirms the about page is wired to that config.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import site_chrome


def main():
    name, bio = site_chrome.editor_parts()
    path = os.path.join(ROOT, "about", "index.html")
    if not os.path.isfile(path):
        raise SystemExit("about page was not built")
    page = open(path, encoding="utf-8").read()
    if "<h2>Editor</h2>" not in page:
        raise SystemExit("about page is missing the Editor section")
    if "<h2>Corrections</h2>" not in page:
        raise SystemExit("about page is missing the corrections log")
    if name not in page or bio not in page:
        raise SystemExit("about page does not show the EDITOR config value")
    if "Nov 17, 2026" in page:
        raise SystemExit("about page still says Nov 17, 2026")
    if site_chrome.editor_is_placeholder():
        print("editor: placeholder present, deploy will refuse to publish it")
    else:
        if "TODO-EDITOR" in page:
            raise SystemExit("about page still contains an editor placeholder")
        print("editor: named")


if __name__ == "__main__":
    main()
