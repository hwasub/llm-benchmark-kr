"""Validate the private run, then retain only the fields needed to reproduce the scores."""

from pathlib import Path
import argparse
from protocol import *
from common import ROOT
from generate import case_hash, SUCCESS
from review import manifest, PILOT
from evaluate import normalized
from style_results import clean


def calls_for(c, record):
    m = record["model"]
    if record.get("origin") == "2026-12-v1":
        assert c["tier"] == "기존"
        return record["calls"]
    assert record["requested_model"] == MODELS[m]["request_id"]
    assert [t["prompt"] for t in record["turns"]] == [c["prompt"], *c["turns"]]
    for t in record["turns"]:
        assert t["selected_attempt"] == len(t["attempts"]) - 1
        for i, a in enumerate(t["attempts"]):
            if a.get("usage"):
                assert a["returned_model"] == MODELS[m]["response_id"]
            if i == t["selected_attempt"]:
                assert a.get("usage") and a["text"] == t["text"] and a["text"].strip()
                assert a["finish"] == SUCCESS[MODELS[m]["provider"]] and not a.get("error")
    return normalized(record)


def collect(suite, phase, partial=False):
    base = RUN / "v2" / phase
    byid = {c["id"]: c for c in suite}
    pilot = phase == "pilot"
    models = PILOT if pilot else list(MODELS)
    width = 8 if pilot else 10
    assert (base / "schedule.json").exists()
    batches = manifest(suite, models, width, base)
    seen = set()
    for b, p in batches.items():
        c = byid[p["case"]]
        ids = p["keys"]
        assert len(ids) == width

        def block(kind, j, expected):
            result = read(base / "grades" / kind / j / (b + ".json"))
            assert result["judge"] == judge_model(j, kind, base)
            assert set(result["order"]) == set(result["grades"]) == set(expected)
            assert len(result["order"]) == len(expected)
            return result

        def rating(doc, sid):
            g = doc["grades"][sid]
            return dict(
                scores=g["scores"],
                reason=g["reason"],
                critical=g["critical"],
                position=doc["order"].index(sid) + 1,
            )

        try:
            records = {sid: read(base / "results" / (key + ".json")) for sid, key in ids.items()}
            if partial and any(r["status"] != "completed" for r in records.values()):
                continue
            first = {j: block("initial", j, ids) for j in JUDGES}
            texts = {sid: [t["text"] for t in r["turns"]] for sid, r in records.items()}
            flags = {
                sid: reasons(c, [first[j]["grades"][sid] for j in JUDGES], check(c, txt), sid)
                for sid, txt in texts.items()
            }
            selected = [sid for sid in ids if flags[sid]]
            review = {j: block("review", j, selected) for j in JUDGES} if selected else {}
            style = {j: block("style", j, ids) for j in LOCAL}
        except FileNotFoundError:
            if partial:
                continue
            raise
        for sid, key in ids.items():
            r = records[sid]
            assert key == f"{c['id']}__{r['model']}__{r['repeat']}" and key not in seen
            assert (
                r["case_id"] == c["id"]
                and r["status"] == "completed"
                and r["case_sha256"] == case_hash(c)
            )
            seen.add(key)
            yield dict(
                case_id=c["id"],
                model=r["model"],
                repeat=r["repeat"],
                origin=r.get("origin", "v2"),
                batch=b,
                blind_id=sid,
                answers=texts[sid],
                calls=calls_for(c, r),
                unmetered=sum(len(t.get("unmetered_attempts", [])) for t in r["turns"])
                + sum(not a.get("usage") for t in r["turns"] for a in t.get("attempts", [])),
                first={j: rating(first[j], sid) for j in JUDGES},
                review={j: rating(review[j], sid) for j in JUDGES} if flags[sid] else {},
                style={j: style[j]["grades"][sid] for j in LOCAL},
            )
    if not partial:
        assert seen == {f"{cid}__{m}__{rep}" for cid in byid for m in models for rep in (1, 2)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", type=Path)
    p.add_argument("phase", choices=["main", "pilot"])
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    rows = list(collect(read(args.suite), args.phase))
    rows.sort(key=lambda r: (r["case_id"], r["model"], r["repeat"]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)
    )
    print(len(rows), sum(bool(r["review"]) for r in rows))
