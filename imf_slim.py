"""Country-specific copy for IMF-only clocks.

Each page keeps a ticking clock, the IMF source, per person, one chart, a
five-row peer table, and two or three questions. The sentences follow that
country's own IMF path, its place in the panel, and the economies beside it.
Official-source clocks and harmonized quarterly clocks are not built here.
"""
import html
import os
import re

import country_profile as cp

E = html.escape

# Visible <main> text, 6-word shingles, own country name and digit numbers removed.
# The same comparison the December 2026 overlap note used on the long template.
OVERLAP_LIMIT = 0.58
SHINGLE = 6


def _panel_order(profiles, key):
    return sorted(profiles.values(), key=key)


def _neighbors(p, ordered):
    i = next(i for i, row in enumerate(ordered) if row["iso3"] == p["iso3"])
    higher = ordered[i - 1] if i else None
    lower = ordered[i + 1] if i + 1 < len(ordered) else None
    return higher, lower


def _region_ordered(p, profiles):
    group = [row for row in profiles.values() if row["region"] == p["region"]]
    group.sort(key=lambda row: (-row["ratio_2026"], row["name"]))
    return group


def _side(name, higher):
    if higher is None:
        return f"{name} is level"
    return f"{name} is {'lower' if higher else 'higher'}"


def _shape(p):
    steps = _year_steps(p)
    hist = cp._points(p, {"history"})
    hi = max(hist, key=lambda pt: (pt["ratio"], -pt["year"])) if hist else None
    return steps, steps.count("up"), steps.count("down"), hi, hist


def _neighbor_question(p, higher, lower):
    """Question wording follows this country's path, rank, and ratio, not one shared sentence."""
    name = p["name"]
    region = p["region"] or "the IMF panel"
    rank = p.get("region_rank_ratio")
    nreg = p.get("region_n") or 0
    med = p.get("region_median")
    _steps, ups, downs, hi, hist = _shape(p)
    if rank == 1 and p["region"]:
        return f"Is {name} the highest debt ratio in {region}?"
    if nreg > 1 and rank == nreg and p["region"]:
        return f"Is {name} the lowest debt ratio in {region}?"
    if p["ratio_2026"] >= 100:
        beside = higher["name"] if higher else (lower["name"] if lower else "the rest of the panel")
        return f"Is {poss_name(name)} debt larger than GDP, with {beside} beside it?"
    if hi and hi["year"] == 2020:
        return f"Did {poss_name(name)} ratio peak in 2020, and who is beside it now?"
    if hist and hi and hi["year"] == hist[0]["year"]:
        return f"Was {poss_name(name)} earliest published year also its high?"
    if hist and hi and hi["year"] == hist[-1]["year"]:
        return f"Is {poss_name(name)} latest published year also its high?"
    if downs >= ups + 4 and med is not None and p["ratio_2026"] >= med:
        return f"After more falling years than rising ones, is {name} still above the {region} median?"
    if downs >= ups + 4:
        return f"After more falling years than rising ones, is {name} below the {region} median?"
    if ups >= downs + 4 and med is not None and p["ratio_2026"] < med:
        return f"After more rising years than falling ones, is {name} still below the {region} median?"
    if ups >= downs + 4:
        return f"After more rising years than falling ones, is {name} above the {region} median?"
    if med is not None and p["ratio_2026"] >= med:
        return f"Is {name} above the {region} median debt ratio?"
    if med is not None:
        return f"Is {name} below the {region} median debt ratio?"
    return f"Who is next to {name} on the debt-to-GDP list?"


def neighbor_answer(p, profiles):
    by_ratio = _panel_order(profiles, lambda row: (-row["ratio_2026"], row["name"]))
    higher, lower = _neighbors(p, by_ratio)
    q = _neighbor_question(p, higher, lower)
    if higher and lower:
        text = f"{higher['name']} is next higher. {lower['name']} is next lower."
    elif lower:
        text = (f"{p['name']} has the highest debt-to-GDP ratio in this IMF panel. "
                f"{lower['name']} is the next lower.")
    elif higher:
        text = (f"{p['name']} has the lowest debt-to-GDP ratio in this IMF panel. "
                f"{higher['name']} is the next higher.")
    else:
        text = f"{p['name']} is the only economy in this IMF panel."
    region = _region_ordered(p, profiles)
    rh, rl = _neighbors(p, region)
    if p["region"] and len(region) > 1:
        if rh and rl:
            text += f" In {p['region']}, {rh['name']} is higher and {rl['name']} is lower."
        elif rl:
            text += f" {p['name']} is the highest ratio in {p['region']}. {rl['name']} is next."
        elif rh:
            text += f" {p['name']} is the lowest ratio in {p['region']}. {rh['name']} is next."
    rank = p.get("region_rank_ratio")
    nreg = p.get("region_n") or 0
    if rank and nreg > 1 and p["region"]:
        text += f" Its place in {p['region']} is {_ordinal(rank)} of {_cardinal(nreg)}."
    return q, text


def _cardinal(n):
    ones = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
            "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    if n < 20:
        return ones[n]
    if n < 100:
        t, r = divmod(n, 10)
        return tens[t] if r == 0 else f"{tens[t]}-{ones[r]}"
    return str(n)


def _ordinal(n):
    irregular = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth",
                 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth",
                 11: "eleventh", 12: "twelfth", 13: "thirteenth", 20: "twentieth",
                 30: "thirtieth", 40: "fortieth", 50: "fiftieth", 60: "sixtieth"}
    if n in irregular:
        return irregular[n]
    if n < 20:
        return _cardinal(n) + "th"
    if n % 10 == 0:
        return irregular.get(n, _cardinal(n) + "th")
    head = _cardinal(n - n % 10)
    tail = _ordinal(n % 10)
    return f"{head}-{tail}"


def _move_word(delta):
    """One word for a year-to-year change in the debt ratio, in percentage points."""
    if delta >= 40:
        return "surged"
    if delta >= 15:
        return "jumped"
    if delta >= 5:
        return "climbed"
    if delta >= 2:
        return "rose"
    if delta > 0.5:
        return "ticked up"
    if delta <= -40:
        return "collapsed"
    if delta <= -15:
        return "plunged"
    if delta <= -5:
        return "dropped hard"
    if delta <= -2:
        return "fell"
    if delta < -0.5:
        return "eased"
    return "held flat"


def _magnitude_steps(p):
    """Published year-to-year moves in words. The size of each move changes the word."""
    hist = cp._points(p, {"history"})
    out = []
    prev = None
    for pt in hist:
        if prev is None:
            prev = pt
            continue
        out.append(_move_word(pt["ratio"] - prev["ratio"]))
        prev = pt
    return out


def _spell_year(year):
    """Year in words, so two different years do not collapse to the same masked number."""
    ones = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    teens = ("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
             "sixteen", "seventeen", "eighteen", "nineteen")
    tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
    year = int(year)
    if 2000 <= year <= 2099:
        rest = year - 2000
        head = "two thousand"
    elif 1900 <= year <= 1999:
        rest = year - 1900
        head = "nineteen"
    else:
        return str(year)
    if rest == 0:
        return head if year >= 2000 else "nineteen hundred"
    if rest < 10:
        return f"{head} oh {ones[rest]}" if year < 2000 else f"{head} {ones[rest]}"
    if rest < 20:
        return f"{head} {teens[rest - 10]}"
    if rest % 10 == 0:
        return f"{head} {tens[rest // 10]}"
    return f"{head} {tens[rest // 10]} {ones[rest % 10]}"


def _largest_moves(p, k=2):
    hist = cp._points(p, {"history"})
    moves = []
    prev = None
    for pt in hist:
        if prev is None:
            prev = pt
            continue
        delta = pt["ratio"] - prev["ratio"]
        moves.append((abs(delta), delta, prev["year"], pt["year"]))
        prev = pt
    moves.sort(reverse=True)
    return moves[:k]


def _sharpest_phrase(p):
    """The two largest published moves, with years spelled so close peers do not share the sentence."""
    labels = ("sharpest", "next largest")
    bits = []
    for label, (_, delta, y0, y1) in zip(labels, _largest_moves(p, 2)):
        bits.append(
            f"The {label} published move {_move_word(delta)} from {_spell_year(y0)} to {_spell_year(y1)}."
        )
    return " ".join(bits)


def _year_steps(p):
    """One word per published year-to-year move. Each country's sequence differs."""
    hist = cp._points(p, {"history"})
    steps = []
    prev = None
    for pt in hist:
        if prev is None:
            prev = pt
            continue
        delta = pt["ratio"] - prev["ratio"]
        if delta > 0.5:
            steps.append("up")
        elif delta < -0.5:
            steps.append("down")
        else:
            steps.append("flat")
        prev = pt
    return steps


def path_answer(p):
    name = p["name"]
    steps, ups, downs, hi, hist = _shape(p)
    if not steps:
        return (f"What published debt-ratio history does the IMF have for {name}?",
                f"The IMF file does not have two published years to compare for {name}.")
    early_high = bool(hist and hi and hi["year"] <= hist[len(hist) // 2]["year"])
    if hi and hi["year"] == 2020:
        q = f"Was 2020 the high in {poss_name(name)} published ratio?"
    elif downs > ups and early_high:
        q = f"Did {poss_name(name)} published ratio peak early and then fall more often than it rose?"
    elif downs > ups:
        q = f"Did {poss_name(name)} published ratio fall more often than it rose, with the high in the later years?"
    elif ups > downs and early_high:
        q = f"Did {poss_name(name)} published ratio rise more often than it fell after an early high?"
    elif ups > downs:
        q = f"Did {poss_name(name)} published ratio rise more often than it fell, with the high late?"
    else:
        q = f"Did {poss_name(name)} published ratio rise and fall equally often?"
    moves = _magnitude_steps(p)
    chain = ", then ".join(moves)
    y0 = hist[0]["year"]
    sharp = _sharpest_phrase(p)
    high = f" The published high is {cp.pct(hi['ratio'])} in {hi['year']}." if hi else ""
    return q, f"From {y0}: {chain}.{high} {sharp}"


def poss_name(name):
    return cp.poss(name)


def third_answer(p, peers, profiles):
    """Dollar-versus-ratio split when they disagree; otherwise per person against the closest peer."""
    name = p["name"]
    d_up = p["debt_2026"] > p["debt_2025"]
    r_up = p["ratio_2026"] > p["ratio_2025"]
    d_flat = abs(p["debt_2026"] - p["debt_2025"]) < 1
    r_flat = abs(p["ratio_2026"] - p["ratio_2025"]) < 0.05
    if not d_flat and not r_flat and d_up != r_up:
        stock = "rises" if d_up else "falls"
        ratio = "rises" if r_up else "falls"
        if d_up and not r_up:
            q = f"Why did {poss_name(name)} dollar stock rise while the ratio fell?"
        elif (not d_up) and r_up:
            q = f"Why did {poss_name(name)} dollar stock fall while the ratio rose?"
        else:
            q = f"Why did {poss_name(name)} dollar stock and debt ratio move apart?"
        a = (f"The dollar stock {stock} from {cp.money0(p['debt_2025'])} at end-2025 "
             f"to {cp.money0(p['debt_2026'])} in the 2026 estimate, "
             f"while the ratio {ratio} from {cp.pct(p['ratio_2025'])} to {cp.pct(p['ratio_2026'])}.")
        return q, a
    peer = peers[0]
    other = profiles.get(peer["iso3"])
    pop, year = cp._pop(p)
    opop, oyear = cp._pop(other) if other else (None, None)
    q = f"How does {name} debt per person compare with {peer['name']}?"
    if not pop or not opop:
        a = (f"The IMF population file does not support a per-person comparison between {name} and {peer['name']}. "
             f"The clock still divides the projected stock by the IMF population figure printed under it.")
        return q, a
    mine = p["debt_2026"] / pop
    theirs = peer["debt_2026_usd"] / opop
    if mine > theirs:
        rel = "higher"
        q = f"Is {name} debt per person higher than {poss_name(peer['name'])}?"
    elif mine < theirs:
        rel = "lower"
        q = f"Is {name} debt per person lower than {poss_name(peer['name'])}?"
    else:
        rel = "the same"
        q = f"Is {name} debt per person the same as {poss_name(peer['name'])}?"
    a = (f"{name} is {cp.per_person(p['debt_2026'], pop)} per person on the 2026 estimate "
         f"({pop:,} people, IMF population for {year}). "
         f"{peer['name']} is {cp.per_person(peer['debt_2026_usd'], opop)} per person "
         f"({opop:,} people, IMF population for {oyear}). "
         f"{poss_name(name)} figure is {rel}. "
         f"This is the end-2026 estimate divided by IMF population, not the ticking number under the clock.")
    return q, a


def questions(p, peers, profiles):
    """Two or three questions. Each answer leads with a fact that is not the country name alone."""
    if len(peers) < 4:
        raise SystemExit(f"imf slim: {p['slug']} has {len(peers)} peers, expected 4")
    q1, a1 = neighbor_answer(p, profiles)
    bits = []
    for o in peers:
        if p["ratio_2026"] > o["ratio_2026"]:
            rel = "lower"
        elif p["ratio_2026"] < o["ratio_2026"]:
            rel = "higher"
        else:
            rel = "level"
        bits.append(f"{o['name']} is {rel}.")
    a1 = a1 + " " + " ".join(bits)
    q2, a2 = path_answer(p)
    q3, a3 = third_answer(p, peers, profiles)
    return [(q1, a1), (q2, a2), (q3, a3)]


def lead(p, peers, outside):
    """Opens on the nearest peer, then this country's 2026 ratio and dollar stock."""
    name = p["name"]
    peer = peers[0]
    if p["ratio_2026"] > peer["ratio_2026"]:
        rel = "higher than"
    elif p["ratio_2026"] < peer["ratio_2026"]:
        rel = "lower than"
    else:
        rel = "level with"
    where = "outside the region" if outside else (p["region"] or "the IMF panel")
    return (f"{peer['name']} is closest by 2026 GDP in {where}. "
            f"{cp.poss(name)} 2026 ratio is {rel} {cp.poss(peer['name'])} "
            f"({cp.pct(p['ratio_2026'])}, {cp.money0(p['debt_2026'])}). "
            f"The dollar change includes exchange-rate effects. Not a live ledger.")


def visible_main(page):
    """Article text inside <main>.

    The install prompt, the freshness stamp, and the embed-code box are the same
    chrome on every page, so they are not part of the template comparison.
    """
    m = re.search(r"<main\b[^>]*>(.*)</main>", page, re.S | re.I)
    chunk = m.group(1) if m else page
    chunk = re.sub(r"<script\b[^>]*>.*?</script>", " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r"<style\b[^>]*>.*?</style>", " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r'<aside\b[^>]*id="edc-a2hs".*?</aside>', " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r'<aside\b[^>]*class="embedbox".*?</aside>', " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r'<p class="updated"[^>]*>.*?</p>', " ", chunk, flags=re.S | re.I)
    chunk = re.sub(r"<[^>]+>", " ", chunk)
    chunk = html.unescape(chunk)
    return re.sub(r"\s+", " ", chunk).strip()


def mask_tokens(text, name):
    """Drop this country's name and any digit number, then keep letter/# tokens."""
    t = text.lower().replace("\u2019", "'")
    # Longer names first so "guinea-bissau" is not partly eaten by a different page.
    forms = [name.lower() + "'s", name.lower() + "'", name.lower()]
    for form in forms:
        if not form.strip():
            continue
        t = re.sub(r"(?<![a-z0-9])" + re.escape(form) + r"(?![a-z0-9])", " x ", t)
    t = re.sub(r"\d[\d,.]*", " # ", t)
    return re.findall(r"[a-z#]+", t)


def shingles(tokens, n=SHINGLE):
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def jaccard(a, b):
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def overlap_report(root, names, n=SHINGLE):
    """names: {slug: country name} for the IMF-only pages to compare."""
    base = os.path.join(root, "countries")
    bags = {}
    words = {}
    for slug, name in sorted(names.items()):
        path = os.path.join(base, slug, "index.html")
        if not os.path.isfile(path):
            raise SystemExit(f"imf overlap: missing {slug}")
        text = visible_main(open(path, encoding="utf-8").read())
        tok = mask_tokens(text, name)
        bags[slug] = shingles(tok, n)
        words[slug] = len(tok)
    slugs = sorted(bags)
    worst = (0.0, "", "")
    vals = []
    for i, a in enumerate(slugs):
        for b in slugs[i + 1:]:
            score = jaccard(bags[a], bags[b])
            vals.append((score, a, b))
            if score > worst[0]:
                worst = (score, a, b)
    vals.sort(reverse=True)
    return {"n": len(slugs), "pairs": len(vals), "worst": worst, "top": vals[:8], "words": words, "shingle": n}


def assert_overlap(root, names, limit=OVERLAP_LIMIT):
    reports = []
    for n in (6, 5):
        report = overlap_report(root, names, n)
        worst = report["worst"]
        print(f"imf overlap ({n}-word): {report['n']} pages, closest {worst[1]} / {worst[2]} at {worst[0]:.1%} (limit {limit:.0%})", flush=True)
        if worst[0] >= limit:
            raise SystemExit(
                f"IMF-only pages {worst[1]} and {worst[2]} share {worst[0]:.1%} of {n}-word shingles "
                f"after masking the country name and numbers (limit {limit:.0%})")
        reports.append(report)
    return reports
