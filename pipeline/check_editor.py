#!/usr/bin/env python3
"""The about page keeps a corrections log and does not name an editor.

Wes left the editor blank. The page must not show an Editor heading, and no
built page should mention an editor or the old placeholder.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_EDITOR_WORD = re.compile(r"\beditors?\b", re.I)


def main():
    path = os.path.join(ROOT, "about", "index.html")
    if not os.path.isfile(path):
        raise SystemExit("about page was not built")
    page = open(path, encoding="utf-8").read()
    if "<h2>Editor</h2>" in page or "<h2>editor</h2>" in page.lower():
        raise SystemExit("about page still has an Editor heading")
    if "<h2>Corrections</h2>" not in page:
        raise SystemExit("about page is missing the corrections log")
    if "No correction has been posted here yet." not in page:
        raise SystemExit("about page is missing the corrections log")
    if "Nov 17, 2026" in page:
        raise SystemExit("about page still says Nov 17, 2026")
    if "TODO-EDITOR" in page:
        raise SystemExit("about page still contains an editor placeholder")
    hits = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "cache", "pipeline", "__pycache__", "_site"}]
        for name in files:
            if not name.endswith((".html", ".txt", ".json")):
                continue
            rel = os.path.relpath(os.path.join(root, name), ROOT).replace("\\", "/")
            if rel.startswith("dist/"):
                continue
            text = open(os.path.join(root, name), encoding="utf-8", errors="replace").read()
            if "TODO-EDITOR" in text or _EDITOR_WORD.search(text):
                hits.append(rel)
    if hits:
        raise SystemExit("built page still mentions an editor: " + ", ".join(hits[:12]))
    print("about: corrections log present, no editor")


if __name__ == "__main__":
    main()
