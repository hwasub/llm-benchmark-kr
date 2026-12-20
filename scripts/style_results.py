"""Only count findings supported by exact passages in the answer."""

from collections import Counter

from common import BENCH, JUDGES, read

RULES = {item["id"]: item["title"] for item in read(BENCH / "style.json")}


def clean(result, packet):
    samples = {s["sample_id"]: s for s in packet["samples"]}
    if not isinstance(result, dict) or set(result) != set(samples):
        raise ValueError("wrong sample IDs")
    verified = {}
    for sid, items in result.items():
        if not isinstance(items, list) or len(items) > 3:
            raise ValueError("wrong issue count")
        verified[sid] = []
        for item in items:
            rule = str(item["rule"])
            turn = item["turn"]
            if rule not in RULES or type(turn) != int or not 1 <= turn <= len(samples[sid]["turns"]):
                raise ValueError("rule or turn")
            quote = item["quote"]
            source = samples[sid]["turns"][turn - 1]["assistant"]
            if not isinstance(quote, str) or not 4 <= len(quote.strip()) <= 120 or quote not in source:
                raise ValueError("invalid citation")
            if not isinstance(item["reason"], str) or not item["reason"].strip():
                raise ValueError("missing reason")
            verified[sid].append(dict(rule=rule, turn=turn, quote=quote, reason=item["reason"]))
    return verified


def overlap(turns, first, second):
    if first["rule"] != second["rule"] or first["turn"] != second["turn"]:
        return False
    source = turns[first["turn"] - 1]["text"]
    a, b = first["quote"], second["quote"]
    if source.count(a) != 1 or source.count(b) != 1:
        return False
    x, y = source.index(a), source.index(b)
    common = min(x + len(a), y + len(b)) - max(x, y)
    return common >= 4 and common * 2 >= min(len(a), len(b))


def annotate(samples, reviews):
    for s in samples:
        pair = reviews[s["sample_id"]]
        assert set(pair) == set(JUDGES)
        matches = []
        for i, a in enumerate(pair["astra"]):
            for k, b in enumerate(pair["fable"]):
                if overlap(s["turns"], a, b):
                    matches.append([i, k])
        s["style"] = dict(pair, matches=matches)


def counts(samples):
    rules = Counter()
    astra = fable = both = shared = 0
    for s in samples:
        review = s["style"]
        a, f = bool(review["astra"]), bool(review["fable"])
        astra += a
        fable += f
        both += a and f
        shared += bool(review["matches"])
        rules.update(sorted({review["astra"][i]["rule"] for i, _ in review["matches"]}))
    return dict(
        completed=len(samples),
        astra=astra,
        fable=fable,
        both=both,
        shared=shared,
        rules=dict(rules.most_common()),
    )


def notes(s, *, astra_label="Astra"):
    review = s["style"]
    for j, label, index in [("astra", astra_label, 0), ("fable", "Fable", 1)]:
        for i, x in enumerate(review[j]):
            common = "공통 지적 · " if any(pair[index] == i for pair in review["matches"]) else ""
            yield f"{common}{label} · {x['turn']}턴 · {x['rule']} {RULES[x['rule']]} · “{x['quote']}” — {x['reason']}"
