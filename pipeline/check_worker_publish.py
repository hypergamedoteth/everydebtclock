#!/usr/bin/env python3
"""The refresh may publish the Worker, and must not attach a public hostname.

`wrangler deploy` with this config uploads a version and sends the Worker's
own traffic to it. Wrangler 4.175.0 calls the routes API only when the route
list is non-empty, and it enables workers.dev by default when no routes are
set. The config therefore has to say workers_dev false and preview_urls false,
and it must not contain route or routes. The refresh workflow passes neither
--route nor --domain.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "wrangler.jsonc")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "refresh.yml")
DEPLOY = (
    'npx wrangler deploy --config wrangler.jsonc '
    '--message "refresh ${GITHUB_SHA} (no route)"'
)


def fail(msg):
    raise SystemExit("check_worker_publish: " + msg)


def parse_jsonc(text):
    """Drop // comments that sit outside strings. The repo config has no trailing commas."""
    kept = []
    for line in text.splitlines():
        out = []
        in_str = False
        esc = False
        i = 0
        while i < len(line):
            c = line[i]
            if in_str:
                out.append(c)
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
                out.append(c)
            elif c == "/" and i + 1 < len(line) and line[i + 1] == "/":
                break
            else:
                out.append(c)
            i += 1
        kept.append("".join(out))
    return json.loads("\n".join(kept))


def config_problems(data):
    problems = []
    if not isinstance(data, dict):
        return ["wrangler config is not an object"]
    if data.get("name") != "everydebtclock":
        problems.append("Worker name must stay everydebtclock")
    if "workers_dev" not in data or data.get("workers_dev") is not False:
        problems.append("workers_dev must be false (omitted, it defaults to true when there are no routes)")
    if "preview_urls" not in data or data.get("preview_urls") is not False:
        problems.append("preview_urls must be false")
    for key in ("route", "routes", "triggers"):
        if key in data:
            problems.append(f"{key} would be applied by wrangler deploy")
    return problems


def code_text(text):
    lines = []
    for line in text.splitlines():
        if line.strip().startswith("#"):
            continue
        lines.append(line)
    return "\n".join(lines)


def workflow_problems(text):
    problems = []
    code = code_text(text)
    if "actions/deploy-pages@v4" not in code:
        problems.append("GitHub Pages deploy is missing")
    if "actions/upload-pages-artifact" not in code:
        problems.append("GitHub Pages artifact upload is missing")
    if 'node-version: "22"' not in code:
        problems.append('refresh must pin Node 22, matching CI')
    deploy_at = code.find(DEPLOY)
    if deploy_at < 0:
        problems.append("refresh must publish with the pinned no-route wrangler deploy command")
    elif code.find(DEPLOY, deploy_at + len(DEPLOY)) >= 0:
        problems.append("refresh has more than one wrangler deploy command")
    for needle in (
        "wrangler pages",
        "wrangler triggers",
        "wrangler versions upload",
        "--route",
        "--routes",
        "--domain",
        "--domains",
    ):
        if needle in code:
            problems.append(f"refresh contains {needle}")
    redirects_at = code.find("pipeline/check_redirects.py")
    flags_at = code.find("pipeline/check_flags.py")
    guard_at = code.find("python3 pipeline/check_worker_publish.py\n")
    log_at = code.find("python3 pipeline/check_worker_publish.py --deploy-log")
    host_at = code.find("steps.publish.outputs.hostname == 'true'")
    if redirects_at < 0 or deploy_at < 0 or redirects_at > deploy_at:
        problems.append("check_redirects.py must run before the Worker publish")
    if flags_at < 0 or deploy_at < 0 or flags_at < deploy_at:
        problems.append("check_flags.py must run after the Worker publish")
    if guard_at < 0 or deploy_at < 0 or guard_at > deploy_at:
        problems.append("the config guard must run before wrangler deploy")
    if log_at < 0 or deploy_at < 0 or log_at < deploy_at:
        problems.append("the deploy log must be checked for a hostname")
    if host_at < 0 or deploy_at < 0 or host_at < deploy_at:
        problems.append("a hostname in the deploy log must fail the refresh")
    if 'echo "publish=false"' not in code or "[ -z \"$CLOUDFLARE_API_TOKEN\" ]" not in code:
        problems.append("publish must be skipped when CLOUDFLARE_API_TOKEN is unset")
    if "[ -z \"$CLOUDFLARE_ACCOUNT_ID\" ]" not in code:
        problems.append("publish must be skipped when CLOUDFLARE_ACCOUNT_ID is unset")
    publish_step = code.find("Publish the Worker without a hostname")
    if publish_step < 0 or deploy_at < 0:
        problems.append("missing the Worker publish step")
    else:
        window = code[publish_step:deploy_at]
        if "continue-on-error: true" not in window:
            problems.append("a Wrangler failure must not fail the refresh")
        if "steps.worker.outputs.publish == 'true'" not in window:
            problems.append("wrangler deploy must run only when both Cloudflare secrets are set")
    return problems


def deploy_log_problems(text):
    """Positive evidence that this publish attached a hostname. An empty or failed log is not that."""
    problems = []
    for i, line in enumerate(text.splitlines(), 1):
        if "workers.dev" in line:
            problems.append(f"deploy log:{i} names workers.dev")
        if "everydebtclock.com" in line:
            problems.append(f"deploy log:{i} names everydebtclock.com")
        if "(custom domain)" in line:
            problems.append(f"deploy log:{i} names a custom domain")
        if "Previously deployed routes" in line:
            problems.append(f"deploy log:{i} shows route publishing")
    if re.search(r"^Deployed \S+ triggers\b", text, re.M):
        problems.append("deploy log lists triggers")
    return problems


def test_publish_checks():
    good = {
        "name": "everydebtclock",
        "workers_dev": False,
        "preview_urls": False,
    }
    if config_problems(good):
        fail("a closed config should pass")
    if not config_problems({"name": "everydebtclock", "preview_urls": False}):
        fail("omitted workers_dev must fail")
    if not config_problems({"name": "everydebtclock", "workers_dev": True, "preview_urls": False}):
        fail("workers_dev true must fail")
    if not config_problems({"name": "everydebtclock", "workers_dev": False}):
        fail("omitted preview_urls must fail")
    if not config_problems({**good, "routes": [{"pattern": "everydebtclock.com/*", "zone_name": "everydebtclock.com"}]}):
        fail("a route must fail")
    if not config_problems({**good, "triggers": {"crons": ["0 * * * *"]}}):
        fail("a cron trigger must fail")
    quiet = "No targets deployed for everydebtclock (1.20 sec)\nCurrent Version ID: abc\n"
    if deploy_log_problems(quiet):
        fail("a no-target deploy log should pass")
    dry = "--dry-run: no changes will be made. No targets to deploy for everydebtclock.\n"
    if deploy_log_problems(dry):
        fail("a no-target dry run should pass")
    if not deploy_log_problems("  https://everydebtclock.account.workers.dev\n"):
        fail("a workers.dev URL must fail")
    if not deploy_log_problems("  everydebtclock.com/*\n"):
        fail("a zone route must fail")
    if not deploy_log_problems("Deployed everydebtclock triggers (0.40 sec)\n"):
        fail("a trigger summary must fail")
    if not deploy_log_problems("  everydebtclock.com (custom domain)\n"):
        fail("a custom domain must fail")
    pasted = "\n".join([
        "name: Refresh data and deploy",
        "jobs:",
        "  refresh:",
        "    steps:",
        "      - uses: actions/upload-pages-artifact@v3",
        "      - uses: actions/deploy-pages@v4",
        "      - name: Check retired URLs resolve in one hop",
        "        run: python3 pipeline/check_redirects.py",
        "      - name: See if a Worker publish is configured",
        "        run: |",
        '          if [ -z "$CLOUDFLARE_API_TOKEN" ] || [ -z "$CLOUDFLARE_ACCOUNT_ID" ]; then',
        '            echo "publish=false" >> "$GITHUB_OUTPUT"',
        "          fi",
        "      - uses: actions/setup-node@v4",
        "        with:",
        '          node-version: "22"',
        "      - name: Check the Worker config publishes no hostname",
        "        run: python3 pipeline/check_worker_publish.py",
        "      - name: Publish the Worker without a hostname",
        "        if: steps.worker.outputs.publish == 'true'",
        "        continue-on-error: true",
        "        run: |",
        "          " + DEPLOY,
        '          python3 pipeline/check_worker_publish.py --deploy-log "$RUNNER_TEMP/wrangler-deploy.txt"',
        "      - name: Fail the refresh if the Worker publish named a hostname",
        "        if: steps.publish.outputs.hostname == 'true'",
        "        run: exit 1",
        "      - name: Fail on validation flags or unavailable tickers",
        "        run: python3 pipeline/check_flags.py",
    ])
    if workflow_problems(pasted):
        fail("a closed workflow should pass: " + "; ".join(workflow_problems(pasted)))
    # Put the flag check above the publish by moving that step to the top of the job body.
    early_flags = pasted.replace(
        "      - name: Fail on validation flags or unavailable tickers\n        run: python3 pipeline/check_flags.py\n",
        "",
    ).replace(
        "    steps:\n",
        "    steps:\n      - name: Fail on validation flags or unavailable tickers\n        run: python3 pipeline/check_flags.py\n",
    )
    if not any("check_flags.py must run after" in row for row in workflow_problems(early_flags)):
        fail("check_flags before publish must fail")
    routed = pasted.replace(DEPLOY, DEPLOY + " --route everydebtclock.com/*")
    if not any("--route" in row for row in workflow_problems(routed)):
        fail("a route flag must fail")


def main(argv):
    test_publish_checks()
    if "--deploy-log" in argv:
        idx = argv.index("--deploy-log")
        if idx + 1 >= len(argv):
            fail("--deploy-log needs a path")
        log_path = argv[idx + 1]
        problems = deploy_log_problems(open(log_path, encoding="utf-8", errors="replace").read())
        if problems:
            for row in problems:
                print(row)
            fail(f"{len(problems)} hostname problems in {log_path}")
        print(f"deploy log names no hostname ({log_path})")
        return
    problems = []
    problems.extend(config_problems(parse_jsonc(open(CONFIG, encoding="utf-8").read())))
    problems.extend(workflow_problems(open(WORKFLOW, encoding="utf-8").read()))
    if problems:
        for row in problems:
            print(row)
        fail(f"{len(problems)} problems")
    print("worker publish attaches no hostname")


if __name__ == "__main__":
    main(sys.argv[1:])
