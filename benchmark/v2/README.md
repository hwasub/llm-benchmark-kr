# 2026년 12월 평가 설계

## 본 평가에 반영한 결정

[문항 목록](cases.json)은 12개 영역에 일반 6문항, 고난도 2문항, 사전 시험에서 제외한 2문항씩을 배정했습니다. 24개 비공개 문항도 평가 후 공개했습니다. [기존 설계 기록](manifest.json)의 SHA-256은 요청문, 평가 조건, 자동 검사 규칙과 배열 순서를 포함한 UTF-8 JSON 파일 기준입니다.

처음에는 Astra, Fable, Neon 세 점수를 평균하고 이견이 큰 사례와 무작위 표본에 재채점을 적용할 계획이었습니다. 일부 결과를 확인한 뒤, 모든 답안을 채점한 GPT-6.3 Astra와 Claude Fable 5.1의 점수를 사용했습니다. 원점수는 두 점수를 평균하고, [T점수](../../scripts/v2/metrics.py)는 채점자별로 표준화한 점수를 50%씩 반영해 [25개 기준 모델](reference-models.json)의 평균이 50, 표준편차가 10이 되도록 환산합니다. 원래 설계는 변경하지 않고 보관했습니다. 일부 답안의 재검토 점수와 Neon 검증은 순위에 합산하지 않습니다. 전체 조건과 한계는 [평가 방법](../../METHODOLOGY.md)에 기록했습니다.

### GPT-6.3 Astra로 교체

[원래 기록](https://github.com/hwasub/llm-benchmark-kr/tree/d7eb8dca94ce3d8e478faefa93619fff05bb17c9)의 6,000개 답안을 같은 익명 순서와 기준으로 831개 묶음으로 다시 채점했습니다. Fable 채점과 점수에 들어가지 않는 문체 점검, Neon 표본 및 검증 점수는 유지했습니다. Neon의 표본 구분은 교체 전의 판정으로 재현하고, 세 채점자 점수를 합했을 때의 변화는 교체 후 점수로 다시 집계합니다. 답안별 점수와 25개 모델 평균의 표준편차를 따로 제공합니다.

[재채점 코드](../../scripts/v2/regrade.py)는 교체 전 JSONL에서 묶음과 익명 번호, 제시 순서를 복원합니다. 각 결과의 채점자 ID와 입력 해시를 확인하고 모든 묶음의 결과를 모읍니다. 집계할 때는 이전 점수를 되돌려 원본 파일의 SHA-256과 대조합니다. [교체 전 반복 실험](experiment-pilot.json)과 [교체 후 반복 실험](experiment.json)은 같은 48개 답안을 사용합니다.

### 기록 읽기

[답안별 JSONL](../../data/v2/answers.jsonl)은 한 줄이 답안 하나입니다. 문항 ID, 모델, 반복 번호로 각 답안을 식별합니다.

|필드|내용|
|---|---|
|`answers` · `calls`|턴별 답변, 요청별 토큰, 소요 시간, 채택 여부|
|`blind_id` · `batch` · `batch_size` · `round`|익명 번호, 최초 배정, 함께 제시된 답안 수와 제시 차례|
|`first`|GPT-6.3 Astra와 Claude Fable 5.1의 항목별 점수와 근거, 중대 오류, 제시 순서|
|`astra_judge`, `prior_astra`|현재 Astra 모델 ID와 교체 전 GPT-6 Astra의 채점 기록|
|`prior_neon` · `validation`|기존 검증과 추가 검증 중 해당하는 기록. 추가 검증에는 표본 구분과 순서가 포함됩니다.|
|`calibration`|기존 Neon 채점 80건의 실행 환경 대조 실험|
|`style`|문체 검토가 없으면 빈 객체, 검토 후 지적 사항이 없으면 검토자별 빈 배열|

전체 보고서는 저장소 루트에서 다음 명령으로 재현합니다. 마지막 명령은 Neon 검증에 제시한 133개 익명 요청을 로컬에 복원합니다. 모델을 호출하지 않습니다.

```bash
python3 scripts/v2/publish.py
python3 scripts/v2/validation_prompts.py runs/validation-prompts
```

[보관 자료](../../archive/) 중 36문항의 [답안](../../data/answers.jsonl)은 [해당 채점 방식](../methodology-v1.md)에 따라 `python3 scripts/build.py`로 다시 집계할 수 있습니다.

### 재채점 실행

위 집계 명령만으로 게시된 점수를 재현할 수 있습니다. 다음은 **새로 채점할 때만** 실행합니다. Codex 구독 사용량이 발생하며 같은 조건에서도 결과가 달라질 수 있습니다. 별도 경로에서 실행하고 기존 결과를 덮어쓰지 마십시오.

```bash
mkdir -p runs/new-grades
git show d7eb8dca94ce3d8e478faefa93619fff05bb17c9:data/v2/answers.jsonl > runs/new-grades/source.jsonl
python3 scripts/v2/regrade.py runs/new-grades/source.jsonl runs/new-grades/packets
python3 scripts/v2/regrade.py runs/new-grades/source.jsonl runs/new-grades/packets --merge runs/new-grades/answers.jsonl
python3 scripts/v2/publish.py --source runs/new-grades/answers.jsonl --dest runs/new-grades/report
```

## 예비 평가 재현

예비 평가에서는 8개 모델이 모두 응답하고 세 명의 채점과 두 명의 문체 검토가 완료된 공통 문항만 사용합니다. 24개 문항 중 22개에 해당합니다. 공개한 [예비 문항](pilot.json)과 [답안·채점 기록](../../data/v2/pilot.jsonl)으로 다음과 같이 재집계할 수 있습니다. Python 3.11 이상에서 실행하며 외부 서비스에 연결하지 않습니다.

```bash
python3 scripts/v2/preview.py
python3 -m unittest discover -s tests
```

[자동 검사](../../scripts/v2/protocol.py), [채점](../../scripts/v2/judging.py), [재검토](../../scripts/v2/review.py), [통계 계산](../../scripts/v2/results.py), [보고서 생성](../../scripts/v2/publish.py)의 근거를 확인할 수 있습니다. 채점자 비중을 조절하면 순위표와 영역별 점수만 바뀝니다. 비용과 임계값 비교는 최종 세 점수의 평균을 사용합니다.

## 채점 신뢰도 점검

[채점 신뢰도 보고서](../../docs/reliability.html)에서는 두 채점자가 모두 중대 오류를 지적한 답안 수와 한 명만 지적한 답안 수를 구분합니다. 모델별 순위 상관은 동점에 평균 순위를 부여해 계산했습니다.

[별도 실험](../../scripts/v2/experiment.py)에서는 12개 문항에서 답안 4개씩을 추출했습니다. GPT-6.3 Astra와 Claude Fable 5.1이 처음과 같은 순서, 역순, 한 건씩 따로 읽는 조건에서 각각 채점했습니다. [조건별 점수](experiment.json)의 각 행은 같은 답안에 대한 네 번의 평가입니다. 별도 안내문 6개의 길이와 말투에 따른 차이도 함께 제공합니다. 이 실험과 [수치·반복 표현 대조](../../scripts/v2/diagnostics.py)는 순위에 반영하지 않습니다.
