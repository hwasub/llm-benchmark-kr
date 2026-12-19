"""Hierarchical aggregation with stratified and paired bootstrap intervals."""

import random
import statistics

from common import metrics

CATEGORIES = dict(
    zip(
        [
            "general",
            "en",
            "ja",
            "literary",
            "academic",
            "news",
            "summary",
            "editing",
            "communication",
            "teaching",
            "dialogue",
            "localization",
        ],
        [
            "일반 작문",
            "영어→한국어",
            "일본어→한국어",
            "문학",
            "학술",
            "기사·사설",
            "요약·정보 추출",
            "교정·퇴고",
            "관계 소통",
            "설명·교육",
            "다회차 대화",
            "현지화",
        ],
    )
)
PROFILES = {
    "overall": {"label": "전반적인 한국어", "categories": list(CATEGORIES)},
    "work": {
        "label": "일상·업무 보조",
        "categories": ["general", "summary", "editing", "communication", "dialogue"],
    },
    "translation": {"label": "번역·현지화", "categories": ["en", "ja", "localization"]},
    "creative": {"label": "창작·출판", "categories": ["general", "literary", "editing"]},
    "learning": {"label": "학습·연구", "categories": ["teaching", "academic", "summary"]},
    "public": {
        "label": "보도·공공 소통",
        "categories": ["news", "summary", "communication", "localization"],
    },
}
for p in PROFILES.values():
    p["description"] = "동일 비중: " + ", ".join(CATEGORIES[c] for c in p["categories"])


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def statistics_report(ss, cases, records_all, MODELS, NAMES):
    assert len(records_all) == len(cases) * 2 * len(MODELS)
    assert len(ss) == sum(d["status"] == "completed" for d in records_all)
    by = {}
    for j in ["astra", "fable", "combined"]:
        by[j] = {
            c: {
                m: mean(
                    [
                        mean(
                            [
                                s["combined"] if j == "combined" else s["grades"][j]["total"]
                                for s in ss
                                if s["case_id"] == case["id"] and s["model"] == m
                            ]
                        )
                        for case in cases
                        if case["category"] == c
                    ]
                )
                for m in MODELS
            }
            for c in CATEGORIES
        }
    scores = {
        p: {j: {m: mean([by[j][c][m] for c in profile["categories"]]) for m in MODELS} for j in by}
        for p, profile in PROFILES.items()
    }
    # Conditional quality CI: stratify within each model's observed cases.
    cells = {
        (c["id"], m): mean([s["combined"] for s in ss if s["case_id"] == c["id"] and s["model"] == m])
        for c in cases
        for m in MODELS
    }
    rng = random.Random(20260905)
    boot = {m: [] for m in MODELS}
    groups = [[c["id"] for c in cases if c["category"] == cat] for cat in CATEGORIES]
    valid = {m: [[cid for cid in g if cells[cid, m] is not None] for g in groups] for m in MODELS}
    assert all(all(g for g in valid[m]) for m in MODELS), "A category has no completed cases"
    for _ in range(5000):
        for m in MODELS:
            boot[m].append(mean([mean([cells[rng.choice(g), m] for _ in g]) for g in valid[m]]))

    def ci(xs):
        xs = sorted(xs)
        return [xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs))]]

    cis = {m: ci(boot[m]) for m in MODELS}
    rank = sorted(MODELS, key=lambda m: scores["overall"]["combined"][m], reverse=True)
    # Paired analysis across common cases.
    common_groups = [
        [cid for cid in g if all(cells[cid, m] is not None for m in MODELS)] for g in groups
    ]
    assert all(common_groups)
    common_scores = {
        m: mean([mean([cells[cid, m] for cid in g]) for g in common_groups]) for m in MODELS
    }
    common_boot = {m: [] for m in MODELS}
    rng = random.Random(20260905)
    for _ in range(5000):
        selected = [[rng.choice(g) for _ in g] for g in common_groups]
        for m in MODELS:
            common_boot[m].append(mean([mean([cells[cid, m] for cid in g]) for g in selected]))
    pairci = {
        f"{a}-{b}": ci([x - y for x, y in zip(common_boot[a], common_boot[b])])
        for i, a in enumerate(rank)
        for b in rank[i + 1 :]
    }
    common_case_count = sum(map(len, common_groups))
    content_case = {
        (c["id"], m): mean(
            [
                mean([s["grades"][j]["content_total"] for j in ["astra", "fable"]])
                for s in ss
                if s["case_id"] == c["id"] and s["model"] == m
            ]
        )
        for c in cases
        for m in MODELS
    }
    reliability = {}
    for m in MODELS:
        rows = [s for s in ss if s["model"] == m]
        diff = [abs(s["grades"]["astra"]["total"] - s["grades"]["fable"]["total"]) for s in rows]
        repeatdiff = [
            abs(
                next(s["combined"] for s in rows if s["case_id"] == c["id"] and s["repeat"] == 1)
                - next(s["combined"] for s in rows if s["case_id"] == c["id"] and s["repeat"] == 2)
            )
            for c in cases
            if sum(s["case_id"] == c["id"] for s in rows) == 2
        ]
        records = [d for d in records_all if d["model"] == m]
        all_records = records
        attempts = [a for d in all_records for t in d["turns"] for a in t["attempts"]]
        elapsed = [
            t["attempts"][t["selected_attempt"]]["elapsed_seconds"]
            for d in records
            for t in d["turns"]
            if t["selected_attempt"] is not None
        ]
        lengthchecks = []

        cm = {c["id"]: c for c in cases}
        for d in records:
            if d["status"] == "completed" and cm[d["case_id"]]["length"] and len(d["turns"]) == 1:
                lengthchecks.append(metrics(cm[d["case_id"]], d["turns"][0]["text"])["length_ok"])
        reliability[m] = {
            "completed_units": len(rows),
            "failure_zero_score": sum(s["combined"] for s in rows) / (len(cases) * 2),
            "judge_mae": mean(diff),
            "repeat_mae": mean(repeatdiff),
            "repeat_pairs": len(repeatdiff),
            "attempts": len(attempts),
            "retries": len(attempts)
            - len(
                {(d["case_id"], d["repeat"], i) for d in all_records for i, t in enumerate(d["turns"])}
            ),
            "failed_units": sum(d["status"] != "completed" for d in records),
            "median_response_seconds": statistics.median(elapsed),
            "length_pass_rate": mean(lengthchecks) * 100,
            "length_checked": len(lengthchecks),
            "critical_by_judge": {
                j: sum(bool(s["grades"][j]["critical_errors"]) for s in rows) for j in ["astra", "fable"]
            },
            "content_score": mean(
                [
                    mean([content_case[c["id"], m] for c in cases if c["category"] == cat])
                    for cat in CATEGORIES
                ]
            ),
            "reviewed": sum(any(s["grades"][j]["reviewed"] for j in ["astra", "fable"]) for s in rows),
        }
    top_ci = pairci[f"{rank[0]}-{rank[1]}"]
    conclusion = f"완료 답안의 품질 평균은 {NAMES[rank[0]]} {scores['overall']['combined'][rank[0]]:.1f}점, {NAMES[rank[1]]} {scores['overall']['combined'][rank[1]]:.1f}점입니다. "
    if top_ci[0] <= 0 <= top_ci[1]:
        conclusion += f"공통 문항에서 두 모델 간 차이의 95% 구간({top_ci[0]:.1f}~{top_ci[1]:.1f}점)에 0이 포함되어 우열을 분명하게 가리기 어렵습니다. "
    conclusion += "용도별 점수와 실제 답안도 함께 살펴보세요."
    failures = [
        {
            "case_id": d["case_id"],
            "model": d["model"],
            "repeat": d["repeat"],
            "reasons": [a.get("error") or a.get("finish") for t in d["turns"] for a in t["attempts"]],
        }
        for d in records_all
        if d["status"] == "failed"
    ]
    report = {
        "failures": failures,
        "models": MODELS,
        "names": NAMES,
        "categories": CATEGORIES,
        "profiles": PROFILES,
        "scores": scores,
        "category_scores": by,
        "ci": cis,
        "pairwise_ci": pairci,
        "common_case_count": common_case_count,
        "common_case_scores": common_scores,
        "reliability": reliability,
        "conclusion": conclusion,
        "cases": cases,
        "samples": ss,
    }
    return report
