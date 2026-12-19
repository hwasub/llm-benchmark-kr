"""Self-contained case explanations and verbatim Markdown evidence.

Only recorded outputs and judge findings are used; this does not regrade answers.
"""

import re

from style_results import notes

APPENDIX_MARKER = "## 부록 · 문항별 답안과 채점 근거"


def literal(text):
    fence = "`" * max(3, max((len(x) + 1 for x in re.findall(r"`+", text)), default=3))
    return f"{fence}text\n{text}\n{fence}"


def appendix_markdown(data):
    units = len(data["samples"]) + len(data["failures"])
    turns = sum(len(s["turns"]) for s in data["samples"])
    parts = [
        APPENDIX_MARKER,
        "",
        f"{len(data['cases'])}개 문항의 프롬프트, {units}개 평가 단위와 완료된 {turns}개 응답 턴을 모두 수록한다. 출력은 수정하거나 생략하지 않았다. 차원 점수는 한국어·충실성·구성·문체·지시 준수 순서로 각각 0~5점이며, 총점은 영역별 가중치로 100점 환산한다. 두 채점자의 총점 평균이 응답 점수다.",
        "",
    ]
    lookup = {(s["case_id"], s["model"], s["repeat"]): s for s in data["samples"]}
    for case in data["cases"]:
        parts += [
            f"### {data['categories'][case['category']]} — {case['title']} ({case['id']})",
            "",
            "**요청 전문**",
            "",
            literal(case["prompt"]),
            "",
            "**평가 조건**",
            "",
        ]
        parts += ["- " + check for check in case["checks"]]
        for model in data["models"]:
            for repeat in [1, 2]:
                parts += [f"#### {data['names'][model]} · 반복 {repeat}", ""]
                sample = lookup.get((case["id"], model, repeat))
                if sample is None:
                    failure = next(
                        f
                        for f in data["failures"]
                        if (f["case_id"], f["model"], f["repeat"]) == (case["id"], model, repeat)
                    )
                    parts += [
                        "최종 실패. 완료된 응답이 없어 품질 채점에서 제외했으며 실패=0점 지표에는 포함했다. "
                        + " → ".join(failure["reasons"]),
                        "",
                    ]
                    continue
                parts += [f"두 채점자 평균: **{sample['combined']:.1f}점**.", ""]
                if "usage" in sample:
                    u = sample["usage"]
                    parts += [
                        f"입력 {u['input']:,}토큰 · 출력 {u['output']:,}토큰 · 환산 비용 ${u['usd']:.6f} (재시도 포함)",
                        "",
                    ]
                for n, turn in enumerate(sample["turns"], 1):
                    if n > 1:
                        parts += [f"**{n}턴 추가 요청 전문**", "", literal(turn["prompt"]), ""]
                    parts += [f"**{n}턴 응답 전문**", "", literal(turn["text"]), ""]
                for judge, label in [("astra", "Astra"), ("fable", "Fable")]:
                    g = sample["grades"][judge]
                    parts += [
                        f"**{label}: {g['total']:.1f}점** · 차원 점수: "
                        + " / ".join(map(str, g["scores"])),
                        "",
                        "강점: " + g["strengths"],
                        "",
                        "감점 근거: " + g["weaknesses"],
                        "",
                        "중대 오류 판단: " + (" / ".join(g["critical_errors"]) or "없음"),
                        "",
                    ]
                    if g["reviewed"]:
                        parts += [
                            "독립 재검토 반영. 최초 차원 점수: "
                            + " / ".join(map(str, g["initial_scores"]))
                            + ".",
                            "",
                        ]
                    if g.get("instruction_cap_applied"):
                        parts += ["지시 준수 점수에 사전 정의된 분량 상한 감점을 적용했다.", ""]
                if sample.get("style"):
                    remarks = list(notes(sample))
                    parts += [
                        "**문체 점검**",
                        "",
                        literal("\n".join(remarks)) if remarks else "두 검토자 모두 지적 없음",
                        "",
                    ]
    return "\n".join(parts)
