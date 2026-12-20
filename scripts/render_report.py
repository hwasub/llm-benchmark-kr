"""Render the authored report Markdown and all results into one static HTML page.

Browser search and print
can access every completed transcript and every failed unit. Model text is escaped.
The small Markdown renderer supports the headings, tables, lists and inline markup
used by write_report.py; it is deliberately not a general Markdown implementation.
"""

import html
import re
from pathlib import Path

from style_results import notes
from write_report import overview

ROOT = Path(__file__).resolve().parents[1]


def esc(value):
    return html.escape(str(value), quote=True)


def inline(value):
    text = esc(value)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)

    def link(match):
        label, url = match.groups()
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url) and not url.startswith(("https:", "http:")):
            return label
        return f'<a href="{url}">{label}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^\s)]+)\)", link, text)


def markdown(text):
    lines = text.splitlines()
    blocks, headings = [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        heading = re.match(r"^(#{1,3}) (.+)", line)
        if line.startswith("```"):
            fence = re.match(r"^`+", line)[0]
            i += 1
            content = []
            while i < len(lines) and lines[i] != fence:
                content.append(lines[i])
                i += 1
            blocks.append('<pre class="output evidence-text">' + esc("\n".join(content)) + "</pre>")
            i += 1
        elif heading:
            level, title = len(heading[1]), heading[2]
            if level > 1:
                anchor = f"report-section-{len(headings) + 1}"
                headings.append((level, title, anchor))
                blocks.append(f'<h{level} id="{anchor}">{inline(title)}</h{level}>')
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i].strip().strip("|").split("|"))
                i += 1
            blocks.append(
                '<div class="scroll"><table><thead><tr>'
                + "".join(f'<th scope="col">{inline(cell)}</th>' for cell in rows[0])
                + "</tr></thead><tbody>"
                + "".join(
                    "<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>"
                    for row in rows[2:]
                )
                + "</tbody></table></div>"
            )
        elif line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{inline(lines[i][2:])}</li>")
                i += 1
            blocks.append("<ul>" + "".join(items) + "</ul>")
        else:
            paragraph = [line]
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "- ")):
                paragraph.append(lines[i])
                i += 1
            blocks.append("<p>" + inline(" ".join(paragraph)) + "</p>")
    return "".join(blocks), headings


def score_table(sample):
    rows = []
    for judge, label in [("astra", "GPT-6 Astra"), ("fable", "Claude Fable 5.1")]:
        grade = sample["grades"][judge]
        rows.append(
            "<tr>"
            + f'<th scope="row">{label}</th>'
            + "".join(f"<td>{score}</td>" for score in grade["scores"])
            + f"<td>{grade['total']:.1f}</td></tr>"
        )
    return (
        '<div class="scroll"><table class="sample-scores"><thead><tr><th>채점자</th><th>한국어</th><th>충실성</th><th>구성</th><th>문체</th><th>지시</th><th>환산 총점</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


def appendix(data):
    samples = {(s["case_id"], s["model"], s["repeat"]): s for s in data["samples"]}
    failures = {(f["case_id"], f["model"], f["repeat"]): f for f in data["failures"]}
    parts = []
    for case in data["cases"]:
        cid = case["id"]
        parts.append(
            f'<section class="section appendix-case" id="case-{cid}"><h3>{esc(data["categories"][case["category"]])} · {esc(case["title"])}</h3><p class="small">문항 ID: {cid} · <a href="#appendix">부록 목차로</a></p><h4>공통 프롬프트</h4><div class="output prompt-text">{esc(case["prompt"])}</div>'
        )
        parts.append(
            "<h4>평가 체크리스트</h4><ul>"
            + "".join(f"<li>{esc(c)}</li>" for c in case["checks"])
            + "</ul>"
        )
        parts.append(
            '<p class="sample-jumps">'
            + " · ".join(
                f'<a href="#unit-{cid}-{model}-{repeat}">{esc(data["names"][model])} {repeat}회</a>'
                for model in data["models"]
                for repeat in [1, 2]
            )
            + "</p>"
        )
        for model in data["models"]:
            for repeat in [1, 2]:
                key = (cid, model, repeat)
                sample = samples.get(key)
                unit_id = f"unit-{cid}-{model}-{repeat}"
                parts.append(
                    f'<article class="result-unit" id="{unit_id}"><h4>{esc(data["names"][model])} · 반복 {repeat}</h4>'
                )
                if sample is None:
                    assert key in failures, f"Missing unit {key}"
                    parts.append('<p class="note">미완료</p>')
                else:
                    parts.append(f"<strong>평균 {sample['combined']:.1f}점</strong>")
                    if "usage" in sample:
                        u = sample["usage"]
                        parts.append(
                            f'<p class="small">입력 {u["input"]:,}토큰 · 출력 {u["output"]:,}토큰 · 환산 비용 ${u["usd"]:.6f} (재시도 포함)</p>'
                        )
                    for turn_no, turn in enumerate(sample["turns"], 1):
                        if turn_no > 1:
                            parts.append(
                                f'<h5>{turn_no}턴 · 사용자 요청</h5><div class="output prompt-text">{esc(turn["prompt"])}</div>'
                            )
                        parts.append(
                            f'<h5>{turn_no}턴 · 모델 답안</h5><div class="output answer-text">{esc(turn["text"])}</div>'
                        )
                    parts.append(score_table(sample))
                    parts.append('<div class="judgegrid">')
                    for judge, label in [("astra", "GPT-6 Astra"), ("fable", "Claude Fable 5.1")]:
                        grade = sample["grades"][judge]
                        parts.append(
                            f'<section class="judge-rationale"><h5>{label}의 채점 근거</h5><p><strong>강점:</strong> {esc(grade["strengths"])}</p><p><strong>감점 근거:</strong> {esc(grade["weaknesses"])}</p>'
                        )
                        errors = grade["critical_errors"]
                        parts.append(
                            "<p><strong>중대 오류:</strong> "
                            + (" / ".join(esc(e) for e in errors) if errors else "없음")
                            + "</p>"
                        )
                        if grade["reviewed"]:
                            parts.append(
                                '<p class="small">독립 재검토 반영 · 최초 차원 점수: '
                                + " / ".join(map(str, grade["initial_scores"]))
                                + "</p>"
                            )
                        if grade.get("instruction_cap_applied"):
                            parts.append(
                                '<p class="small">지시 준수 점수에 사전 정의된 분량 상한 감점을 적용했습니다.</p>'
                            )
                        parts.append("</section>")
                    parts.append("</div>")
                    if sample.get("style"):
                        remarks = list(notes(sample))
                        parts.append(
                            "<h5>문체 점검</h5>"
                            + (
                                "".join("<p>" + esc(x) + "</p>" for x in remarks)
                                or "<p>두 검토자 모두 지적 없음</p>"
                            )
                        )
                parts.append("</article>")
        parts.append("</section>")
    assert len(samples) + len(failures) == len(data["models"]) * len(data["cases"]) * 2
    return "".join(parts)


def page(title, body, edition="2026년 12월", prefix="", links=""):
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 한국어 LLM 비교평가</title>
<link rel="icon" href="{prefix}mark.svg">
<link rel="stylesheet" href="{prefix}style.css?v=20261220-25c"><link rel="stylesheet" href="{prefix}report.css">
<script defer src="{prefix}sort.js"></script></head>
<body id="top"><header><nav><a class="brand" href="{prefix}./"><img src="{prefix}mark.svg" width="36" height="36" alt="">LLM Benchmark <b>KR</b></a>
<a href="{prefix}./">결과 비교</a></nav>
<div class="paper-cover"><p class="edition">{edition}</p><h1>{title}</h1></div>
<div class="links">{links}</div></header>
<main>{body}</main>
<footer><a href="{prefix}./">결과 비교</a><a href="{prefix}methodology.html">평가 방법</a><a href="#top">맨 위로 ↑</a></footer></body></html>
'''


def render(d, archive=False):
    text, headings = markdown("\n".join(overview(d)))
    toc = "".join(f'<li><a href="#{k}">{esc(label)}</a></li>' for _, label, k in headings)
    cases = "".join(
        f'<li><a href="#case-{c["id"]}">{esc(d["categories"][c["category"]])} · {esc(c["title"])}</a></li>'
        for c in d["cases"]
    )
    body = f"""<section class="section report-toc"><h2>목차</h2><ol>{toc}<li><a href="#appendix">문항별 답안</a></li></ol></section>
    <article class="section report-body">{text}</article>
    <section class="section" id="appendix"><h2>문항별 답안과 채점 근거</h2>
    <ol class="case-toc">{cases}</ol></section>{appendix(d)}"""
    links = '<a href="#appendix">문항별 답안 ↓</a><a download href="report.json">데이터 JSON ↓</a>'
    if archive:
        doc = page("9월 평가 결과", body, "2026년 9월", "../", links)
        folder = ROOT / "archive/2026-12-v1/2026-09"
        (folder / "report.html").write_text(doc)
        (folder / "index.html").write_text(
            '<!doctype html><html lang="ko"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=report.html"><title>9월 평가</title><a href="report.html">9월 평가 보기</a></html>\n'
        )
    else:
        links += (
            '<a download href="report.md">Markdown ↓</a><a download href="results.csv">결과 CSV ↓</a>'
        )
        (ROOT / "archive/2026-12-v1/report.html").write_text(page("전체 보고서", body, links=links))
