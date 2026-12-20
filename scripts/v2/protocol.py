"""Shared grading and deterministic validation for the December revision."""

import hashlib, json, re, sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import BENCH, JUDGES as LOCAL, MODELS, RUBRIC, RUN, read, save

JUDGES = {**LOCAL, "neon": MODELS["neon"]["request_id"]}


# Keep the pilot and the independent style audit on their original reviewers.
DECEMBER_JUDGES = {**LOCAL, "astra": MODELS["astra63"]["request_id"]}


def judge_model(judge, phase, base):
    if base.name == "pilot" or phase == "style" or judge == "neon":
        return JUDGES[judge]
    return DECEMBER_JUDGES[judge]


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def check(case, texts):
    prompts = [case["prompt"], *case["turns"]]
    if len(prompts) != len(texts):
        raise ValueError("turn count")
    spec = case.get("rules", {})
    lengths = [len(t.strip()) for t in texts]
    errors = []
    cap = 5
    for i, (n, limit) in enumerate(zip(lengths, spec.get("caps", [None] * len(texts)), strict=True)):
        low, high = case["length"] or (1, limit)
        if n < low or high and n > high:
            dist = (low - n) / low if n < low else (n - high) / high
            cap = min(cap, 2 if dist > 0.5 else 3 if dist > 0.2 else 4)
            errors.append(f"{i + 1}턴 분량 {n}자")
    last = texts[-1].strip()
    for key, valid in [
        ("must", lambda x: x in last),
        ("forbid", lambda x: x not in last),
        ("once", lambda x: last.count(x) == 1),
    ]:
        for word in spec.get(key, []):
            if not valid(word):
                errors.append(dict(must="누락", forbid="금지어", once="횟수 오류")[key] + " " + word)
    for turn, words in spec.get("by_turn", {}).items():
        for word in words:
            if word in texts[int(turn) - 1]:
                errors.append(f"{turn}턴 금지어 {word}")
    if "frame" in spec:
        frame = spec["frame"]
        if not (last.startswith(frame) and last.endswith(frame) and last.count(frame) == 2):
            errors.append("처음과 끝 문장")
    for word, n in spec.get("counts", {}).items():
        if last.count(word) != n:
            errors.append("반복 횟수 " + word)
    if "fields" in spec:
        try:
            obj = json.loads(last, object_pairs_hook=unique)
            if type(obj) != dict or set(obj) != set(spec["fields"]):
                errors.append("JSON 키 또는 객체 형식")
            else:
                for k, word in spec.get("field_must", {}).items():
                    if not isinstance(obj[k], str) or word not in obj[k]:
                        errors.append("변수 위치 " + k)
                for k, limit in spec["fields"].items():
                    if not isinstance(obj[k], str) or not obj[k].strip() or len(obj[k]) > limit:
                        errors.append("문자열 형식 또는 길이 " + k)
        except ValueError:
            errors.append("JSON 파싱 실패")
    if "paragraphs" in spec and len(re.split(r"\n[ \t]*\n+", last)) != spec["paragraphs"]:
        errors.append("문단 수")
    if "lines" in spec and len(last.splitlines()) != spec["lines"]:
        errors.append("줄 수")
    if "table" in spec:
        rows = [l for l in last.splitlines() if l.count("|") >= 2 and re.search(r"[가-힣a-zA-Z0-9]", l)]
        if len(rows) != spec["table"] + 1:
            errors.append("표 행 수")
    return dict(lengths=lengths, errors=errors, cap=min(cap, 4 if errors else 5))


def score(c, g, checks):
    values = g["scores"].copy()
    values[-1] = min(values[-1], checks["cap"])
    return sum(w * x for w, x in zip(RUBRIC["weights"][c["category"]], values, strict=True)) / 5


def reasons(c, grades, checks, sid):
    result = []
    totals = [score(c, g, checks) for g in grades]
    if max(totals) - min(totals) >= 10:
        result.append("총점")
    if len({bool(g["critical"]) for g in grades}) > 1:
        result.append("중대 오류")
    if any(max(x) - min(x) >= 2 for x in zip(*(g["scores"] for g in grades))):
        result.append("항목")
    if checks["errors"] and any(g["scores"][4] > checks["cap"] for g in grades):
        result.append("형식")
    if not result and int(hashlib.sha256(sid.encode()).hexdigest(), 16) % 20 == 0:
        result.append("무작위")
    return result
