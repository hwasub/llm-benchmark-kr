"""Render the revised edition from validated records. Does not deploy or contact services."""

import argparse, csv, hashlib, json, shutil
from pathlib import Path
from collections import defaultdict
from statistics import mean
from protocol import *
from results import report
from metrics import compare_metrics
from selection import validate
from regrade import comparison
from common import ROOT, DOCS
from render_report import page, markdown, esc
from write_report import table
from style_results import notes
from aggregate import CATEGORIES

V = BENCH / "v2"


def dump(dest, data):
    dest.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")


def paper(title, body, links="", prefix=""):
    return page(title, body, "2026년 12월", prefix, links).replace(
        "style.css?v=20261220-25c",
        "style.css?v=dec-equal" if title == "T점수와 채점 비중" else "style.css?v=dec-astra63",
    )


def number(v):
    return f"{v:.2f}"


def judge_label(d, key):
    model = d["verification"]["judges"][key]
    return {
        "gpt-6-astra": "GPT-6 Astra",
        "gpt-6.3-astra": "GPT-6.3 Astra",
        "claude-fable-5-1": "Claude Fable 5.1",
    }.get(model, model)


def tables(d):
    g = d["scores"]["overall"]
    models = sorted(d["models"], key=g["combined"].get, reverse=True)
    paired = len(d["judges"]) == 2
    headings = [
        "모델",
        "원점수" if paired else "종합",
        "95% 하한",
        "95% 상한",
        judge_label(d, "astra") if paired else "Astra",
        "Fable",
        "채점자 평균 절대 차이" if paired else "Neon",
        "기준 충족률 (%)",
        "중대 오류율 (%)",
        "공통 지적률 (%)",
        "전체 입력",
        "출력",
        "일반 단가 기준 비용 USD",
        "기준 충족 답안",
        "충족 답안당 비용 USD",
        "1달러당 충족 답안",
        "90점 이상",
        "1달러당 90점 이상",
        "90점 판정 불일치 (건)" if paired else "재검토",
        "반복 차이",
        "만점률 (%)",
        "문항 제외 최저 순위",
        "문항 제외 최고 순위",
        *CATEGORIES.values(),
    ]
    data = []
    for m in models:
        u = d["cost"]["models"][m]
        r = d["reliability"][m]
        data.append(
            [
                d["names"][m],
                *(
                    round(v, 4)
                    for v in [
                        g["combined"][m],
                        *d["ci"][m],
                        g["astra"][m],
                        g["fable"][m],
                        r["judge_mae"] if paired else g["neon"][m],
                        r["success"],
                        r["critical"],
                        d["style"]["models"][m]["shared_rate"],
                    ]
                ),
                u["input"],
                u["output"],
                u["usd"],
                u["success"],
                u["per_success"],
                round(u["success"] / u["usd"], 2),
                u["qualifying"],
                round(u["per_dollar"], 2),
                r["split90"] if paired else r["reviewed"],
                round(r["repeat_mae"], 4),
                round(r["perfect"], 4),
                max(r["span"]),
                min(r["span"]),
                *[round(v[m], 4) for v in d["category_scores"]["combined"].values()],
            ]
        )
    if paired:
        for key, label in (("tscore", "T점수"), ("win", "상대 승률 (%)")):
            metric = d["metrics"][key]
            headings.extend([label, label + " 95% 하한", label + " 95% 상한"])
            for m, row in zip(models, data, strict=True):
                row.extend(round(x, 4) for x in [metric["scores"][m], *metric["ci"][m]])
    return headings, data


LABELS = {"prior": "기존 검증", "split": "교체 전 불일치", "control": "교체 전 일치 대조군"}


def verification_text(d):
    v = d["validation"]
    groups = v["groups"]
    cal = v["calibration"]
    lines = [
        "## Neon으로 다시 확인한 답안",
        "",
        "원점수에는 GPT-6.3 Astra와 Claude Fable 5.1의 점수를 절반씩 반영했습니다. Neon은 모델명과 기존 점수를 가린 상태에서 별도로 채점했습니다. 아래 표는 Neon까지 세 점수를 평균한다고 가정했을 때 90점 통과 여부가 달라지는 답안 수를 보여 줍니다. 중대 오류는 세 명 중 두 명 이상이 지적하는 경우로 다시 계산했습니다.",
        "",
        "Neon 검증 표본은 교체 전에 정했습니다. 먼저 확보한 2,110건 외에 GPT-6 Astra와 Fable의 90점 통과 여부나 중대 오류 판정이 갈린 697건과, 같은 79개 문항에서 두 판단이 일치한 답안 3건씩을 뽑았습니다. 불일치와 일치는 교체 당시의 표본 구분이며, 변화율은 GPT-6.3 Astra 기준으로 다시 계산했습니다. 표본마다 선정 방식이 달라 단순 합산한 비율을 전체에 적용할 수 없습니다.",
        "",
    ]
    lines += table(
        ["표본", "답안", "평균 점수 변화", "90점 판정 변화", "변화율", "중대 오류 판정 변화"],
        [
            [
                LABELS[k],
                g["n"],
                f"{g['shift']:+.2f}",
                g["pass_flip"],
                f"{100 * g['pass_flip'] / g['n']:.2f}%",
                g["critical_flip"],
            ]
            for k, g in groups.items()
        ],
    )
    lines += [
        "점수가 달라진 사례만으로 어느 쪽이 더 정확한지 알 수 없습니다. 두 채점자가 같은 오류를 놓칠 가능성이 있어 일치한 답안도 따로 살폈습니다.",
        "",
    ]
    lines += table(
        ["영역", *LABELS.values()],
        [[d["categories"][key], *[v["domains"][key][k] for k in LABELS]] for key in d["categories"]],
    )
    lines += [
        "## 같은 모델의 실행 환경 비교",
        "",
        f"기존 Neon API 채점과 구독 환경의 차이를 확인하기 위해 8개 영역에서 이미 공개한 답안 {cal['n']}개를 같은 순서로 다시 평가했습니다. 총점이 같았던 답안은 {cal['same']}개, 90점 판정이 바뀐 답안은 {cal['flips']}개입니다. 구독 환경에서 평균 {cal['delta']:+.2f}점의 변화가 있었고, 답안별 절대 차이의 평균은 {cal['mae']:.2f}점입니다. 반복 채점 자체에서 생기는 변동도 포함됩니다.",
        "",
    ]
    return lines


def audit(d, dest):
    paired = len(d["judges"]) == 2
    lines = ["## 채점자별 결과", ""]
    lines += table(
        [
            "채점자",
            "평균",
            "표준편차",
            "만점률",
            "중대 오류율",
            "90점 이상",
            "상대와 평균 절대 차이" if paired else "다른 두 명 평균과 절대 차이",
        ],
        [
            [
                judge_label(d, j),
                number(v["avg"]),
                number(v["sd"]),
                number(v["perfect"]) + "%",
                number(v["critical"]) + "%",
                v["pass90"],
                number(v["absolute"]),
            ]
            for j, v in d["judges"].items()
        ],
    )
    if paired and d.get("regrade"):
        change = d["regrade"]
        lines += [
            "## 채점자를 바꾸면 점수가 얼마나 달라지나요?",
            "",
            "답안과 순서, 채점 기준은 그대로 두고 GPT-6 Astra를 GPT-6.3 Astra로 교체했습니다. 아래는 Astra 단독 점수입니다. 답안 간 표준편차는 6,000개 답안에서, 모델 간 표준편차는 25개 모델의 평균 점수에서 계산했습니다.",
            "",
        ]
        lines += table(
            ["채점자", "평균", "답안 간 표준편차", "모델 간 표준편차", "만점 수", "Fable과 평균 절대차"],
            [
                [
                    label,
                    number(v["mean"]),
                    number(v["answer_sd"]),
                    number(v["model_sd"]),
                    v["perfect"],
                    number(v["fable_mae"]),
                ]
                for label, v in [("GPT-6 Astra", change["before"]), ("GPT-6.3 Astra", change["after"])]
            ],
        )
        lines += [
            f"점수가 달라진 답안은 {change['changed']:,}개이고 전체 답안의 평균 절대 차이는 {change['mae']:.2f}점입니다. Fable과 절반씩 합친 원점수로 90점 이상 여부가 바뀐 답안은 {change['combined_flips']:,}개입니다. 이 중 {change['fell_below_90']:,}개는 90점 미만으로 내려갔고 {change['reached_90']:,}개는 90점 이상으로 올라갔습니다. 같은 채점자를 다시 실행해도 차이가 생길 수 있습니다.",
            "",
            "GPT-6.3 Astra는 평가 대상에도 포함됩니다. 답안에 모델명을 표시하지 않았지만 자기 모델의 답안을 더 좋게 평가할 가능성이 있습니다. 같은 제공사의 채점자를 제외한 결과도 함께 확인하세요.",
            "",
        ]
    lines += ["## 일치도", ""]
    lines += [
        "모델별 종합 점수의 스피어만 순위 상관을 구할 때 동점에는 평균 순위를 썼습니다. 나머지 열은 같은 답안에 대한 판단을 비교합니다.",
        "",
    ]
    lines += table(
        ["조합", "순위 상관", "평균 절대 차이", "통과 판정 일치", "중대 오류 일치"],
        [
            [
                pair,
                round(v["rho"], 3),
                number(v["mae"]),
                number(v["pass90"]) + "%",
                number(v["critical"]) + "%",
            ]
            for pair, v in d["agreement"].items()
        ],
    )
    lines += [
        "## 중대 오류를 함께 발견했나요?",
        "",
        "모두 오류가 없다고 본 답안이 많으면 일치율이 높아집니다. 한 명 이상 오류를 지적한 답안 중 두 명 모두 지적한 건수를 비교했습니다. 같은 답안에서 서로 다른 오류를 짚었을 수도 있습니다.",
        "",
    ]
    if paired:
        flags = d["agreement"]["astra-fable"]["final_flags"]
        lines += [
            f"두 채점자 중 한 명 이상 중대 오류를 지적한 답안은 {flags['both'] + flags['one']:,}건입니다. 둘 다 지적한 답안은 {flags['both']:,}건, 한 명만 지적한 답안은 {flags['one']:,}건입니다.",
            "",
        ]
        if d.get("validation"):
            lines += verification_text(d)
    else:
        lines += table(
            [
                "조합",
                "최초 공동 / 전체 지적",
                "최종 공동 / 전체 지적",
                "최종 한 명만 지적",
                "최종 양쪽 모두 지적 없음",
            ],
            [
                [
                    pair,
                    *[
                        f"{f['both']} / {f['one'] + f['both']}"
                        for f in (v["initial_flags"], v["final_flags"])
                    ],
                    v["final_flags"]["one"],
                    v["final_flags"]["neither"],
                ]
                for pair, v in d["agreement"].items()
            ],
        )
    lines += [
        "## 날짜와 수치 대조",
        "",
        "일부 문항에서 답안에 있는 날짜·시각·금액·비율 표기를 따로 확인했습니다. 값이 맞아도 다른 대상에 붙였을 수 있고, 표기법에 따라 놓칠 수 있습니다. 이 검사는 점수에 영향을 주지 않습니다.",
        "",
    ]
    byid = {c["id"]: c for c in d["cases"]}
    lines += table(
        ["문항", "찾는 값", "모든 값이 나타난 답안", "확인할 답안"],
        [
            [
                byid[cid]["title"],
                " · ".join(row["expected"]),
                f"{row['n'] - len(row['absent'])} / {row['n']}",
                " · ".join(
                    f"[{d['names'][x['model']]} {x['repeat']}회](answers/{byid[cid]['category']}.html#{cid}-{x['model']}-{x['repeat']})"
                    for x in row["absent"]
                )
                or "—",
            ]
            for cid, row in d["numeric_screen"].items()
        ],
    )
    lines += [
        "## 여러 문항에서 반복된 표현",
        "",
        "요청문에 없는 네 단어가 연속해서 두 개 이상의 서로 다른 자료에 대한 답안에서 나타나는지 확인했습니다. 문장 부호와 줄바꿈에서 끊고, 같은 자료에 여러 번 나온 표현은 한 번으로 셉니다. 관용적인 표현도 포함되므로 감점하지 않습니다.",
        "",
    ]
    phrases = d["style"]["repeated"]
    if any(phrases.values()):
        lines += table(
            ["모델", "표현 수", "자주 나온 표현과 자료 수"],
            [
                [
                    d["names"][m],
                    len(v),
                    " · ".join(f"{p} ({n})" for p, n in sorted(v.items(), key=lambda pair: -pair[1])[:3])
                    or "—",
                ]
                for m, v in phrases.items()
            ],
        )
    else:
        lines += ["이 표본에서 조건에 맞는 반복 표현은 없었습니다.", ""]
    lines += ["## 채점자별 비용과 품질", ""]
    for j, v in d["judges"].items():
        lines += [
            f"**{judge_label(d, j)}**　" + " · ".join(d["names"][m] for m in v["frontier"]),
            "",
        ]
    lines += ["## 순서와 표현의 영향", ""]
    if d.get("experiment"):
        lines += [
            "각 영역의 첫 문항에서 무작위로 뽑은 답안 4개씩을 두 채점자에게 제시했습니다. 48개 답안에 대해 처음과 같은 순서로 다시 채점하거나, 순서를 뒤집거나, 한 개씩 따로 채점했습니다. 각 열은 첫 채점과의 평균 절대 점수 차이입니다. 같은 순서에서도 점수가 바뀔 수 있어 순서를 뒤집었을 때의 변동 전체를 순서 탓으로 볼 수 없습니다.",
            "",
        ]
        lines += table(
            ["채점자", "동일 조건 반복", "순서 반전", "단독 채점"],
            [
                [
                    judge_label(d, j),
                    *[number(v[k]["mean"]) for k in ["repeat", "reverse", "single"]],
                ]
                for j, v in d["experiment"].items()
            ],
        )
        if paired:
            old = d["regrade"]["previous_experiment"]
            current = d["experiment"]["astra"]
            changed = [sum(gap != 0 for gap in v["repeat"]["values"]) for v in (old, current)]
            lines += [
                f"같은 48개 답안을 같은 순서로 두 번 채점했을 때 평균 절대 차이는 [교체 전 GPT-6 Astra](https://github.com/hwasub/llm-benchmark-kr/blob/main/benchmark/v2/experiment-pilot.json)가 {old['repeat']['mean']:.2f}점, GPT-6.3 Astra가 {current['repeat']['mean']:.2f}점이었습니다. 두 번의 점수가 달랐던 답안은 각각 {changed[0]}개와 {changed[1]}개였습니다. 이 실험은 같은 답안을 다시 읽을 때 생기는 변동을 측정합니다. 48개 표본에서 관찰한 차이가 다른 답안에서도 나타날지는 알 수 없습니다.",
                "",
            ]
        lines += [
            "이 실험은 별도 표본으로 진행했으며 순위에 반영하지 않습니다. [조건별 점수와 차이](https://github.com/hwasub/llm-benchmark-kr/blob/main/benchmark/v2/experiment.json)를 공개합니다.",
            "",
        ]
        lines += [
            "안내문 6개에 대해 평이한 표현과 장문, 격식을 높인 표현을 비교했습니다. 양수이면 해당 변형의 평균 점수가 높습니다. 문체와 길이가 독립적으로 통제되지 않아 차이만으로 편향을 확정할 수 없습니다.",
            "",
        ]
        lines += table(
            ["채점자", "장문 − 원문", "격식체 − 원문"],
            [
                [judge_label(d, j), number(v["long"]["mean"]), number(v["formal"]["mean"])]
                for j, v in d["experiment"].items()
            ],
        )
    else:
        lines += ["추가 대조 실험은 별도로 검증합니다.", ""]
    lines += [
        "## 해석 범위",
        "",
        "채점자들의 일치 정도와 사람의 판단에 대한 정확도는 다릅니다. 동일 제공사를 뺀 결과에는 채점자의 엄격도와 모델 구성 차이도 반영됩니다.",
        "",
    ]
    body = markdown("\n".join(lines))[0]
    (dest / "reliability.html").write_text(
        paper(
            "채점 신뢰도",
            f'<article class="section report-body">{body}</article>',
            '<a href="./#audit">비교표 ↗</a>',
        )
    )
    return lines


def write_reports(d, dest):
    v = d["verification"]
    names = d["names"]
    h, rows = tables(d)
    paired = len(d["judges"]) == 2
    with (dest / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(h)
        writer.writerows(rows)
    stats = audit(d, dest)
    lines = [
        "## 종합 결과",
        "",
        f"{v['models']}개 모델 · {v['cases']}문항 · {v['answers']:,}개 답안"
        + ("" if paired else f" · {v['reviewed']:,}개 재검토"),
        "",
    ]
    if paired:
        lines += [
            f'{judge_label(d, "astra")}와 {judge_label(d, "fable")}이 모든 답안을 채점했습니다. 원점수는 두 점수를 그대로 평균하고, T점수는 채점자별로 표준화한 점수를 50%씩 반영해 평균 50, 표준편차 10으로 환산합니다. [T점수 계산 예시](https://hwasub.github.io/llm-benchmark-kr/score-guide.html)',
            "",
            "상대 승률은 같은 문항에서 다른 24개 모델의 답안과 비교한 결과입니다. 동점을 0.5승으로 계산하고 두 채점자의 승률을 평균합니다.",
            "",
        ]
        lines += table(
            ["모델", "T점수", "95% 구간", "상대 승률", "95% 구간", "원점수"],
            [
                [
                    r[0],
                    number(r[-6]),
                    f"{r[-5]:.2f}–{r[-4]:.2f}",
                    f"{r[-3]:.2f}%",
                    f"{r[-2]:.2f}–{r[-1]:.2f}%",
                    number(r[1]),
                ]
                for r in sorted(rows, key=lambda x: -x[-6])
            ],
        )
        lines += ["## 원점수와 채점자별 결과", ""]
    lines += table(h[:10], [[r[0], *[number(x) for x in r[1:10]]] for r in rows])
    lines += [
        "## 비용과 기준 충족 답안",
        "",
        "공식 일반 입력 단가에 모든 입력 토큰을 한 번씩 반영합니다. 추론을 포함한 출력과 사용량이 확인된 생성 재시도를 합산했습니다. 금액은 미국 달러 기준입니다.",
        "",
    ]
    lines += table(
        ["모델", "입력", "출력", "달러", "기준 충족 답안", "충족 답안당 달러", "1달러당 충족 답안"],
        [
            [r[0], r[10], r[11], f"{r[12]:.6f}", r[13], f"{r[14]:.7f}" if r[14] else "—", r[15]]
            for r in rows
        ],
    )
    lines += ["## 영역별 점수", ""] + table(
        ["모델", *CATEGORIES.values()], [[r[0], *[number(x) for x in r[23:35]]] for r in rows]
    )
    lines += ["## 반복과 순위 변동", ""] + table(
        [
            "모델",
            "90점 판정 불일치" if paired else "재검토 건수",
            "반복 차이",
            "만점률 (%)",
            "한 문항 제외 순위",
        ],
        [
            [
                r[0],
                r[18],
                number(r[19]),
                number(r[20]),
                f"{r[22]}~{r[21]}",
            ]
            for r in rows
        ],
    )
    lines += ["## 문체 점검", ""]
    if paired:
        lines += [
            "별도 문체 점검은 기존 GPT-6 Astra와 Claude Fable 5.1의 검토 기록이 모든 모델에 있는 69문항만 비교했습니다. 모델당 138개 답안입니다. 문체 지적은 점수에 반영하지 않았습니다.",
            "",
        ]
    lines += table(
        [
            "모델",
            "GPT-6 Astra" if paired else "Astra",
            "Fable",
            "두 검토자",
            "공통 지적",
            "1천 자당",
            "지적 여부 일치",
        ],
        [
            [
                names[m],
                s["astra"],
                s["fable"],
                s["both"],
                s["shared"],
                number(s["per_1000"]),
                number(s["agreement"]) + "%",
            ]
            for m in sorted(names, key=d["scores"]["overall"]["combined"].get, reverse=True)
            for s in [d["style"]["models"][m]]
        ],
    )
    lines += stats
    lines += [
        "## 모델 간 원점수 차이" if paired else "## 모델 간 점수 차이",
        "",
        "쌍별 95% 구간과 Holm 보정 p값을 표시합니다. 보정은 전체 모델 쌍에 적용했습니다.",
        "",
    ]
    lines += table(
        ["앞 모델", "뒤 모델", "평균 차이", "하한", "상한", "보정 p"],
        [
            [
                names[a],
                names[b],
                number(d["common_case_scores"][a] - d["common_case_scores"][b]),
                *[number(x) for x in bounds],
                round(d["adjusted_p"][pair], 5),
            ]
            for pair, bounds in d["pairwise_ci"].items()
            for a, b in [pair.split("-")]
        ],
    )
    body, headings = markdown("\n".join(lines))
    contents = "".join(f'<li><a href="#{a}">{esc(t)}</a></li>' for level, t, a in headings)
    route = dest / "answers"
    route.mkdir(exist_ok=True)
    bycase = defaultdict(list)
    for s in d["samples"]:
        bycase[s["case_id"]].append(s)
    links = []
    md = ["# 한국어 LLM 비교평가 · 2026년 12월", "", *lines, "## 문항별 답안", ""]
    for category, title in d["categories"].items():
        cases = [c for c in d["cases"] if c["category"] == category]
        parts = []
        for c in cases:
            cid = c["id"]
            links.append(
                f'<li><a href="answers/{category}.html#{cid}">{title} · {esc(c["title"])}</a></li>'
            )
            parts.append(
                f'<section id="{cid}" class="section appendix-case"><h3>{esc(c["title"])}</h3><p>{c["tier"]} 문항</p>'
            )
            md += ["### " + title + " · " + c["title"], ""]
            for i, prompt in enumerate([c["prompt"], *c["turns"]], 1):
                parts.append(f'<h4>{i}턴 요청</h4><p class="output prompt-text">{esc(prompt)}</p>')
                md += [f"**{i}턴 요청**", "", prompt, ""]
            parts.append("<ul>" + "".join("<li>" + esc(ch) + "</li>" for ch in c["checks"]) + "</ul>")
            md += ["- " + ch for ch in c["checks"]] + [""]
            for s in sorted(bycase[cid], key=lambda x: (x["model"], x["repeat"])):
                key = f"{cid}-{s['model']}-{s['repeat']}"
                head = f"{names[s['model']]} · {s['repeat']}회 · {number(s['combined'])}점"
                desc = (
                    ("기준 충족 답안" if s["success"] else "기준 미달")
                    + " · 자동 검사 "
                    + (" / ".join(s["checks"]["errors"]) or "통과")
                )
                parts.append(
                    f'<article id="{key}" class="result-unit"><h4>{esc(head)}</h4><p>{esc(desc)}</p>'
                )
                md += ["#### " + head, "", desc, ""]
                for t in s["turns"]:
                    parts.append(
                        '<pre class="output answer-text">'
                        + re.sub(
                            r"[ \t]+$",
                            lambda m: "".join(f"&#{ord(x)};" for x in m[0]),
                            esc(t["text"]),
                            flags=re.M,
                        )
                        + "</pre>"
                    )
                    fence = "`" * max(
                        3, 1 + max((len(x) for x in re.findall(r"`+", t["text"])), default=0)
                    )
                    # Trim trailing blanks in the Markdown view only. HTML and JSON retain the original text.
                    md += [fence, re.sub(r"[ \t]+$", "", t["text"], flags=re.M), fence, ""]
                for j, g in s["grades"].items():
                    text = (
                        f"{judge_label(d, j)} · {number(g['total'])}점 · "
                        + " / ".join(map(str, g["scores"]))
                        + "　"
                        + g["reason"]
                    )
                    if g["critical"]:
                        text += "　중대 오류 " + g["critical"]
                    if g["reviewed"]:
                        text += f"　최초 {number(g['initial_total'])}점"
                    parts.append('<p class="judge-rationale">' + esc(text) + "</p>")
                    md += [esc(text), ""]
                if s.get("neon"):
                    n = s["neon"]
                    line = (
                        f"Neon 독립 검증 · {LABELS[n['cohort']]} · {n['total']:.2f}점　"
                        + n["reason"]
                        + ("　중대 오류 " + n["critical"] if n["critical"] else "")
                    )
                    parts.append('<p class="small">' + esc(line) + "</p>")
                    md += [esc(line), ""]
                for note in notes(s, astra_label="GPT-6 Astra") if s.get("style") else ["문체 미점검"]:
                    parts.append('<p class="small">' + esc(note) + "</p>")
                    md += [esc(note), ""]
                parts.append("</article>")
            parts.append("</section>")
        (route / (category + ".html")).write_text(
            paper(
                title, "".join(parts), '<a href="../report.html#appendix">문항 목록 ↗</a>', prefix="../"
            )
        )
    (dest / "report.md").write_text("\n".join(md) + "\n")
    html = f'<section class="section report-toc"><h2>목차</h2><ol>{contents}<li><a href="#appendix">문항별 답안</a></li></ol></section><article class="section report-body">{body}</article><section class="section" id="appendix"><h2>문항별 답안과 채점 근거</h2><ol class="case-toc">{"".join(links)}</ol></section>'
    (dest / "report.html").write_text(
        paper(
            "한국어 LLM 비교평가",
            html,
            '<a href="#appendix">문항별 답안 ↓</a><a href="results.csv" download>CSV ↓</a><a href="report.json" download>JSON ↓</a>',
        )
    )


def write_score_guide(d, dest):
    body = (V / "score-guide.html").read_text()
    labels = ["한국어 자연스러움", "정확성과 충실성", "구성", "문체", "지시 준수"]
    dimensions = []
    judges = ("astra", "fable")
    for i, label in enumerate(labels):
        averages = [mean(s["grades"][j]["scores"][i] for s in d["samples"]) for j in judges]
        dimensions.append(
            f"<tr><th scope='row'>{label}</th><td>{averages[0]:.3f}</td><td>{averages[1]:.3f}</td></tr>"
        )
    metric = d["metrics"]
    calibration = metric["calibration"]
    assert calibration["weights"] == {"astra": 0.5, "fable": 0.5}
    scale = calibration["judges"]
    final = calibration["combined"]
    t = metric["tscore"]["scores"]
    options, examples = [], []
    for m in sorted(d["models"], key=t.get, reverse=True):
        x = {j: d["scores"]["overall"][j][m] for j in judges}
        z = {j: (x[j] - scale[j]["mean"]) / scale[j]["sd"] for j in judges}
        weighted = sum(calibration["weights"][j] * z[j] for j in judges)
        last_z = (weighted - final["mean"]) / final["sd"]
        options.append(
            f'<option value="{esc(m)}"{" selected" if m == "luna6" else ""}>{esc(d["names"][m])}</option>'
        )
        examples.append(f"""<div data-example="{esc(m)}"{" hidden" if m != "luna6" else ""}><dl>
        <div><dt>원점수</dt><dd>({x["astra"]:.4f} + {x["fable"]:.4f}) ÷ 2 ≈ {d["scores"]["overall"]["combined"][m]:.2f}</dd></div>
        <div><dt>Astra 표준점수</dt><dd>({x["astra"]:.4f} − {scale["astra"]["mean"]:.4f}) ÷ {scale["astra"]["sd"]:.4f} ≈ {z["astra"]:.3f}</dd></div>
        <div><dt>Fable 표준점수</dt><dd>({x["fable"]:.4f} − {scale["fable"]["mean"]:.4f}) ÷ {scale["fable"]["sd"]:.4f} ≈ {z["fable"]:.3f}</dd></div>
        <div><dt>두 표준점수의 평균</dt><dd>(({z["astra"]:.3f}) + ({z["fable"]:.3f})) ÷ 2 ≈ {weighted:.3f}</dd></div>
        <div><dt>평균의 표준화</dt><dd>({weighted:.3f} − {final["mean"]:.0f}) ÷ {final["sd"]:.4f} ≈ {last_z:.4f}</dd></div>
        <div><dt>T점수</dt><dd>50 + 10 × ({last_z:.4f}) ≈ {t[m]:.2f}</dd></div>
        </dl></div>""")
    width = max(s["sd"] for s in scale.values())
    for judge in judges:
        body = body.replace(f"__{judge}_weight__", f'{calibration["weights"][judge]:.0%}')
        for key in ("mean", "sd"):
            body = body.replace(f"__{judge}_{key}__", number(scale[judge][key]))
        body = body.replace(f"__{judge}_width__", number(100 * scale[judge]["sd"] / width))
    body = (
        body.replace("__DIMENSIONS__", "".join(dimensions))
        .replace("__OPTIONS__", "".join(options))
        .replace("__EXAMPLES__", "".join(examples))
    )
    (dest / "score-guide.html").write_text(
        paper(
            "T점수와 채점 비중",
            body,
            '<a href="./#rank">모델 순위 ↗</a><a href="#worked-model">계산 예시 ↓</a>',
        )
    )


def render(d, dest):
    dest.mkdir(parents=True, exist_ok=True)
    for p in (V / "web").iterdir():
        if p.is_file():
            shutil.copyfile(p, dest / p.name)
    dump(dest / "report.json", d)
    dump(dest / "summary.json", {k: v for k, v in d.items() if k != "samples"})
    if d["verification"].get("edition") == "pilot":
        shutil.copyfile(V / "pilot-template.html", dest / "index.html")
        dump(dest / "samples.json", d["samples"])
    else:
        (dest / "answers").mkdir(exist_ok=True)
        for cat in d["categories"]:
            dump(dest / "answers" / (cat + ".json"), [s for s in d["samples"] if s["category"] == cat])
        dump(
            dest / "evidence.json",
            [
                {k: s[k] for k in ("case_id", "model", "repeat", "style")}
                for s in d["samples"]
                if s.get("matched_style") and (s["style"]["astra"] or s["style"]["fable"])
            ],
        )
    save(dest / "verification.json", d["verification"])
    save(dest / "cases.json", d["cases"])
    write_reports(d, dest)
    if "metrics" in d:
        write_score_guide(d, dest)
    body = (
        ""
        if d["verification"].get("edition") == "pilot"
        else markdown(
            (ROOT / "METHODOLOGY.md")
            .read_text()
            .replace("](https://hwasub.github.io/llm-benchmark-kr/", "](")
        )[0]
    )
    (dest / "methodology.html").write_text(
        paper(
            "평가 방법",
            f'<article class="section report-body">{body}</article>',
            '<a href="cases.json">문항</a><a href="rubric.json">채점표</a><a href="style-guide.html">문체 기준</a><a href="reliability.html">채점 신뢰도</a>',
        )
    )


def build(source, dest):
    if not __debug__:
        raise RuntimeError("Validation requires assertions")
    path = V / "cases.json"
    manifest = read(V / "manifest.json")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest["sha256"]
    cases = read(path)
    rows = [json.loads(s) for s in source.read_text().splitlines()]
    assert len(cases) == 120 and len(rows) == 6000
    result = report(cases, rows, paired=True)
    result["regrade"] = comparison({c["id"]: c for c in cases}, rows, result["samples"])
    result["metrics"] = compare_metrics(result, read(V / "reference-models.json"))
    result["validation"] = validate({c["id"]: c for c in cases}, rows, result["samples"])
    result["verification"].update(
        edition="2026-12",
        style_judges=LOCAL,
        neon_selection_judges=LOCAL,
        prompt_batches=831,
        neon={k: x["n"] for k, x in result["validation"]["groups"].items()},
        style_matched=result["style"]["overall"]["completed"],
    )
    assert result["verification"]["turns"] == 7000 and result["verification"]["style_matched"] == 3450
    result["verification"].update(
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(), cases_sha256=manifest["sha256"]
    )
    result["experiment"] = read(V / "experiment.json")
    previous = read(V / "experiment-pilot.json")
    assert previous["fable"] == result["experiment"]["fable"]
    result["regrade"]["previous_experiment"] = previous["astra"]
    render(result, dest)
    print(result["verification"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=ROOT / "data/v2/answers.jsonl")
    p.add_argument("--dest", type=Path, default=DOCS)
    a = p.parse_args()
    build(a.source, a.dest)
