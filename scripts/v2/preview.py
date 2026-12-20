"""Build the public pilot only from complete matched groups. No official rankings are replaced."""

import argparse, hashlib, json, re, shutil
from pathlib import Path
from collections import Counter
from protocol import *
from common import ROOT, DOCS
from collect import collect, PILOT
import results
from publish import render, V

DEST = DOCS / "2026-12-v2-preview"
SOURCE = ROOT / "data/v2/pilot.jsonl"


def export(path):
    cases = read(path)
    assert len(cases) == 24 and all(c["tier"] in ("일반", "고난도") for c in cases)
    rows = list(collect(cases, "pilot", True))
    n = Counter(r["case_id"] for r in rows)
    rows = [r for r in rows if n[r["case_id"]] == 2 * len(PILOT)]
    rows.sort(key=lambda r: (r["case_id"], r["model"], r["repeat"]))
    SOURCE.parent.mkdir(exist_ok=True, parents=True)
    SOURCE.write_text(
        "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)
    )
    shutil.copyfile(path, V / "pilot.json")


def build():
    cases = read(V / "pilot.json")
    rows = [json.loads(s) for s in SOURCE.read_text().splitlines()]
    matched = {r["case_id"] for r in rows}
    subset = [c for c in cases if c["id"] in matched]
    assert {c["category"] for c in subset} == set(results.CATEGORIES)
    models = results.MODELS
    try:
        results.MODELS = {m: models[m] for m in PILOT}
        d = results.report(subset, rows)
    finally:
        results.MODELS = models
    d["verification"].update(edition="pilot", sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest())
    d["cost"]["pricing"]["rates"] = {m: d["cost"]["pricing"]["rates"][m] for m in PILOT}
    d["experiment"] = read(V / "experiment.json")
    n = len(subset)
    num = 2 * n
    missing = " · ".join(c["title"] for c in cases if c["id"] not in matched)
    render(d, DEST)
    summary = f"예비 평가 24문항 중 8개 모델의 생성과 검토가 모두 끝난 {n}문항을 비교합니다."
    notice = summary + (f" 제외한 문항은 ‘{missing}’입니다." if missing else "")
    for p in [*DEST.glob("*.html"), *(DEST / "answers").glob("*.html")]:
        t = p.read_text().replace("개정판", "개정판 예비 평가").replace("20261220-25c", "dec-v2")
        t = (
            t.replace("25개 언어 모델", "8개 언어 모델")
            .replace("<b>25</b>", "<b>8</b>")
            .replace("<b>120</b>", f"<b>{n}</b>")
            .replace("<b>6,000</b>", f"<b>{len(rows)}</b>")
            .replace("240개 답안", f"{num}개 답안")
            .replace("모델 25종", "모델 8종")
            .replace("영역마다 10문항, ", "")
            .replace("전체 300쌍", "전체 28쌍")
        )
        t = (
            t.replace('href="style-guide.html"', 'href="../style-guide.html"')
            .replace('href="panel.html"', 'href="../panel.html"')
            .replace('href="2026-12-v1/"', 'href="../2026-12-v1/"')
            .replace('href="2026-09/"', 'href="../2026-09/"')
        )
        if p.name == "index.html":
            t = re.sub(r'<p class="intro">.*?</p>', f'<p class="intro">{summary}</p>', t, flags=re.S)
            t = re.sub(
                r"이전 12월판의 36문항.*?어렵습니다\.",
                "이전 판과 비교할 때는 문항 구성과 채점자 차이를 고려하세요. 점수 차이를 성능 변화로 해석하기 어렵습니다.",
                t,
                flags=re.S,
            )
            t = re.sub(r"이전 36문항의 답안을 새 기준으로.*?비교합니다\.", notice, t, flags=re.S)
            t = t.replace("문항을 하나씩 빼고", "두 문항이 있는 영역에서 한 문항씩 빼고")
            t = re.sub(
                r"생성 재시도는 포함하고 예비\s+시험과 채점은\s+제외합니다\.",
                "예비 평가의 답안 생성과 재시도만 포함합니다.",
                t,
            )
        if p.name == "methodology.html":
            start = t.index("<article")
            end = t.index("</article>") + len("</article>")
            t = (
                t[:start]
                + f"""<article class="section report-body"><h2>예비 평가</h2><p>{notice}</p><p>예비 평가 결과는 25개 모델의 개정판 본 평가에 합산하지 않습니다. 영역별 문항 수가 한두 개라 작은 순위 차이는 불안정합니다. 각 영역 안에서 문항을 평균한 뒤 12개 영역에 같은 비중을 주었습니다. 95% 구간은 현재 표본에만 해당합니다. 한 문항인 영역의 다양성을 추정하지 못합니다.</p>
<h2>채점 기준</h2><p>모델명을 가린 답안을 8개씩 묶어 GPT-6 Astra, Claude Fable 5.1, Gemini Neon에게 서로 다른 순서로 제시했습니다. 한국어, 충실성, 구성, 문체, 지시 준수를 0~5점으로 채점한 뒤 <a href="../rubric.json">영역별 가중치</a>를 적용했습니다. 큰 이견과 무작위 표본은 다시 검토했습니다. 각 차원의 세부 판단 예시와 일부 문항은 예비 평가 이후 보강했습니다.</p>
<p>실사용 성공은 자동 검사 통과, 세 채점자 평균 90점 이상, 지시 준수 중앙값 4점 이상, 중대 오류 지적이 두 명 미만인 경우입니다. 문체 점검에는 품질 점수를 따로 배정하지 않습니다.</p>
<h2>비용과 품질</h2><p>예비 답안의 생성과 재시도를 포함하며, 전체 입력은 일반 단가로 계산합니다. 채점 비용과 사용량이 반환되지 않은 호출은 제외합니다.</p><p><a href="../">현재 공개판</a> · <a href="https://github.com/hwasub/llm-benchmark-kr/tree/main/benchmark/v2">개정판 설계와 재현 자료</a></p></article>"""
                + t[end:]
            )
            t = t.replace('href="rubric.json"', 'href="../rubric.json"')
        p.write_text(t)
    p = DEST / "app.js"
    s = p.read_text().replace('load("2026-12-v1/', 'load("../2026-12-v1/').replace("300쌍", "28쌍")
    s = (
        s[: s.index("function historyTable")]
        + """function historyTable(old){
 byId("previous").innerHTML=table(["모델","기존 12월판","개정판 예비 평가"],ordered(data.scores.overall.combined).map(m=>[data.names[m],old.scores.overall.combined[m].toFixed(2),data.scores.overall.combined[m].toFixed(2)]))
}
"""
        + s[s.index("function audit()") :]
    )
    p.write_text(s)
    p = DEST / "report.md"
    p.write_text(
        p.read_text().replace("개정판", "개정판 예비 평가").replace("panel.html", "../panel.html")
    )
    for name in ["fonts", "icons"]:
        shutil.copytree(DOCS / name, DEST / name, dirs_exist_ok=True)
    for name in ["landscape.png", "mark.svg", "sort.js", "report.css", "style-guide.html", "style.json"]:
        shutil.copyfile(DOCS / name, DEST / name)
    print(d["verification"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    if args.collect:
        export(args.collect)
    build()
