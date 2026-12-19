"""Generate Markdown and standalone report sections from the same totals."""

from common import DOCS
from report_details import appendix_markdown


def table(headers, rows):
    def line(row):
        return "|" + "|".join(str(x) for x in row) + "|"

    return [line(headers), line(["---"] + ["---:"] * (len(headers) - 1)), *map(line, rows), ""]


def overview(d):
    names = d["names"]
    score = d["scores"]["overall"]
    rank = sorted(names, key=score["combined"].get, reverse=True)
    lines = ["## 종합 결과", ""]
    lines += table(
        ["모델", "종합", "95% 구간", "Astra", "Fable", "완료"],
        [
            [
                names[m],
                f"{score['combined'][m]:.2f}",
                "–".join(f"{v:.2f}" for v in d["ci"][m]),
                f"{score['astra'][m]:.2f}",
                f"{score['fable'][m]:.2f}",
                str(d["reliability"][m]["completed_units"]) + "/72",
            ]
            for m in rank
        ],
    )
    lines += ["## 영역별 점수", ""]
    lines += table(
        ["모델", *d["categories"].values()],
        [[names[m], *[f"{v[m]:.1f}" for v in d["category_scores"]["combined"].values()]] for m in rank],
    )
    lines += ["## 용도별 점수", ""]
    profiles = [p for p in d["profiles"] if p != "overall"]
    lines += table(
        ["모델", *[d["profiles"][p]["label"] for p in profiles]],
        [[names[m], *[f"{d['scores'][p]['combined'][m]:.1f}" for p in profiles]] for m in rank],
    )
    if "cost" not in d:
        return lines
    cost = d["cost"]
    total = cost["total"]
    lines += [
        "## 토큰과 비용 효율",
        "",
        f"입력 {total['input']:,}토큰과 출력 {total['output']:,}토큰의 API 환산액은 ${total['usd']:.2f}입니다. 재시도를 포함한 생성 비용으로, 실제 결제액과 다를 수 있습니다.",
        "",
        "두 채점자의 평균이 90점 이상인 답안 수를 각 모델의 총비용으로 나눴습니다. 캐시 적중분은 입력에 포함됩니다.",
        "",
    ]
    lines += table(
        ["모델", "입력", "캐시 적중", "출력", "비용", "완료 건당", "90점 이상", "1달러당"],
        [
            [
                names[m],
                f"{u['input']:,}",
                f"{u['cached_input']:,}",
                f"{u['output']:,}",
                f"${u['usd']:.4f}",
                f"${u['per_answer']:.6f}",
                u["qualifying"],
                f"{u['per_dollar']:,.1f}",
            ]
            for m, u in sorted(cost["models"].items(), key=lambda item: -item[1]["per_dollar"])
        ],
    )
    lines += [
        "## 문체 점검",
        "",
        "두 검토자가 같은 규칙과 같은 구절을 지적한 답안은 공통 지적으로 집계했습니다. [AI Slop 판단 기준](style-guide.html)에서 예시를 확인하세요.",
        "",
    ]
    lines += table(
        ["모델", "Astra 지적", "Fable 지적", "둘 다 지적", "공통 지적"],
        [
            [names[m], v["astra"], v["fable"], v["both"], v["shared"]]
            for m, v in d["style"]["models"].items()
        ],
    )
    lines += ["## 일관성", "", "두 번의 생성 간 차이와 채점자 간 차이는 각각 절댓값의 평균입니다.", ""]
    lines += table(
        ["모델", "반복 차이", "채점자 차이", "분량 준수", "재검토"],
        [
            [
                names[m],
                f"{u['repeat_mae']:.2f}",
                f"{u['judge_mae']:.2f}",
                f"{u['length_pass_rate']:.1f}%",
                u["reviewed"],
            ]
            for m, u in d["reliability"].items()
        ],
    )
    lines += [
        "## 모델 간 점수 차이",
        "",
        "공통 문항을 영역별로 5,000회 재표집했습니다. 95% 구간에 0이 포함되면 두 모델의 차이를 뚜렷하게 구분하기 어렵습니다. [평가 방법](methodology.html)",
        "",
    ]
    lines += table(
        ["앞 모델", "뒤 모델", "차이", "95% 하한", "95% 상한"],
        [
            [
                names[a],
                names[b],
                f"{score['combined'][a] - score['combined'][b]:.2f}",
                f"{bounds[0]:.2f}",
                f"{bounds[1]:.2f}",
            ]
            for pair, bounds in d["pairwise_ci"].items()
            for a, b in [pair.split("-")]
        ],
    )
    return lines


def write(d):
    sections = overview(d)
    (DOCS / "report.md").write_text(
        "\n".join(["# 한국어 LLM 비교평가 · 2026년 12월", "", *sections, appendix_markdown(d)]) + "\n"
    )
