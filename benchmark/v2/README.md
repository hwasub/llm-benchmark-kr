# 2026년 12월 개정판 설계

[이전 12월판](https://hwasub.github.io/llm-benchmark-kr/2026-12-v1/) · [블라인드 검토](https://hwasub.github.io/llm-benchmark-kr/panel.html)

## 본 평가에 반영한 결정

[문항 목록](cases.json)은 12개 영역에 기존 3문항, 새 일반 3문항, 고난도 2문항, 사전 시험에서 제외한 2문항씩을 배정했습니다. 24개 비공개 문항도 평가 후 공개했습니다. [기존 설계 기록](manifest.json)의 SHA-256은 요청문, 평가 조건, 자동 검사 규칙과 배열 순서를 포함한 UTF-8 JSON 파일 기준입니다.

처음에는 Astra, Fable, Neon 세 점수를 평균하고 이견이 큰 사례와 무작위 표본에 재채점을 적용할 계획이었습니다. 일부 결과를 확인한 뒤 전수 채점이 완료된 Astra와 Fable의 최초 점수만 같은 비중으로 반영하기로 바꿨습니다. 원래 설계는 변경하지 않고 보관했습니다. 별도 재채점과 Neon 검증은 순위에 합산하지 않습니다. 전체 조건과 한계는 [평가 방법](../../METHODOLOGY.md)에 기록했습니다.

### 기록 읽기

[답안별 JSONL](../../data/v2/answers.jsonl)은 한 줄이 답안 하나입니다. 문항 ID, 모델, 반복 번호로 각 답안을 식별합니다.

|필드|내용|
|---|---|
|`answers` · `calls`|턴별 답변, 요청별 토큰, 소요 시간, 채택 여부|
|`blind_id` · `batch` · `batch_size` · `round`|익명 번호, 최초 배정, 함께 제시된 답안 수와 제시 차례|
|`first`|두 채점자의 원점수와 근거, 중대 오류, 제시 순서|
|`prior_neon` · `validation`|기존 검증과 추가 검증 중 해당하는 기록. 추가 검증에는 표본 구분과 순서가 포함됩니다.|
|`calibration`|기존 Neon 채점 80건의 실행 환경 대조 실험|
|`style`|문체 검토가 없으면 빈 객체, 검토 후 지적 사항이 없으면 검토자별 빈 배열|

전체 보고서는 저장소 루트에서 다음 명령으로 재현합니다. 마지막 명령은 Neon 검증에 제시한 133개 익명 요청을 로컬에 복원합니다. 모델을 호출하지 않습니다.

```bash
python3 scripts/v2/publish.py
python3 scripts/v2/validation_prompts.py runs/validation-prompts
```

[기존 12월판 자료](../../data/answers.jsonl)와 [당시 방법](../methodology-v1.md)은 별도로 보존했습니다. 이전 판을 다시 집계하려면 `python3 scripts/build.py`를 사용합니다.

사람이 검토할 표본은 이전 12월판에서 문항별 네 모델의 답안을 무작위로 뽑은 144건과 별도의 진단 사례 48건입니다. 각 검토자는 독립적으로 파일을 저장합니다. 모델명, 기존 채점 내용과 실험군 구분은 검토 화면에 전달하지 않습니다. 두 사람이 같은 답안을 실제로 검토하기 전에는 사람과의 일치율을 표시하지 않습니다.

## 예비 평가 재현

[예비 평가 화면](https://hwasub.github.io/llm-benchmark-kr/2026-12-v2-preview/)은 8개 모델이 모두 응답하고 세 명의 채점과 두 명의 문체 검토가 완료된 공통 문항만 사용합니다. 24개 문항 중 22개에 해당합니다. 공개한 [예비 문항](pilot.json)과 [답안·채점 기록](../../data/v2/pilot.jsonl)으로 다음과 같이 재집계할 수 있습니다. Python 3.11 이상에서 실행하며 외부 서비스에 연결하지 않습니다.

```bash
python3 scripts/v2/preview.py
python3 -m unittest discover -s tests
```

[검토자 화면 생성](../../scripts/v2/panel.py), [자동 검사](../../scripts/v2/protocol.py), [채점](../../scripts/v2/judging.py), [재검토](../../scripts/v2/review.py), [통계 계산](../../scripts/v2/results.py), [보고서 생성](../../scripts/v2/publish.py)의 근거를 확인할 수 있습니다. 채점자 비중을 조절하면 순위표와 영역별 점수만 바뀝니다. 비용과 임계값 비교는 최종 세 점수의 평균을 사용합니다.

## 채점 신뢰도 점검

[채점 신뢰도 보고서](https://hwasub.github.io/llm-benchmark-kr/2026-12-v2-preview/reliability.html)에서는 두 채점자가 모두 중대 오류를 지적한 답안 수와 한 명만 지적한 답안 수를 구분합니다. 모델별 순위 상관은 동점에 평균 순위를 부여해 계산했습니다.

[별도 실험](../../scripts/v2/experiment.py)에서는 이전 판의 12개 문항에서 답안 4개씩을 추출했습니다. Astra와 Fable이 처음과 같은 순서, 역순, 한 건씩 따로 읽는 조건에서 각각 채점했습니다. [조건별 점수](experiment.json)의 각 행은 같은 답안에 대한 네 번의 평가입니다. 별도 안내문 6개의 길이와 말투에 따른 차이도 함께 제공합니다. 이 실험과 [수치·반복 표현 대조](../../scripts/v2/diagnostics.py)는 순위에 반영하지 않습니다.

### 사람이 검토한 파일 비교

독립적으로 검토를 마친 두 사람의 파일이 있을 때만 아래 명령을 사용합니다. 검토자의 메모와 파일은 공개 저장소에 올리지 않습니다.

```bash
python3 scripts/v2/panel.py --assess runs/reviewer-a.json runs/reviewer-b.json
```

먼저 사람끼리 사용 가능성과 중대 오류 판단이 일치한 건수를 구합니다. 개정판 본 평가가 공개된 후에는 답안 원문 일치도 확인합니다. 사람 두 명의 점수에는 영역별 가중치만 적용합니다. 두 사람의 평균과 각 채점자 및 세 채점자 평균의 절대 차이를 구합니다. 두 사람이 모두 중대 오류를 지적한 경우에는 자동 채점이 놓친 건수를, 둘 다 지적하지 않은 경우에는 자동 채점만 지적한 건수를 셉니다. 144개 무작위 표본과 네 종류의 진단 표본은 따로 해석해야 합니다.
