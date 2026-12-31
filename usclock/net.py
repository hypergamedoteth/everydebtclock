"""HTTP helpers. Treasury and Census are fetched with a normal browser User-Agent."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"


def get_bytes(url: str, tries: int = 4, timeout: int = 60, headers: dict | None = None) -> bytes:
    last = None
    h = {"User-Agent": UA, "Accept": "application/json,text/csv,*/*"}
    if headers:
        h.update(headers)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def get_json(url: str, **kwargs) -> dict:
    return json.loads(get_bytes(url, **kwargs).decode("utf-8"))


def fiscal(endpoint: str, full: bool = False, **params) -> list[dict]:
    q = urllib.parse.urlencode(params, safe=":,()")
    payload = get_json(f"{FD}/{endpoint}?{q}")
    data = list(payload["data"])
    if full:
        pages = int(payload["meta"]["total-pages"])
        for pg in range(2, pages + 1):
            data += get_json(f"{FD}/{endpoint}?{q}&page%5Bnumber%5D={pg}")["data"]
    return data
