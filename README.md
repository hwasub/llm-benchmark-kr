# 한국어 LLM 비교평가

[결과 비교](https://hwasub.github.io/llm-benchmark-kr/) · [답안과 채점 근거](https://hwasub.github.io/llm-benchmark-kr/#compare) · [비용 효율](https://hwasub.github.io/llm-benchmark-kr/#cost) · [채점 신뢰도](https://hwasub.github.io/llm-benchmark-kr/reliability.html) · [AI Slop 판단 기준](https://hwasub.github.io/llm-benchmark-kr/style-guide.html)

[![한국어 LLM 비교평가 2026년 12월](docs/preview.png)](https://hwasub.github.io/llm-benchmark-kr/)

## 2026년 12월

26개 모델에 한국어 작문, 번역, 요약, 대화 등 12개 영역의 120문항을 두 번씩 제시했습니다. 6,240개 답안에 담긴 7,280턴을 비교합니다.

GPT-6.3 Astra와 Claude Fable 5.1이 모델명을 가린 답안을 독립적으로 채점했습니다. [모델 순위](https://hwasub.github.io/llm-benchmark-kr/#rank)에서 세 지표를 나란히 비교할 수 있습니다.

**T점수**는 기준 집단 25개 모델의 평균이 50, 표준편차가 10이 되도록 Astra와 Fable의 표준점수를 50%씩 반영한 뒤 다시 표준화합니다. **상대 승률**은 같은 문항에서 기준 집단과 비교한 결과입니다. 12월 22일 추가한 Claude Opus 5.6은 25개 모델과, 기존 모델은 자신을 제외한 24개 모델과 비교했습니다. 동점은 0.5승으로 계산합니다. **원점수**는 100점 만점입니다. 상대 승률과 원점수에는 두 채점자를 같은 비중으로 반영했습니다. [T점수와 채점 비중](https://hwasub.github.io/llm-benchmark-kr/score-guide.html) · [산식과 해석](METHODOLOGY.md) · [집계 코드](scripts/v2/metrics.py)

|모델|T점수|상대 승률|원점수|기준 충족 답안 / 240|생성비 USD|문체 공통 지적 / 138|
|---|---:|---:|---:|---:|---:|---:|
|GPT-6.3 Astra|59.50|72.22%|98.81|236|2.5862|1|
|Claude Fable 5.2|59.12|71.89%|98.67|234|17.1249|2|
|Claude Opus 5.6|59.03|69.09%|98.57|231|1.9609|1|
|GPT-6.2 Sol|58.90|70.04%|98.43|234|0.5668|2|
|Claude Opus 5.5|58.16|67.21%|98.07|220|5.8542|2|
|Gemini 4 Neon|57.92|67.09%|97.85|231|17.3517|10|
|Gemini Helium|57.77|65.70%|97.75|234|9.3277|6|
|GPT-6.1 Terra|57.19|63.97%|97.33|220|0.2693|4|
|Gemini 4 Hydrogen|57.01|64.30%|97.27|226|8.9640|11|
|Claude Sonnet 5.5|56.87|62.99%|97.25|222|3.6141|3|
|Kimi K3.1 Pro|56.48|62.38%|96.92|220|5.2915|10|
|Gemini 4 Carbon|56.06|60.04%|96.64|222|16.5441|12|
|GPT-6 Luna|54.44|55.59%|95.60|194|0.0397|6|
|GLM-5.4|53.77|54.05%|95.28|202|5.6332|9|
|MiniMax M4|52.92|53.22%|94.49|189|1.9067|11|
|Mistral 5 Flash|52.47|52.30%|94.24|190|0.1382|8|
|DeepSeek V4.1 Flash 1214|52.09|50.41%|93.99|180|0.2758|11|
|Claude Haiku 5.5|49.69|45.65%|92.52|160|0.1787|10|
|Inkling 2 Small|48.53|42.31%|91.76|162|0.5110|15|
|Mistral 5 Nano|46.27|38.12%|90.12|150|0.0878|12|
|Gemma 4 31B IT|45.51|35.42%|89.60|112|0.0272|18|
|Solar Mini 4.5|37.16|23.03%|83.96|72|0.0045|16|
|Motif 3|33.70|18.69%|81.77|78|2.3078|36|
|Solar Pro 4|33.36|19.67%|81.63|59|0.0239|22|
|MiniMax M3.1 Flash|31.09|19.86%|80.14|81|0.2397|34|
|KT Mi:dm K 3.0 Pro|23.99|13.86%|75.10|50|0.7390|30|

Opus 5.6의 T점수는 5.5보다 0.87점 높았지만 325쌍을 비교한 뒤 Holm 보정을 적용하면 통계적으로 유의한 차이는 없었습니다(보정 p = 0.892). Opus 5.6은 문항 공개 후 별도로 평가했고 문항별로 두 답안을 한 묶음으로 채점했습니다. [추가 평가 기록](benchmark/v2/opus56-plan.md)

기준 충족 답안은 평균 90점 이상, 지시 준수 평균 4점 이상, 자동 검사 통과, 두 채점자가 함께 지적한 중대 오류 없음이라는 네 조건을 모두 갖춘 답안입니다. 점수와 별개인 문체 표는 GPT-6 Astra와 Claude Fable 5.1이 모든 모델의 답안을 검토한 69문항만 비교합니다. 같은 문구에서 두 검토자가 같은 문제를 짚은 답안 수를 표시합니다.

[기존 단가](benchmark/prices_2026-12-19.json)와 [Opus 5.6 단가](benchmark/v2/extension.json)를 적용한 생성비에는 캐시 적중분을 한 번 포함한 전체 입력 1,836,785토큰과 추론을 포함한 출력 13,605,858토큰이 들어갑니다. 생성 재시도 중 사용량이 확인된 요청을 합산하고 채점과 예비 시험은 제외했습니다.

## 두 채점자의 판단은 얼마나 일치했나요?

답안 6,240개에서 GPT-6.3 Astra와 Claude Fable 5.1이 준 점수의 평균 절대 차이는 3.99점이었습니다. 각자 준 점수가 90점 이상인지 비교하면 5,441개(87.20%)에서 판단이 일치했습니다. GPT-6.3 Astra는 평가 대상에도 포함돼 자기 답안을 선호할 가능성이 있습니다. [채점 신뢰도](https://hwasub.github.io/llm-benchmark-kr/#audit)에서 같은 회사의 채점자를 제외한 결과를 볼 수 있습니다.

Gemini 4 Neon은 기존 25개 모델에서 선정한 답안 3,044개를 평가했습니다. 이 점수는 공식 점수와 분리해 세 채점자의 점수를 평균하면 90점 판정이 얼마나 자주 달라지는지 확인하는 데 썼습니다. [신뢰도 보고서](https://hwasub.github.io/llm-benchmark-kr/reliability.html)에서 표본별 검증 결과와 답안 제시 순서에 따른 점수 차이를 확인할 수 있습니다.

## 자료와 코드

|내용|링크|
|---|---|
|비교표와 전체 보고서|[CSV](docs/results.csv) · [HTML](https://hwasub.github.io/llm-benchmark-kr/report.html) · [Markdown](docs/report.md) · [JSON](docs/report.json)|
|설계와 한계|[평가 방법](METHODOLOGY.md) · [사전 설계와 변경 사항](benchmark/v2/README.md) · [검산 결과](docs/verification.json)|
|문항과 채점 기준|[120문항](benchmark/v2/cases.json) · [가중치](benchmark/rubric.json) · [영역별 채점 예시](benchmark/v2/anchors.json) · [문체 기준](benchmark/style.json)|
|실험 자료|[기존 모델 정보](benchmark/models.json) · [Opus 5.6 정보](benchmark/v2/extension.json) · [기존 답안·채점·토큰 기록](data/v2/answers.jsonl) · [Opus 5.6 기록](data/v2/opus56.jsonl) · [순서 실험](benchmark/v2/experiment.json)|
|분석 코드|[생성](scripts/v2/produce.py) · [Opus 5.6 추가 평가](scripts/v2/extend.py) · [채점](scripts/v2/judging.py) · [검증 표본 추출](scripts/v2/selection.py) · [집계](scripts/v2/results.py) · [비용 계산](scripts/token_cost.py)|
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
