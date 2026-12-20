# 한국어 LLM 비교평가

[대화형 보고서](https://hwasub.github.io/llm-benchmark-kr/) · [실제 답안 비교](https://hwasub.github.io/llm-benchmark-kr/#compare) · [비용과 품질](https://hwasub.github.io/llm-benchmark-kr/#cost) · [AI Slop 판단 기준](https://hwasub.github.io/llm-benchmark-kr/style-guide.html)

[![한국어 LLM 비교평가, 2026년 12월](docs/preview.png)](https://hwasub.github.io/llm-benchmark-kr/)

같은 자료를 바탕으로 한국어로 글을 쓰고, 번역하고, 대화하는 능력을 비교했습니다. 2026년 12월에는 25개 모델에 같은 36개 문항을 두 번씩 제시했습니다. 1,800개 답안을 GPT-6 Astra와 Claude Fable 5.1이 모델명을 가린 채 독립적으로 채점했습니다.

## 개정판 예비 평가

[삼중 채점 예비 평가](https://hwasub.github.io/llm-benchmark-kr/2026-12-v2-preview/) · [채점 신뢰도](https://hwasub.github.io/llm-benchmark-kr/2026-12-v2-preview/reliability.html) · [검토 화면](https://hwasub.github.io/llm-benchmark-kr/panel.html) · [개정판 설계](benchmark/v2/README.md) · [기존 판 보관본](https://hwasub.github.io/llm-benchmark-kr/2026-12-v1/)

예비 문항 24개 가운데 8개 모델의 두 답안과 검토 기록이 모두 갖춰진 22개 문항을 비교합니다. 352개 예비 답안은 본 평가에 합산하지 않습니다. 아래 표는 기존 12월판 결과입니다.

## 12월 결과

|모델|종합 점수|72건 환산 비용|90점 이상|문체 공통 지적|
|---|---:|---:|---:|---:|
|Claude Fable 5.2|99.26|$7.3082|72건|4건|
|GPT-6.3 Astra|98.28|$1.1066|71건|4건|
|Gemini 4 Neon|98.24|$6.3352|68건|12건|
|Claude Opus 5.5|98.22|$2.2764|72건|0건|
|GPT-6.2 Sol|98.14|$0.2365|71건|1건|
|Gemini Helium|97.97|$3.4276|68건|6건|
|Gemini 4 Hydrogen|97.57|$3.2992|68건|10건|
|Claude Sonnet 5.5|97.38|$1.3426|69건|3건|
|Kimi K3.1 Pro|97.03|$2.0932|69건|5건|
|GPT-6.1 Terra|96.96|$0.1084|69건|5건|
|Gemini 4 Carbon|96.73|$5.8771|65건|15건|
|Mistral 5 Flash|96.09|$0.0536|64건|3건|
|GLM-5.4|95.92|$2.3423|66건|11건|
|GPT-6 Luna|95.18|$0.0141|64건|6건|
|Claude Haiku 5.5|95.06|$0.0588|63건|12건|
|MiniMax M4|94.72|$0.7858|60건|10건|
|DeepSeek V4.1 Flash 1214|94.10|$0.1267|60건|7건|
|Gemma 4 31B IT|93.69|$0.0113|59건|15건|
|Inkling 2 Small|92.26|$0.1597|54건|8건|
|Mistral 5 Nano|91.11|$0.0347|46건|8건|
|Solar Mini 4.5|89.60|$0.0019|42건|14건|
|Solar Pro 4|88.65|$0.0097|39건|10건|
|Motif 3|82.56|$0.8704|24건|21건|
|MiniMax M3.1 Flash|81.00|$0.0766|21건|14건|
|KT Mi:dm K 3.0 Pro|80.16|$0.2381|20건|12건|

종합 점수는 12개 영역에 같은 비중을 둔 100점 만점 평균입니다. 문체 공통 지적은 두 검토자가 같은 구절에 같은 규칙을 적용한 답안 수입니다. 품질 점수에 중복 반영하지 않았습니다. 상세 보고서에서 각 점수의 신뢰구간, 원문과 채점 근거를 확인할 수 있습니다.

[비용과 품질 차트](https://hwasub.github.io/llm-benchmark-kr/#cost)에서 기준 점수를 바꿔 1달러당 몇 개의 답안이 기준을 충족하는지 비교할 수 있습니다.

총 입력 581,857토큰, 출력 5,107,239토큰을 [공식 API 단가](benchmark/prices_2026-12-19.json)로 환산하면 약 38.19달러입니다. 캐시 적중분도 일반 입력 단가로 계산했으며, 답안 생성과 재시도만 포함했습니다.

## 자료와 코드

|목적|파일|
|---|---|
|결과를 스프레드시트에서 비교|[모델별 CSV](docs/results.csv)|
|채점 근거와 실제 답안 확인|[전체 보고서](https://hwasub.github.io/llm-benchmark-kr/report.html) · [Markdown](docs/report.md) · [JSON](docs/report.json)|
|문항과 점수 산정 방식 확인|[평가 방법](METHODOLOGY.md) · [36개 문항](benchmark/cases.json) · [채점표](benchmark/rubric.json) · [채점 예시](benchmark/calibration.md)|
|문체 검토|[33개 기준](benchmark/style.json) · [인용 검증과 일치 판정](scripts/style_results.py)|
|실험 재집계|[답안별 기록](data/answers.jsonl) · [집계](scripts/aggregate.py) · [토큰 환산](scripts/token_cost.py) · [검증 기록](docs/verification.json)|
|새 실험|[모델 ID](benchmark/models.json) · [생성](scripts/generate.py) · [익명 채점](scripts/evaluate.py)|
|이전 결과|[2026년 9월 보고서](https://hwasub.github.io/llm-benchmark-kr/2026-09/) · [9월 데이터](docs/2026-09/report.json)|

[답안별 기록](data/answers.jsonl)은 한 줄에 한 평가 단위를 담습니다. `case_id`, `model`, `repeat`가 한 답안을 식별합니다. `answers`는 턴별 본문, `grades`는 두 채점자의 점수와 근거, `style`은 문체 지적, `calls`는 요청별 토큰과 응답 시간입니다. 원문은 [문항 파일](benchmark/cases.json)에서 같은 ID로 찾을 수 있습니다.

## 보고서 재현

Python 3.11 이상에서 표준 라이브러리로 집계합니다. 저장된 답안을 다시 계산할 때는 모델 호출이나 로그인이 필요 없습니다.

```bash
python3 scripts/build.py
python3 -m unittest discover -s tests
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

브라우저에서 [로컬 보고서](http://127.0.0.1:8765/)를 열고 확인을 마치면 Ctrl+C로 종료합니다. Python Playwright와 Chromium을 설치한 환경에서는 서버가 실행되는 동안 다른 터미널에서 `python3 tests/browser.py`로 화면과 상호작용을 검사할 수 있습니다.

## 새 답안 생성과 채점

생성과 채점에는 서비스 사용 권한과 사용량이 필요합니다. 생성기는 `BENCH_ANTHROPIC_BASE_URL`, `BENCH_OAI_BASE_URL`, `BENCH_OLLAMA_BASE_URL`에서 각 서비스의 HTTPS API 기본 주소를 읽습니다. 주소는 버전 경로까지 지정합니다. 각 주소에 `messages`, `responses`, `chat/completions`를 각각 붙입니다. Gemini는 `BENCH_GEMINI_BASE_URL`에 `v1beta`까지 지정합니다. 생성기가 모델 ID와 `generateContent` 경로를 붙이고 최대 출력 65,536토큰을 요청합니다. OpenRouter는 `BENCH_OPENROUTER_BASE_URL`에 `api/v1`까지 지정합니다. 서비스가 허용하는 모델 ID를 [모델 설정](benchmark/models.json)에서 확인하세요.

채점은 로컬 Codex와 Claude CLI의 기존 구독 로그인을 사용합니다. 실행 결과는 Git에서 제외한 `runs/`에 문항별로 저장합니다. 다른 조건으로 다시 실행할 때는 새 체크아웃을 사용하세요.

```bash
python3 scripts/generate.py --models haiku55 sonnet55 opus55 fable52
python3 scripts/generate.py --models astra63 sol62 terra61 luna6
python3 scripts/generate.py --models ds1214 glm54 kimi31 minimax31 inkling2
python3 scripts/generate.py --models glm54 --extend-truncated
python3 scripts/generate.py --models carbon neon hydrogen helium
python3 scripts/generate.py --models solar4 solarmini45 motif3 midm3 gemma4 nano5 flash5 minimax4
python3 scripts/evaluate.py
python3 scripts/build.py --source runs/answers.jsonl
```

마지막 명령은 새 실험 결과로 `docs/`를 다시 만듭니다. OpenRouter 모델 8개만 다시 평가할 때는 다음과 같이 기존 17개 모델의 공개 기록을 포함할 수 있습니다.

```bash
python3 scripts/generate.py --models solar4 solarmini45 motif3 midm3 gemma4 nano5 flash5 minimax4
python3 scripts/evaluate.py --models solar4 motif3 midm3 gemma4 nano5 flash5 --models minimax4 --models solarmini45 --include-published
python3 scripts/build.py --source runs/answers.jsonl
```

채점 명령에서 `--models`를 반복하면 각 묶음을 독립적으로 채점합니다. 세 번째 시도까지 출력 한도에 걸린 답안만 추가 요청할 때 `--extend-truncated`를 씁니다. OpenRouter 모델의 추가 요청 한도는 [모델 설정](benchmark/models.json)의 `extended_max_tokens`로 지정하며, 이 값이 없으면 기본 한도를 유지합니다. 공개용 문항 설명은 평가 후 읽기 쉽게 다듬었으므로 새 채점 결과에는 문구와 배치 차이가 영향을 줄 수 있습니다. 실험 환경의 모델 변경과 표본 규모도 고려해 주세요.

## 사이트 구성

GitHub Pages는 `main` 브랜치의 `docs/`를 게시합니다. 그래프와 정렬은 별도 프레임워크 없이 동작합니다. [모델 아이콘 출처](docs/icons/README.md), [Pretendard](docs/fonts/Pretendard-LICENSE.txt), [Noto Serif KR](docs/fonts/NotoSerifKR-LICENSE.txt) 라이선스를 함께 제공합니다. 표지 산수화는 이미지 생성 도구로 제작했습니다.
