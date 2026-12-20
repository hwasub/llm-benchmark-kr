# 한국어 LLM 비교평가

[결과 비교](https://hwasub.github.io/llm-benchmark-kr/) · [답안과 채점 근거](https://hwasub.github.io/llm-benchmark-kr/#compare) · [비용 효율](https://hwasub.github.io/llm-benchmark-kr/#cost) · [채점 신뢰도](https://hwasub.github.io/llm-benchmark-kr/reliability.html) · [AI Slop 판단 기준](https://hwasub.github.io/llm-benchmark-kr/style-guide.html)

[![한국어 LLM 비교평가 2026년 12월](docs/preview.png)](https://hwasub.github.io/llm-benchmark-kr/)

## 2026년 12월

25개 모델에 한국어 작문, 번역, 요약, 대화 등 12개 영역의 120문항을 두 번씩 제시했습니다. 6,000개 답안에 담긴 7,000턴을 비교합니다.

GPT-6 Astra와 Claude Fable 5.1이 모델명을 가린 답안을 독립적으로 채점했습니다. [모델 순위](https://hwasub.github.io/llm-benchmark-kr/#rank)에서 세 지표를 나란히 비교할 수 있습니다.

**T점수**는 25개 모델의 평균이 50, 표준편차가 10이 되도록 채점자별 표준점수를 Astra 40%, Fable 60%로 합쳐 다시 표준화합니다. **상대 승률**은 같은 문항에서 다른 24개 모델의 답안과 비교한 결과입니다. 동점은 0.5승으로 계산합니다. **원점수**는 100점 만점입니다. 상대 승률과 원점수에는 두 채점자를 같은 비중으로 반영했습니다. [T점수와 채점 비중](https://hwasub.github.io/llm-benchmark-kr/score-guide.html) · [산식과 해석](METHODOLOGY.md) · [집계 코드](scripts/v2/metrics.py)

|모델|T점수|상대 승률|원점수|기준 충족 답안 / 240|생성비 USD|문체 공통 지적 / 138|
|---|---:|---:|---:|---:|---:|---:|
|Claude Fable 5.2|58.85|69.34%|99.16|235|17.1249|2|
|GPT-6.3 Astra|58.36|67.48%|98.86|231|2.5862|1|
|GPT-6.2 Sol|58.21|67.11%|98.74|232|0.5668|2|
|Claude Opus 5.5|57.96|65.12%|98.69|222|5.8542|2|
|Gemini 4 Neon|57.78|65.97%|98.52|233|17.3517|10|
|Gemini Helium|57.66|64.82%|98.45|233|9.3277|6|
|Gemini 4 Hydrogen|57.15|64.07%|98.17|230|8.9640|11|
|Claude Sonnet 5.5|56.99|62.83%|98.15|226|3.6141|3|
|GPT-6.1 Terra|56.75|62.13%|97.94|223|0.2693|4|
|Kimi K3.1 Pro|56.35|61.34%|97.74|225|5.2915|10|
|Gemini 4 Carbon|56.28|60.49%|97.66|229|16.5441|12|
|GPT-6 Luna|54.52|55.24%|96.72|200|0.0397|6|
|GLM-5.4|54.37|55.81%|96.72|211|5.6332|9|
|Mistral 5 Flash|53.00|53.75%|95.76|201|0.1382|8|
|MiniMax M4|52.82|53.28%|95.66|199|1.9067|11|
|DeepSeek V4.1 Flash 1214|52.54|51.31%|95.51|200|0.2758|11|
|Inkling 2 Small|50.11|46.24%|94.16|186|0.5110|15|
|Claude Haiku 5.5|50.10|46.96%|94.26|172|0.1787|10|
|Mistral 5 Nano|46.90|40.10%|92.29|165|0.0878|12|
|Gemma 4 31B IT|44.94|35.68%|91.30|128|0.0272|18|
|Solar Mini 4.5|36.75|23.85%|86.55|89|0.0045|16|
|Motif 3|33.48|20.41%|84.79|93|2.3078|36|
|Solar Pro 4|33.39|20.92%|84.81|76|0.0239|22|
|MiniMax M3.1 Flash|31.20|21.02%|83.59|102|0.2397|34|
|KT Mi:dm K 3.0 Pro|23.53|14.76%|78.96|61|0.7390|30|

기준 충족 답안은 평균 90점 이상, 지시 준수 평균 4점 이상, 자동 검사 통과, 두 채점자가 함께 지적한 중대 오류 없음이라는 네 조건을 모두 갖춘 답안입니다. 문체 표는 모든 모델의 검토 기록을 갖춘 69문항만 비교합니다. 같은 문구에서 두 검토자가 같은 문제를 짚은 답안 수를 표시합니다.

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
|9월 결과|[2026년 9월](https://hwasub.github.io/llm-benchmark-kr/2026-09/)|

## 재현하기

Python 3.11 이상에서 저장된 자료를 사용합니다. 집계와 검증에는 서비스 연결이나 모델 호출이 필요 없습니다.

```bash
python3 scripts/v2/publish.py
python3 -m unittest discover -s tests
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

[로컬 보고서](http://127.0.0.1:8765/)를 연 뒤 확인을 마치면 Ctrl+C로 서버를 종료합니다. Playwright 및 Chromium이 있으면 서버 실행 중에 `python3 tests/v2_browser.py http://127.0.0.1:8765/`로 상호작용을 검사할 수 있습니다.

GitHub Pages는 `main` 브랜치의 `docs/`를 게시합니다. [모델 아이콘 출처](docs/icons/README.md), [Pretendard](docs/fonts/Pretendard-LICENSE.txt), [Noto Serif KR](docs/fonts/NotoSerifKR-LICENSE.txt) 라이선스를 함께 제공합니다. 표지 산수화는 이미지 생성 도구로 제작했습니다.
