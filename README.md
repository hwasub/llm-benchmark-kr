# 한국어 LLM 비교평가

[결과 비교](https://hwasub.github.io/llm-benchmark-kr/) · [답안과 채점 근거](https://hwasub.github.io/llm-benchmark-kr/#compare) · [비용 효율](https://hwasub.github.io/llm-benchmark-kr/#cost) · [채점 신뢰도](https://hwasub.github.io/llm-benchmark-kr/reliability.html) · [AI Slop 판단 기준](https://hwasub.github.io/llm-benchmark-kr/style-guide.html)

[![한국어 LLM 비교평가 2026년 12월 개정판](docs/preview.png)](https://hwasub.github.io/llm-benchmark-kr/)

## 2026년 12월 개정판

25개 모델에 한국어 작문, 번역, 요약, 대화 등 12개 영역의 120문항을 두 번씩 제시했습니다. 6,000개 답안에 담긴 7,000턴을 비교합니다. 기존 36문항은 답안 원문과 생성 기록을 그대로 가져와 다시 채점했고, 나머지 84문항은 새로 만들었습니다.

GPT-6 Astra와 Claude Fable 5.1이 모델명을 가린 답안을 독립적으로 채점했습니다. 두 최초 점수를 같은 비중으로 평균하고 각 영역에 12분의 1씩 가중치를 주었습니다. 1위와 2위의 차이는 0.30점이며, 같은 문항을 짝지어 계산한 차이의 95% 구간은 −0.15점에서 0.76점입니다.

|모델|종합|95% 구간|실사용 성공 / 240|생성비 USD|문체 공통 지적 / 138|
|---|---:|---:|---:|---:|---:|
|Claude Fable 5.2|99.16|98.81–99.49|235|17.1249|2|
|GPT-6.3 Astra|98.86|98.45–99.23|231|2.5862|1|
|GPT-6.2 Sol|98.74|98.35–99.11|232|0.5668|2|
|Claude Opus 5.5|98.69|98.37–98.99|222|5.8542|2|
|Gemini 4 Neon|98.52|98.07–98.96|233|17.3517|10|
|Gemini Helium|98.45|98.03–98.84|233|9.3277|6|
|Gemini 4 Hydrogen|98.17|97.67–98.67|230|8.9640|11|
|Claude Sonnet 5.5|98.15|97.71–98.58|226|3.6141|3|
|GPT-6.1 Terra|97.94|97.46–98.42|223|0.2693|4|
|Kimi K3.1 Pro|97.74|97.25–98.22|225|5.2915|10|
|Gemini 4 Carbon|97.66|97.20–98.11|229|16.5441|12|
|GPT-6 Luna|96.72|96.06–97.36|200|0.0397|6|
|GLM-5.4|96.72|96.17–97.25|211|5.6332|9|
|Mistral 5 Flash|95.76|94.89–96.55|201|0.1382|8|
|MiniMax M4|95.66|94.77–96.50|199|1.9067|11|
|DeepSeek V4.1 Flash 1214|95.51|94.83–96.18|200|0.2758|11|
|Claude Haiku 5.5|94.26|92.67–95.49|172|0.1787|10|
|Inkling 2 Small|94.16|93.42–94.93|186|0.5110|15|
|Mistral 5 Nano|92.29|91.36–93.24|165|0.0878|12|
|Gemma 4 31B IT|91.30|90.20–92.36|128|0.0272|18|
|Solar Mini 4.5|86.55|85.16–87.96|89|0.0045|16|
|Solar Pro 4|84.81|83.50–86.14|76|0.0239|22|
|Motif 3|84.79|83.40–86.26|93|2.3078|36|
|MiniMax M3.1 Flash|83.59|81.85–85.37|102|0.2397|34|
|KT Mi:dm K 3.0 Pro|78.96|77.30–80.59|61|0.7390|30|

실사용 성공은 평균 90점 이상, 지시 준수 평균 4점 이상, 자동 검사 통과, 두 채점자가 함께 지적한 중대 오류 없음이라는 네 조건을 모두 갖춘 답안입니다. 문체 표는 모든 모델의 검토 기록을 갖춘 69문항만 비교합니다. 같은 문구에서 두 검토자가 같은 문제를 짚은 답안 수를 표시합니다.

[모델별 단가](benchmark/prices_2026-12-19.json)를 적용한 생성비에는 캐시 적중분을 한 번 포함한 전체 입력 1,744,353토큰과 추론을 포함한 출력 13,526,301토큰이 들어갑니다. 생성 재시도 중 사용량이 확인된 요청을 합산하고 채점과 예비 시험은 제외했습니다.

## 제3의 채점자를 추가하면 어떻게 달라질까요?

Gemini 4 Neon의 평가는 순위와 분리했습니다. 기존 2,110건에 더해 90점 통과 여부 또는 중대 오류 판정이 갈린 697건을 모두 검토했습니다. 같은 79개 문항에서 두 판단이 일치한 답안도 3개씩 무작위로 뽑았습니다.

세 점수를 평균한다고 가정하면 90점 판정이 달라진 사례는 불일치 표본 697건 중 92건(13.2%), 무작위 대조군 237건 중 1건(0.4%)입니다. 이 변화가 정확도 향상을 뜻하지는 않습니다. [신뢰도 보고서](https://hwasub.github.io/llm-benchmark-kr/reliability.html)에서 영역별 검증 건수와 제시 순서에 따른 점수 차이를 볼 수 있습니다.

## 자료와 코드

|내용|링크|
|---|---|
|비교표와 전체 보고서|[CSV](docs/results.csv) · [HTML](https://hwasub.github.io/llm-benchmark-kr/report.html) · [Markdown](docs/report.md) · [JSON](docs/report.json)|
|설계와 한계|[평가 방법](METHODOLOGY.md) · [사전 설계와 변경 사항](benchmark/v2/README.md) · [검산 결과](docs/verification.json)|
|문항과 채점 기준|[120문항](benchmark/v2/cases.json) · [가중치](benchmark/rubric.json) · [영역별 채점 예시](benchmark/v2/anchors.json) · [문체 기준](benchmark/style.json)|
|실험 자료|[모델 정보](benchmark/models.json) · [답안·채점·토큰 기록](data/v2/answers.jsonl) · [순서 실험](benchmark/v2/experiment.json)|
|분석 코드|[생성](scripts/v2/produce.py) · [채점](scripts/v2/judging.py) · [검증 표본 추출](scripts/v2/selection.py) · [집계](scripts/v2/results.py) · [비용 계산](scripts/token_cost.py)|
|이전 결과|[기존 12월판](https://hwasub.github.io/llm-benchmark-kr/2026-12-v1/) · [개정판 예비 평가](https://hwasub.github.io/llm-benchmark-kr/2026-12-v2-preview/) · [9월판](https://hwasub.github.io/llm-benchmark-kr/2026-09/)|

## 재현하기

Python 3.11 이상에서 저장된 자료를 사용합니다. 집계와 검증에는 서비스 연결이나 모델 호출이 필요 없습니다.

```bash
python3 scripts/v2/publish.py
python3 -m unittest discover -s tests
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

[로컬 보고서](http://127.0.0.1:8765/)를 연 뒤 확인을 마치면 Ctrl+C로 서버를 종료합니다. Playwright 및 Chromium이 있으면 서버 실행 중에 `python3 tests/v2_browser.py http://127.0.0.1:8765/`로 상호작용을 검사할 수 있습니다.

GitHub Pages는 `main` 브랜치의 `docs/`를 게시합니다. [모델 아이콘 출처](docs/icons/README.md), [Pretendard](docs/fonts/Pretendard-LICENSE.txt), [Noto Serif KR](docs/fonts/NotoSerifKR-LICENSE.txt) 라이선스를 함께 제공합니다. 표지 산수화는 이미지 생성 도구로 제작했습니다.
