#!/usr/bin/env python3
"""Serve _site with `wrangler dev` and compare it to https://everydebtclock.com.

The fixture mode (--fixture) checks the Worker against a tiny site and does not
call the network. The default mode checks every sitemap URL, every _redirects
source, every built file, and the directory variants, against the live status,
Location, content type, and cache header.

A live 200 that this Worker 301s is a pass only when that path is a _redirects
source that is not already on the Cloudflare edge list. Those are the refresh
stubs (and their /index.html aliases) this change turns into real 301s.
Anything else that disagrees is a failure. A built meta-refresh stub that
answers 200 is always a failure.
"""
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import check_redirects as redirects  # noqa: E402

LIVE = "https://everydebtclock.com"
UA = "Mozilla/5.0 (compatible; EveryDebtClockRedirectCheck/1.0; +https://everydebtclock.com/)"
PORT = int(os.environ.get("WORKER_PORT", "8787"))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fail(msg):
    raise SystemExit("check_worker_serve: " + msg)


def norm_ct(value):
    if not value:
        return ""
    parts = [p.strip() for p in value.split(";")]
    media = parts[0].lower()
    params = []
    for part in parts[1:]:
        if "=" in part:
            key, val = part.split("=", 1)
            params.append(f"{key.strip().lower()}={val.strip().lower()}")
        elif part:
            params.append(part.lower())
    params.sort()
    return media if not params else media + "; " + "; ".join(params)


def norm_cc(value):
    if not value:
        return ""
    return ", ".join(part.strip().lower() for part in value.split(",") if part.strip())


def loc_key(location, request_url):
    if not location:
        return ""
    absolute = urllib.parse.urljoin(request_url, location)
    parts = urllib.parse.urlsplit(absolute)
    host = parts.netloc.lower()
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    if host in ("everydebtclock.com", "www.everydebtclock.com", "") or host.startswith("127.0.0.1"):
        return path
    return urllib.parse.urlunsplit((parts.scheme, host, path, "", ""))


def split_query(path):
    base, _, query = path.partition("?")
    return base, query


def expected_location(rule_target, path):
    _, query = split_query(path)
    if query and "?" not in rule_target:
        return rule_target + "?" + query
    return rule_target


class Server:
    def __init__(self, config):
        log_path = "/tmp/wrangler-dev.log"
        self.log = open(log_path, "w", encoding="utf-8")
        env = os.environ.copy()
        env["CI"] = "1"
        env["BROWSER"] = "none"
        self.proc = subprocess.Popen(
            [
                "npx", "wrangler", "dev",
                "--config", config,
                "--port", str(PORT),
                "--ip", "127.0.0.1",
                "--local",
                "--log-level", "error",
                "--show-interactive-dev-session=false",
                "--persist-to", f"/tmp/wrangler-state-{PORT}",
            ],
            cwd=ROOT,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            env=env,
            start_new_session=True,
        )
        self.base = f"http://127.0.0.1:{PORT}"
        self._wait()

    def _wait(self):
        deadline = time.time() + 90
        while time.time() < deadline:
            if self.proc.poll() is not None:
                self.log.flush()
                tail = open(self.log.name, encoding="utf-8", errors="replace").read()[-4000:]
                fail(f"wrangler exited\n{tail}")
            try:
                urllib.request.urlopen(self.base + "/", timeout=2)
                return
            except urllib.error.HTTPError:
                return
            except Exception:
                time.sleep(0.25)
        fail("wrangler did not start")

    def close(self):
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
        self.log.close()


def fetch(url, method="HEAD"):
    last = None
    for attempt in range(4):
        req = urllib.request.Request(url, method=method, headers={
            "User-Agent": UA,
            "Accept-Encoding": "identity",
        })
        try:
            with OPENER.open(req, timeout=30) as resp:
                status, headers, body = resp.status, resp.headers, resp.read() if method == "GET" else b""
        except urllib.error.HTTPError as exc:
            status, headers, body = exc.code, exc.headers, exc.read() if method == "GET" else b""
        except Exception as exc:
            last = exc
            time.sleep(0.4 * (attempt + 1))
            continue
        if status in {429, 500, 502, 503, 504} and attempt < 3:
            time.sleep(0.5 * (attempt + 1))
            last = status
            continue
        return status, headers, body
    fail(f"{method} {url} failed: {last}")


def stage_site():
    if os.path.isfile(os.path.join(ROOT, "_site", "index.html")):
        return
    subprocess.check_call(
        "mkdir -p _site && cp -r index.html 404.html privacy.html privacy terms about contact advertise "
        "favicon.ico favicon-32.png icon-192.png icon.svg manifest.json sw.js CNAME robots.txt llms.txt "
        "openapi.json swagger.json your-share.html .well-known sitemap.xml style.css app.js core.js cross41.js "
        "widget.html apple-touch-icon.png apple-touch-icon-precomposed.png icon-512.png data og t api dist "
        "how-much-is-the-national-debt debt-limit national-debt-per-person your-share national-debt-by-year "
        "41-trillion press national-debt-by-president interest-on-the-national-debt when-will-debt-hit-41-trillion "
        "methodology facts states countries country-series world world-government-debt global-debt-clock texas uk "
        "wealth embed reports _site/",
        cwd=ROOT,
        shell=True,
    )
    key = open(os.path.join(ROOT, "pipeline", "indexnow.key"), encoding="utf-8").read().strip()
    key_file = os.path.join(ROOT, key + ".txt")
    if os.path.isfile(key_file):
        subprocess.check_call(["cp", key_file, os.path.join(ROOT, "_site")])


def sitemap_paths(text):
    out = []
    for loc in re.findall(r"<loc>\s*([^<]+)\s*</loc>", text):
        path = redirects.site_path(loc.strip())
        if path:
            out.append(path)
    return out


def collect_paths(site, rules):
    paths = set(rules)
    sitemap = os.path.join(site, "sitemap.xml")
    if os.path.isfile(sitemap):
        paths.update(sitemap_paths(open(sitemap, encoding="utf-8", errors="replace").read()))
    try:
        status, _, body = fetch(LIVE + "/sitemap.xml", "GET")
        if status == 200:
            paths.update(sitemap_paths(body.decode("utf-8", "replace")))
    except SystemExit:
        raise
    except Exception as exc:
        print(f"live sitemap skipped: {exc}")
    for dirpath, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if name in {"_redirects", "_headers"}:
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), site).replace(os.sep, "/")
            url = "/" + rel
            paths.add(url)
            if name == "index.html":
                folder = "/" + os.path.dirname(rel)
                if folder == "/.":
                    folder = "/"
                if not folder.endswith("/"):
                    folder += "/"
                paths.add(folder)
                if folder != "/":
                    paths.add(folder.rstrip("/"))
                else:
                    paths.add("/index")
            elif name.endswith(".html"):
                paths.add(url[:-5])
    paths.update([
        "/no-such-page-xyz",
        "/missing.css",
        "/missing.json",
        "/missing.js",
        "/missing.csv",
        "/widget.html/",
        "/t/does-not-exist.html",
    ])
    return sorted(paths)


def rule_headers_ok(local_ct, local_cc):
    return norm_ct(local_ct) == norm_ct("text/html; charset=UTF-8") and norm_cc(local_cc) == ""


def compare_one(path, rules, edge, local_base):
    base, _query = split_query(path)
    live_status, live_headers, _live_body = fetch(LIVE + path)
    local_status, local_headers, _local_body = fetch(local_base + path)
    live_loc = loc_key(live_headers.get("Location"), LIVE + path)
    local_loc = loc_key(local_headers.get("Location"), local_base + path)
    live_ct = norm_ct(live_headers.get("Content-Type"))
    local_ct = norm_ct(local_headers.get("Content-Type"))
    live_cc = norm_cc(live_headers.get("Cache-Control"))
    local_cc = norm_cc(local_headers.get("Cache-Control"))
    rule = rules.get(base)
    if rule and base not in edge and live_status == 200:
        want = expected_location(rule, path)
        problems = []
        if local_status != 301:
            problems.append(f"status {local_status}, expected 301")
        if local_loc != want:
            problems.append(f"location {local_loc}, expected {want}")
        if not rule_headers_ok(local_headers.get("Content-Type"), local_headers.get("Cache-Control")):
            problems.append(f"redirect headers ct={local_ct!r} cc={local_cc!r}")
        if problems:
            return "mismatch", path, "; ".join(problems)
        return "fixed", path, ""
    problems = []
    if live_status != local_status:
        problems.append(f"status live {live_status} local {local_status}")
    if live_loc != local_loc:
        problems.append(f"location live {live_loc or '-'} local {local_loc or '-'}")
    if live_ct != local_ct:
        problems.append(f"type live {live_ct or '-'} local {local_ct or '-'}")
    if live_cc != local_cc:
        problems.append(f"cache live {live_cc or '-'} local {local_cc or '-'}")
    if problems:
        return "mismatch", path, "; ".join(problems)
    return "match", path, ""


def check_stubs(asset_root, local_base):
    stubs = redirects.deployed_stubs(asset_root)
    problems = []
    checked = 0
    for url, target in sorted(stubs.items()):
        for alias in sorted(redirects.urls_that_must_be_covered(url)):
            checked += 1
            status, headers, _body = fetch(local_base + alias)
            loc = loc_key(headers.get("Location"), local_base + alias)
            if status == 200:
                problems.append(f"{alias} serves a meta-refresh stub as 200")
            elif status != 301 or loc != target:
                problems.append(f"{alias} is {status} {loc or '-'}, expected 301 {target}")
    return stubs, checked, problems


def run_fixture():
    server = Server("wrangler.fixture.jsonc")
    try:
        base = server.base
        checks = [
            ("GET", "/", 200, "", "text/html; charset=utf-8", "max-age=600", b"HOME"),
            ("GET", "/index.html", 200, "", "text/html; charset=utf-8", "max-age=600", b"HOME"),
            ("GET", "/index", 200, "", "text/html; charset=utf-8", "max-age=600", b"HOME"),
            ("HEAD", "/states/texas", 301, "/states/texas/", "text/html", "max-age=600", None),
            ("HEAD", "/states/texas?x=1", 301, "/states/texas/?x=1", "text/html", "max-age=600", None),
            ("GET", "/states/texas/", 200, "", "text/html; charset=utf-8", "max-age=600", b"TEXAS"),
            ("GET", "/states/texas/index.html", 200, "", "text/html; charset=utf-8", "max-age=600", b"TEXAS"),
            ("GET", "/t/debt_total.html", 200, "", "text/html; charset=utf-8", "max-age=600", b"TICKER"),
            ("GET", "/t/debt_total", 200, "", "text/html; charset=utf-8", "max-age=600", b"TICKER"),
            ("GET", "/t/debt_total/", 404, "", "text/html; charset=utf-8", "", b"NOTFOUND"),
            ("GET", "/widget.html", 200, "", "text/html; charset=utf-8", "max-age=600", b"WIDGET"),
            ("GET", "/widget", 200, "", "text/html; charset=utf-8", "max-age=600", b"WIDGET"),
            ("HEAD", "/widget.html/", 404, "", "text/html; charset=utf-8", "", None),
            ("GET", "/no-such", 404, "", "text/html; charset=utf-8", "", b"NOTFOUND"),
            ("HEAD", "/missing.js", 404, "", "text/html; charset=utf-8", "max-age=14400", None),
            ("HEAD", "/missing.json", 404, "", "text/html; charset=utf-8", "", None),
            ("HEAD", "/style.css", 200, "", "text/css; charset=utf-8", "max-age=14400", None),
            ("HEAD", "/app.js", 200, "", "application/javascript; charset=utf-8", "max-age=14400", None),
            ("HEAD", "/robots.txt", 200, "", "text/plain; charset=utf-8", "max-age=14400", None),
            ("HEAD", "/llms.txt", 200, "", "text/plain; charset=utf-8", "max-age=600", None),
            ("HEAD", "/favicon.ico", 200, "", "image/vnd.microsoft.icon", "max-age=14400", None),
            ("HEAD", "/icon.svg", 200, "", "image/svg+xml", "max-age=14400", None),
            ("HEAD", "/data/us-debt-daily.csv", 200, "", "text/csv; charset=utf-8", "max-age=14400", None),
            ("HEAD", "/CNAME", 200, "", "application/octet-stream", "max-age=600", None),
            ("HEAD", "/manifest.json", 200, "", "application/json; charset=utf-8", "max-age=600", None),
            ("HEAD", "/404.html", 200, "", "text/html; charset=utf-8", "max-age=600", None),
            ("HEAD", "/privacy.html", 301, "/privacy/", "text/html; charset=UTF-8", "", None),
            ("HEAD", "/privacy.html?y=2", 301, "/privacy/?y=2", "text/html; charset=UTF-8", "", None),
            ("GET", "/privacy/", 200, "", "text/html; charset=utf-8", "max-age=600", b"PRIVACYREAL"),
            ("HEAD", "/advertise", 301, "/", "text/html; charset=UTF-8", "", None),
            ("HEAD", "/advertise?x=1", 301, "/?x=1", "text/html; charset=UTF-8", "", None),
            ("HEAD", "/texas/", 301, "/states/texas/", "text/html; charset=UTF-8", "", None),
        ]
        problems = []
        for method, path, status, loc, ct, cc, body in checks:
            got_status, headers, got_body = fetch(base + path, method)
            got_loc = loc_key(headers.get("Location"), base + path)
            if got_status != status or got_loc != loc or norm_ct(headers.get("Content-Type")) != norm_ct(ct) or norm_cc(headers.get("Cache-Control")) != norm_cc(cc):
                problems.append(
                    f"{method} {path}: got {got_status} {got_loc or '-'} {norm_ct(headers.get('Content-Type'))!r} {norm_cc(headers.get('Cache-Control'))!r}"
                    f" expected {status} {loc or '-'} {norm_ct(ct)!r} {norm_cc(cc)!r}"
                )
            if body is not None and body not in got_body:
                problems.append(f"{method} {path}: body missing {body!r}")
        _stubs, checked, stub_problems = check_stubs(os.path.join(ROOT, "pipeline", "fixtures", "site"), base)
        problems.extend(stub_problems)
        if problems:
            for row in problems:
                print(row)
            fail(f"{len(problems)} fixture failures")
        print(f"fixture ok: {len(checks)} requests, {checked} stub urls, 0 reachable as 200")
    finally:
        server.close()


def run_live():
    stage_site()
    site = os.path.join(ROOT, "_site")
    if not os.path.isfile(os.path.join(site, "index.html")):
        fail("missing _site/index.html")
    rules = redirects.load_redirect_file()
    edge = redirects.load_edge_redirects()
    paths = collect_paths(site, rules)
    queries = ["/states/texas?x=1", "/advertise?x=1", "/privacy.html?x=1", "/embed?x=1"]
    paths = sorted(set(paths).union(queries))
    print(f"comparing {len(paths)} paths")
    server = Server("wrangler.jsonc")
    try:
        counts = {"match": 0, "fixed": 0, "mismatch": 0}
        mismatches = []
        fixed_paths = []
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(compare_one, path, rules, edge, server.base) for path in paths]
            done = 0
            for fut in as_completed(futures):
                kind, path, detail = fut.result()
                counts[kind] += 1
                if kind == "mismatch":
                    mismatches.append(f"{path}: {detail}")
                elif kind == "fixed":
                    fixed_paths.append(path.split("?", 1)[0])
                done += 1
                if done % 250 == 0:
                    print(f"  {done}/{len(paths)}")
        pending = set(redirects.pending_redirects())
        fixed_unique = sorted(set(fixed_paths))
        fixed_pending = [path for path in fixed_unique if path in pending]
        fixed_index = [path for path in fixed_unique if path.endswith("/index.html")]
        print(
            f"fixed detail: {len(fixed_pending)} of the 56 still-200 sources, "
            f"{len(fixed_index)} /index.html aliases, "
            f"{len(fixed_unique) - len(fixed_pending) - len(fixed_index)} other"
        )
        stubs, stub_urls, stub_problems = check_stubs(site, server.base)
        print(
            f"paths checked: {len(paths)}; matches: {counts['match']}; "
            f"fixed stubs: {counts['fixed']}; mismatches: {counts['mismatch']}"
        )
        print(f"meta-refresh stubs: {len(stubs)}; stub urls checked: {stub_urls}; stub failures: {len(stub_problems)}")
        if mismatches or stub_problems:
            for row in mismatches[:40]:
                print(row)
            if len(mismatches) > 40:
                print(f"... {len(mismatches) - 40} more mismatches")
            for row in stub_problems[:20]:
                print(row)
            fail(f"{len(mismatches)} mismatches, {len(stub_problems)} stub failures")
    finally:
        server.close()


def main():
    if "--fixture" in sys.argv:
        run_fixture()
    else:
        run_live()


if __name__ == "__main__":
    main()
