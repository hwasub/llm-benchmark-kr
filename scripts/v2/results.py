"""Recompute v2 from sanitized records, including paired source-cluster inference."""

from collections import Counter, defaultdict
from decimal import Decimal
from itertools import combinations
import json, math, random, statistics
from statistics import mean, median
from protocol import *
from common import MODELS as BASE_MODELS
from aggregate import CATEGORIES, PROFILES
from style_results import clean, annotate, counts, RULES
from token_cost import PRICES as BASE_PRICES, costs
from diagnostics import screen, repeated


# Extend only the December report. The archived runs retain their original roster and prices.
EXTENSION = read(BENCH / "v2/extension.json")
MODELS = {**BASE_MODELS, **EXTENSION["models"]}
PRICES = {
    **BASE_PRICES,
    "rates": {**BASE_PRICES["rates"], **EXTENSION["rates"]},
    "extension": {k: EXTENSION[k] for k in ("date", "source", "rates")},
}


def usage(calls, m):
    def total(cs):
        inputs = sum(a["input"] for a in cs)
        outputs = sum(a["output"] for a in cs)
        return costs((inputs, 0, outputs), PRICES["rates"][m])

    inp = sum(a["input"] for a in calls)
    out = sum(a["output"] for a in calls)
    return dict(
        input=inp,
        output=out,
        cached_input=sum(a["cached_input"] for a in calls),
        usd=float(total(calls)),
        requests=len(calls),
        input_usd=float(costs((inp, 0, 0), PRICES["rates"][m])),
        output_usd=float(costs((0, 0, out), PRICES["rates"][m])),
    )


def decode(c, r, paired=False):
    sid = r["blind_id"]
    checks = check(c, r["answers"])
    turns = [
        dict(prompt=p, text=t) for p, t in zip([c["prompt"], *c["turns"]], r["answers"], strict=True)
    ]
    assert all(t["text"].strip() for t in turns)
    assert {a["turn"] for a in r["calls"]} == set(range(1, len(turns) + 1))
    for i in range(1, len(turns) + 1):
        selected = [a["selected"] for a in r["calls"] if a["turn"] == i]
        assert selected == [False] * (len(selected) - 1) + [True]
    for a in r["calls"]:
        assert 0 <= a["cached_input"] <= a["input"] and a["output"] >= 0 and a["seconds"] >= 0
    if paired:
        assert set(r["first"]) == set(LOCAL) and not r["review"]
        assert not r["style"] or set(r["style"]) == set(LOCAL)
    else:
        assert set(r["first"]) == set(JUDGES) and set(r["style"]) == set(LOCAL)
    why = [] if paired else reasons(c, list(r["first"].values()), checks, sid)
    assert set(r["review"]) == (set(JUDGES) if why else set())
    grades = {}
    for j, g in (r["review"] or r["first"]).items():
        for row in [g, r["first"][j]]:
            assert len(row["scores"]) == 5 and all(type(n) == int and 0 <= n <= 5 for n in row["scores"])
            assert row["reason"].strip() and isinstance(row["critical"], str)
        grades[j] = dict(
            g,
            total=score(c, g, checks),
            initial_total=score(c, r["first"][j], checks),
            reviewed=bool(why),
        )
        grades[j]["scores"] = g["scores"][:4] + [min(checks["cap"], g["scores"][4])]
    total = mean(g["total"] for g in grades.values())
    critical = sum(bool(g["critical"]) for g in grades.values()) >= 2
    instruction = median(g["scores"][4] for g in grades.values())
    # A usable answer may need small edits, but cannot fail a checked requirement.
    success = not checks["errors"] and not critical and instruction >= 4 and total >= 90
    packet = dict(samples=[dict(sample_id=sid, turns=[dict(assistant=t) for t in r["answers"]])])
    style = {j: clean({sid: r["style"][j]}, packet)[sid] for j in LOCAL if r["style"]}
    sample = dict(
        sample_id=sid,
        case_id=c["id"],
        category=c["category"],
        model=r["model"],
        repeat=r["repeat"],
        grades=grades,
        initial=r["first"] if why else {},
        combined=total,
        critical=critical,
        success=success,
        checks=checks,
        review_reasons=why,
        turns=turns,
        usage=usage(r["calls"], r["model"]),
        unmetered=r["unmetered"],
    )
    if style:
        annotate([sample], {sid: style})
    else:
        sample["style"] = None
    if paired:
        sample["batch_size"] = r["batch_size"]
    del sample["sample_id"]
    return sample


def distribution(samples):
    r = counts(samples)
    n = len(samples)
    chars = sum(len(t["text"].strip()) for s in samples for t in s["turns"])
    passages = sum(len({a for a, b in s["style"]["matches"]}) for s in samples)
    r.update(
        characters=chars,
        per_1000=1000 * passages / chars,
        shared_rate=100 * r["shared"] / n,
        agreement=100 * (n - r["astra"] - r["fable"] + 2 * r["both"]) / n,
    )
    return r


def rank(scores):
    return {m: 1 + sum(v > x + 1e-9 for v in scores.values()) for m, x in scores.items()}


def midranks(ranks):
    tied = Counter(ranks.values())
    return [r + (tied[r] - 1) / 2 for r in ranks.values()]


def critical_counts(ss, j, k, initial=False):
    def flags(s):
        grades = (s["initial"] if initial else None) or s["grades"]
        return sum(bool(grades[key]["critical"]) for key in (j, k))

    bins = Counter(flags(s) for s in ss)
    return dict(neither=bins[0], one=bins[1], both=bins[2])


def frontier(scores, usage):
    best = -math.inf
    result = []
    for m in sorted(scores, key=lambda k: (usage[k]["usd"], -scores[k])):
        if scores[m] > best:
            best = scores[m]
            result.append(m)
    return result


def inference(cases, models, values, rounds):
    # Resample the source of each question within its domain, sharing the same draws across models.
    groups = defaultdict(lambda: defaultdict(list))
    for c in cases:
        groups[c["category"]][c["source_id"]].append(c["id"])
    strata = [list(by_source.values()) for by_source in groups.values()]
    assert len(strata) == 12

    def avg(ids):
        return [sum(col) / len(ids) for col in zip(*(values[i] for i in ids))]

    def metric(draw):
        return [sum(col) / len(strata) for col in zip(*(avg(ids) for ids in draw))]

    original = [[v for group in g for v in group] for g in strata]
    point = metric(original)
    rng = random.Random(20261220)
    boot = []
    for _ in range(rounds):
        draw = [[i for group in rng.choices(g, k=len(g)) for i in group] for g in strata]
        boot.append(metric(draw))

    def bounds(x):
        x = sorted(x)
        return [x[int(rounds * 0.025)], x[int(rounds * 0.975)]]

    series = list(zip(*boot))
    ci = {m: bounds(series[i]) for i, m in enumerate(models)}
    pairs = {}
    pv = {}
    for i, j in combinations(range(len(models)), 2):
        a, b = models[i], models[j]
        key = a + "-" + b
        delta = point[i] - point[j]
        v = [l - r for l, r in zip(series[i], series[j])]
        pairs[key] = bounds(v)
        pv[key] = (1 + sum(abs(x - delta) >= abs(delta) - 1e-10 for x in v)) / (rounds + 1)
    adj = {}
    prev = 0
    for idx, k in enumerate(sorted(pv, key=pv.get)):
        prev = max(prev, min(1, pv[k] * (len(pv) - idx)))
        adj[k] = prev
    deleted = [
        rank(
            dict(zip(models, metric([[cid for cid in domain if cid != c["id"]] for domain in original])))
        )
        for c in cases
        if sum(k["category"] == c["category"] for k in cases) > 1
    ]
    span = {m: [min(x[m] for x in deleted), max(x[m] for x in deleted)] for m in models}
    return ci, pairs, adj, span


def combined(s, j):
    if j == "combined":
        return s["combined"]
    if j == "median":
        return median(g["total"] for g in s["grades"].values())
    if j == "outside":
        excluded = family(s["model"])
        return mean(g["total"] for k, g in s["grades"].items() if k != excluded)
    return s["grades"][j]["total"]


def family(m):
    return dict(anthropic="fable", oai="astra", gemini="neon").get(
        MODELS[m]["provider"], "neon" if m == "gemma4" else None
    )


def reliability(x, raw):
    repeats = defaultdict(list)
    for s in x:
        repeats[s["case_id"]].append(s["combined"])

    def rate(key):
        return 100 * mean(bool(s[key]) for s in x)

    return dict(
        completed_units=len(x),
        success=rate("success"),
        critical=rate("critical"),
        perfect=100 * mean(s["combined"] == 100 for s in x),
        checked=100 * mean(not s["checks"]["errors"] for s in x),
        reviewed=sum(bool(s["review_reasons"]) for s in x),
        split90=sum(len({g["total"] >= 90 for g in s["grades"].values()}) > 1 for s in x),
        judge_mae=mean(
            abs(s["grades"][j]["total"] - s["grades"][k]["total"])
            for s in x
            for j, k in combinations(s["grades"], 2)
        ),
        repeat_mae=mean(abs(a - b) for a, b in repeats.values()),
        retries=sum(len(r["calls"]) + r["unmetered"] - len(r["answers"]) for r in raw),
        median_response_seconds=median(a["seconds"] for r in raw for a in r["calls"] if a["selected"]),
    )


def report(cases, rows, rounds=10000, paired=False):
    judges = DECEMBER_JUDGES if paired else JUDGES
    # The source manifest keeps generation cohorts. The public site groups ordinary questions together.
    cases = [dict(c, tier="일반") if c["tier"] == "기존" else c for c in cases]
    byid = {c["id"]: c for c in cases}
    expected = {(c, m, i) for c in byid for m in MODELS for i in (1, 2)}
    assert (
        len(rows) == len(expected)
        and {(r["case_id"], r["model"], r["repeat"]) for r in rows} == expected
    )
    ss = [decode(byid[r["case_id"]], r, paired) for r in rows]
    cols = {m: [s for s in ss if s["model"] == m] for m in MODELS}
    cats = {c: [s for s in ss if s["category"] == c] for c in CATEGORIES}
    cells = defaultdict(list)
    for s in ss:
        cells[s["case_id"], s["model"]].append(s)
    categories = {
        j: {
            c: {m: mean(combined(s, j) for s in cats[c] if s["model"] == m) for m in MODELS}
            for c in cats
        }
        for j in [*judges, "combined", "median", "outside"]
    }
    scores = {
        p: {
            j: {m: mean(cats_j[c][m] for c in profile["categories"]) for m in MODELS}
            for j, cats_j in categories.items()
        }
        for p, profile in PROFILES.items()
    }
    overall = scores["overall"]
    models = sorted(MODELS, key=overall["combined"].get, reverse=True)
    values = {cid: [mean(s["combined"] for s in cells[cid, m]) for m in models] for cid in byid}
    ci, pairs, adj, span = inference(cases, models, values, rounds)
    coverage = Counter(s["case_id"] for s in ss if s["style"] is not None)
    if paired:
        for s in ss:
            s["matched_style"] = coverage[s["case_id"]] == len(models) * 2

    def matched(ss):
        return [s for s in ss if coverage[s["case_id"]] == len(models) * 2]

    style = dict(
        overall=distribution(matched(ss)),
        models={m: distribution(matched(x)) for m, x in cols.items()},
        categories={c: distribution(matched(x)) for c, x in cats.items()},
        rules=RULES,
        repeated={m: repeated(x, byid) for m, x in cols.items()},
    )
    stats = {}
    usages = {}
    for m, x in cols.items():
        raw = [r for r in rows if r["model"] == m]
        stats[m] = reliability(x, raw)
        stats[m]["span"] = span[m]
        stats[m]["tiers"] = {
            t: mean(s["combined"] for s in x if byid[s["case_id"]]["tier"] == t)
            for t in dict.fromkeys(c["tier"] for c in cases)
        }
        u = usage([a for r in raw for a in r["calls"]], m)
        n = sum(s["combined"] >= 90 for s in x)
        hits = sum(s["success"] for s in x)
        u.update(
            completed=len(x),
            per_answer=u["usd"] / len(x),
            qualifying=n,
            per_dollar=n / u["usd"],
            success=hits,
            per_success=u["usd"] / hits if hits else None,
            scores=sorted(s["combined"] for s in x),
        )
        usages[m] = u
    grand = {
        k: round(sum(u[k] for u in usages.values()), 10)
        for k in ["input", "output", "cached_input", "usd", "requests"]
    }
    panel = {}
    for j in judges:
        panel[j] = dict(
            avg=mean(s["grades"][j]["total"] for s in ss),
            sd=statistics.pstdev(s["grades"][j]["total"] for s in ss),
            perfect=100 * mean(s["grades"][j]["total"] == 100 for s in ss),
            critical=100 * mean(bool(s["grades"][j]["critical"]) for s in ss),
            pass90=sum(s["grades"][j]["total"] >= 90 for s in ss),
            ranks=rank(overall[j]),
            frontier=frontier(overall[j], usages),
            absolute=mean(
                abs(s["grades"][j]["total"] - mean(v["total"] for k, v in s["grades"].items() if k != j))
                for s in ss
            ),
        )
    agreement = {}
    for j, k in combinations(judges, 2):
        agreement[j + "-" + k] = dict(
            rho=statistics.correlation(midranks(panel[j]["ranks"]), midranks(panel[k]["ranks"])),
            initial_flags=critical_counts(ss, j, k, initial=True),
            final_flags=critical_counts(ss, j, k),
            critical=100
            * mean(bool(s["grades"][j]["critical"]) == bool(s["grades"][k]["critical"]) for s in ss),
            pass90=100
            * mean((s["grades"][j]["total"] >= 90) == (s["grades"][k]["total"] >= 90) for s in ss),
            mae=mean(abs(s["grades"][j]["total"] - s["grades"][k]["total"]) for s in ss),
        )
    question = {
        cid: dict(
            avg=mean(values[cid]),
            sd=statistics.pstdev(values[cid]),
            perfect=sum(s["combined"] == 100 for m in models for s in cells[cid, m]),
        )
        for cid in byid
    }
    verification = dict(
        models=len(models),
        cases=len(cases),
        answers=len(ss),
        turns=sum(len(s["turns"]) for s in ss),
        reviewed=sum(bool(s["review_reasons"]) for s in ss),
        initial=len(ss) * len(judges),
        style=sum(coverage.values()) * 2,
        judges=judges,
        unmetered=sum(r["unmetered"] for r in rows),
        rounds=rounds,
        success=sum(s["success"] for s in ss),
        critical=sum(s["critical"] for s in ss),
        checks_failed=sum(bool(s["checks"]["errors"]) for s in ss),
    )
    return dict(
        models=list(MODELS),
        names={m: MODELS[m]["name"] for m in MODELS},
        categories=CATEGORIES,
        profiles=PROFILES,
        scores=scores,
        category_scores=categories,
        ci=ci,
        pairwise_ci=pairs,
        adjusted_p=adj,
        common_case_scores=overall["combined"],
        common_case_count=len(cases),
        style=style,
        cost=dict(models=usages, pricing=PRICES if paired else BASE_PRICES.copy(), total=grand),
        reliability=stats,
        verification=verification,
        numeric_screen=screen(ss, byid, read(BENCH / "v2/diagnostics.json")),
        judges=panel,
        agreement=agreement,
        questions=question,
        cases=cases,
        samples=ss,
        failures=[],
    )
