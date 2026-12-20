import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark"
DOCS = ROOT / "docs"
ARCHIVE = ROOT / "archive"
RUN = ROOT / "runs"


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


CASES = {c["id"]: c for c in read(BENCH / "cases.json")}
MODELS = read(BENCH / "models.json")
RUBRIC = read(BENCH / "rubric.json")
JUDGES = {"astra": "gpt-6-astra", "fable": "claude-fable-5-1"}


def metrics(case, text):
    n = len(text.strip())
    rng = case["length"]
    m = {"characters": n, "length_range": rng, "instruction_cap": 5}
    if rng:
        lo, hi = rng
        distance = (lo - n) / lo if n < lo else (n - hi) / hi if n > hi else 0
        m["length_ok"] = lo <= n <= hi
        m["instruction_cap"] = 2 if distance > 0.5 else 3 if distance > 0.2 else 4 if distance > 0 else 5
    if case["id"] in ("localization_1", "localization_3"):
        limits = (
            {"title": 15, "body": 80, "retry": 8, "cancel": 8}
            if case["id"] == "localization_1"
            else {"heading": 25, "helper": 75, "button": 10, "success": 60}
        )
        try:
            obj = json.loads(text)
            m["json_valid"] = isinstance(obj, dict)
            m["keys_ok"] = set(obj) == set(limits)
            m["field_lengths"] = {k: len(v) for k, v in obj.items() if isinstance(v, str)}
            m["field_limits"] = limits
            m["field_lengths_ok"] = all(
                isinstance(obj.get(k), str) and len(obj[k]) <= v for k, v in limits.items()
            )
        except (ValueError, TypeError):
            m["json_valid"] = False
    return m


def scores(grade, case, sample):
    raw = grade["scores"]
    cap = sample["turns"][0]["metrics"].get("instruction_cap", 5)
    capped = raw[:4] + [min(raw[4], cap)]
    weights = RUBRIC["weights"][case["category"]]
    total = sum(s * w for s, w in zip(capped, weights)) / 5
    content = sum(s * w for s, w in zip(capped[:4], weights)) / 5 * 100 / (100 - weights[-1])
    return dict(
        grade,
        raw_scores=raw,
        scores=capped,
        total=total,
        content_total=content,
        instruction_cap_applied=raw != capped,
    )


def for_review(a, b):
    return abs(a["total"] - b["total"]) >= 10 or bool(a["critical_errors"]) != bool(b["critical_errors"])


def anonymize(row, sid):
    case = CASES[row["case_id"]]
    return dict(
        sample_id=sid,
        turns=[
            dict(
                user=t["prompt"],
                assistant=t["text"],
                metrics=metrics(case, t["text"])
                if not case["turns"]
                else {"characters": len(t["text"].strip())},
            )
            for t in row["turns"]
        ],
    )
