"""Build methodology and the public editorial guide."""

from itertools import groupby

from common import BENCH, DOCS, ROOT, read
from render_report import esc, markdown, page


def main(destination=DOCS, source=ROOT / "METHODOLOGY.md"):
    body, _ = markdown(source.read_text())
    links = '<a href="cases.json">문항</a><a href="rubric.json">채점표</a><a href="style-guide.html">AI Slop 판단 기준</a><a href="https://github.com/hwasub/llm-benchmark-kr">소스 코드 ↗</a>'
    (destination / "methodology.html").write_text(
        page("평가 방법", f'<article class="section report-body">{body}</article>', links=links)
    )
    intro = """<section class="section"><h2>어떤 문장을 살펴보나요?</h2>
    <p>여기서 AI Slop은 문맥에 맞지 않는 상투어나 쓸데없이 복잡한 표현을 가리킵니다. 누가 쓴 글인지 추측하지 않습니다. 독자에게 필요한 정보와 글쓴이의 말투를 보존하면서도 덜어낼 수 있는 표현을 찾습니다.</p>
    <div class="columns"><article><h3>요청과 장르</h3><p>문학 작품의 비유, 업무 메일의 인사, 앱 버튼의 짧은 문구처럼 쓰임이 분명한 표현은 문제로 보지 않습니다.</p></article>
    <article><h3>실제 문구</h3><p>각 검토자는 한 답안에서 최대 세 가지 사례를 원문 그대로 인용합니다. 인용한 문구가 해당 턴에 실제로 있는지 검사합니다.</p></article>
    <article><h3>공통 지적</h3><p>두 검토자가 같은 턴에 같은 규칙을 적용하고, 인용이 4자 이상이면서 짧은 쪽의 절반 이상 겹쳐야 합니다. 반복된 구절은 위치가 불분명해 제외합니다.</p></article></div>
    <h3>예를 들어</h3><p class="note">“검토를 진행할 예정입니다”는 “검토할 예정입니다”로 줄여도 시점과 의미가 같습니다. 반면 “검토 중입니다”에서 ‘중’을 빼면 현재 상태가 달라집니다.</p>
    <p>답안이 길수록 지적할 기회도 많습니다. 지적 수는 글의 품질이나 AI 작성 확률을 뜻하지 않습니다.</p></section>"""
    groups = []
    for i, (name, items) in enumerate(
        groupby(read(BENCH / "style.json"), key=lambda item: item["group"])
    ):
        entries = "".join(
            f'<div class="rule" id="rule-{x["id"]}"><b>{x["id"]}</b><div><h3>{esc(x["title"])}</h3><p>{esc(x["check"])}</p></div></div>'
            for x in items
        )
        groups.append(f'<section id="group-{i}" class="section"><h2>{esc(name)}</h2>{entries}</section>')
    links = '<a href="./#style">모델별 문체 점검 ↗</a><a href="style.json" download>33개 기준 JSON ↓</a>'
    (destination / "style-guide.html").write_text(
        page("AI Slop 판단 기준", intro + "".join(groups), links=links)
    )
