"""Recompute the public edition from answer-level evidence without contacting any service."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import render_methodology
import render_report
import write_report
from aggregate import statistics_report
from common import (
    BENCH,
    CASES,
    ARCHIVE,
    JUDGES,
    MODELS,
    ROOT,
    anonymize,
    read,
    save,
    scores,
)
from style_results import RULES, annotate, clean, counts
from token_cost import PRICES, usage_summary


DOCS = ARCHIVE / "2026-12-v1"


def decode(row):
    key = row["case_id"], row["model"], row["repeat"]
    case = CASES[key[0]]
    prompts = [case["prompt"], *case["turns"]]
    turns = []
    for i, (prompt, text) in enumerate(zip(prompts, row["answers"], strict=True), 1):
        calls = [c for c in row["calls"] if c["turn"] == i]
        assert (
            text.strip()
            and calls
            and [c["selected"] for c in calls] == [False] * (len(calls) - 1) + [True]
        )
        attempts = [
            dict(
                usage=dict(
                    prompt_tokens=c["input"],
                    completion_tokens=c["output"],
                    prompt_tokens_details=dict(cached_tokens=c["cached_input"]),
                ),
                elapsed_seconds=c["seconds"],
            )
            for c in calls
        ]
        turns.append(
            dict(prompt=prompt, text=text, attempts=attempts, selected_attempt=len(attempts) - 1)
        )
    assert sum(len(t["attempts"]) for t in turns) == len(row["calls"])
    rec = dict(case_id=key[0], model=key[1], repeat=key[2], turns=turns, status="completed")
    sample = anonymize(rec, "answer")
    grades = {}
    style = {}
    for j in JUDGES:
        g = row["grades"][j]
        for values in (g["raw_scores"], g["initial_scores"]):
            assert len(values) == 5 and all(type(v) is int and 0 <= v <= 5 for v in values)
        grades[j] = scores(dict(g, scores=g["raw_scores"]), case, sample)
        style[j] = clean({"answer": row["style"][j]}, dict(samples=[sample]))["answer"]
    assert grades["astra"]["reviewed"] == grades["fable"]["reviewed"]
    s = dict(
        case_id=key[0],
        model=key[1],
        repeat=key[2],
        category=case["category"],
        turns=[dict(prompt=t["prompt"], text=t["text"]) for t in turns],
        grades=grades,
        combined=sum(g["total"] for g in grades.values()) / 2,
        usage=usage_summary([rec], key[1]),
    )
    s["sample_id"] = "answer"
    annotate([s], {"answer": style})
    del s["sample_id"]
    return key, rec, s


def build(source):
    if not __debug__:
        raise ValueError("Run with assertions enabled")
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    keys, records, samples = zip(*(decode(r) for r in rows))
    expected = {(cid, m, r) for cid in CASES for m in MODELS for r in (1, 2)}
    assert len(keys) == len(expected) and set(keys) == expected
    names = {m: model["name"] for m, model in MODELS.items()}
    d = statistics_report(list(samples), list(CASES.values()), list(records), list(names), names)
    costs = {}
    for m in names:
        subset = [s for s in samples if s["model"] == m]
        u = usage_summary([r for r in records if r["model"] == m], m)
        passed = sum(s["combined"] >= 90 for s in subset)
        u.update(
            completed=len(subset),
            per_answer=u["usd"] / len(subset),
            scores=sorted(s["combined"] for s in subset),
            qualifying=passed,
            per_dollar=passed / u["usd"],
        )
        costs[m] = u
    fields = ["requests", "input", "cached_input", "output", "usd", "unselected_usd"]
    total = {k: round(sum(row[k] for row in costs.values()), 9) for k in fields}
    for k in fields:
        assert abs(sum(s["usage"][k] for s in samples) - total[k]) < 1e-7
    d["cost"] = dict(models=costs, total=total, pricing=PRICES)
    d["style"] = dict(
        rules=RULES,
        overall=counts(samples),
        models={m: counts([s for s in samples if s["model"] == m]) for m in names},
        categories={c: counts([s for s in samples if s["category"] == c]) for c in d["categories"]},
    )
    d["verification"] = dict(
        models=len(names),
        cases=len(CASES),
        answers=len(samples),
        turns=sum(len(s["turns"]) for s in samples),
        reviewed=sum(s["grades"]["astra"]["reviewed"] for s in samples),
        judges=JUDGES,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    )
    old = read(DOCS / "2026-09/report.json")
    save(DOCS / "september.json", {k: old[k] for k in ["models", "names", "scores", "reliability"]})
    save(DOCS / "report.json", d)
    save(DOCS / "summary.json", {k: v for k, v in d.items() if k != "samples"})
    save(DOCS / "verification.json", d["verification"])
    for f in ("cases.json", "rubric.json", "style.json"):
        save(DOCS / f, read(BENCH / f))
    with (DOCS / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(
            [
                "모델",
                "종합",
                "95% 하한",
                "95% 상한",
                "Astra",
                "Fable",
                "일치한 문체 지적 답안",
                "전체 입력",
                "출력",
                "일반 단가 기준 비용 USD",
                "90점 이상",
                "1달러당 90점 이상",
                *d["categories"].values(),
            ]
        )
        for m in sorted(names, key=d["scores"]["overall"]["combined"].get, reverse=True):
            u = costs[m]
            out.writerow(
                [
                    names[m],
                    round(d["scores"]["overall"]["combined"][m], 4),
                    *[round(v, 4) for v in d["ci"][m]],
                    *[round(d["scores"]["overall"][j][m], 4) for j in JUDGES],
                    d["style"]["models"][m]["shared"],
                    u["input"],
                    u["output"],
                    u["usd"],
                    u["qualifying"],
                    round(u["per_dollar"], 2),
                    *[round(v[m], 4) for v in d["category_scores"]["combined"].values()],
                ]
            )
    write_report.write(d)
    render_report.render(d)
    render_report.render(old, archive=True)
    render_methodology.main(DOCS, BENCH / "methodology-v1.md")
    print(d["verification"], total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "data/answers.jsonl")
    build(parser.parse_args().source)
