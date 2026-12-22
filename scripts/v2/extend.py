"""Generate, grade and collect the December addendum separately from the frozen run."""

import argparse
import hashlib
import json
import random
import subprocess
import threading
import time
from collections import Counter
from concurrent import futures
from pathlib import Path

from collect import calls_for
from common import ROOT
from generate import case_hash
from judging import SYSTEM, grade, prompt_for
from produce import produce
from protocol import BENCH, LOCAL, MODELS, RUN, judge_model, read, save
from regrade import encode
from review import manifest

V = BENCH / "v2"
EXT = read(V / "extension.json")
BASE = RUN / "v2/opus56"
SOURCE = ROOT / "data/v2/answers.jsonl"
CASES = read(V / "cases.json")


def generate(workers):
    produce(CASES, list(EXT["models"]), "v2/opus56/results", workers)
    for c in CASES:
        for rep in (1, 2):
            record(c, f"{c['id']}__opus56__{rep}")


def record(case, key):
    r = read(BASE / "results" / (key + ".json"))
    assert r["status"] == "completed" and r["case_sha256"] == case_hash(case)
    assert r["model"] == "opus56" and r["case_id"] == case["id"]
    assert key == f"{r['case_id']}__{r['model']}__{r['repeat']}"
    calls_for(case, r)
    return r


def fingerprint(c, texts, phase, order):
    prompt = SYSTEM + "\n" + prompt_for(c, texts, phase, BASE, order)
    return hashlib.sha256(prompt.encode()).hexdigest()


def evaluate(args):
    coverage = Counter(
        r["case_id"] for r in map(json.loads, SOURCE.read_text().splitlines()) if r["style"]
    )
    common = {cid for cid, n in coverage.items() if n == 50}
    assert len(common) == 69
    batches = manifest(CASES, ["opus56"], 2, BASE)
    todo = []
    output = []
    start = [c["id"] for c in CASES].index(args.start_case) if args.start_case else 0
    if start and args.action != "grade":
        raise ValueError("Only grading can start at a later question")
    for c in CASES[start:]:
        batch = c["id"] + "-1"
        keys = batches[batch]["keys"]
        if args.action == "grade" and args.ready_only:
            paths = [BASE / "results" / (key + ".json") for key in keys.values()]
            if not all(p.exists() and read(p)["status"] == "completed" for p in paths):
                continue
        records = {sid: record(c, key) for sid, key in keys.items()}
        texts = {sid: [t["text"] for t in r["turns"]] for sid, r in records.items()}
        packets = {}
        for phase in ["initial", "style"] if c["id"] in common else ["initial"]:
            for j in LOCAL:
                path = BASE / "grades" / phase / j / (batch + ".json")
                order = sorted(keys)
                random.Random(f"{phase}/{j}/{batch}").shuffle(order)
                meta = {
                    "judge": judge_model(j, phase, BASE),
                    "order": order,
                    "digest": fingerprint(c, texts, phase, order),
                }
                if not path.exists():
                    todo.append((path, c, texts, phase, j, meta))
                    continue
                doc = read(path)
                assert all(doc[k] == v for k, v in meta.items())
                assert set(doc["grades"]) == set(keys)
                packets[phase, j] = doc
        if args.action == "grade":
            continue
        if todo:
            raise ValueError(f"Missing {todo[0][0]}")
        for sid, r in records.items():
            first, style, provenance = {}, {}, {}
            for (phase, j), doc in packets.items():
                position = doc["order"].index(sid) + 1
                provenance[phase + "/" + j] = {
                    "judge": doc["judge"],
                    "digest": doc["digest"],
                    "position": position,
                }
                value = doc["grades"][sid]
                if phase == "initial":
                    first[j] = dict(value, position=position)
                else:
                    style[j] = value
            output.append(
                {
                    "case_id": c["id"],
                    "model": r["model"],
                    "repeat": r["repeat"],
                    "origin": "opus56",
                    "batch": c["id"] + "-extension",
                    "batch_size": len(keys),
                    "round": 1,
                    "blind_id": sid,
                    "answers": texts[sid],
                    "calls": calls_for(c, r),
                    "unmetered": sum(len(t.get("unmetered_attempts", [])) for t in r["turns"])
                    + sum(not a.get("usage") for t in r["turns"] for a in t["attempts"]),
                    "first": first,
                    "review": {},
                    "style": style,
                    "packets": provenance,
                    "returned_model": MODELS[r["model"]]["response_id"],
                }
            )
    if args.action == "grade":
        run(todo, args.workers)
    else:
        assert len(output) == 240
        validate_extension(CASES, list(map(json.loads, SOURCE.read_text().splitlines())), output)
        path = args.output
        path.with_suffix(".tmp").write_bytes(b"".join(map(encode, output)))
        path.with_suffix(".tmp").replace(path)


def run(todo, workers):
    stopped = threading.Event()

    def work(job):
        path, c, texts, phase, j, meta = job
        for attempt in range(3):
            if stopped.is_set():
                return False
            try:
                grades = grade(c, texts, j, phase, BASE, meta["order"])
                assert set(grades) == set(texts)
                save(path, dict(meta, grades=grades))
                print("ok", phase, j, c["id"], flush=True)
                return True
            except RuntimeError as exc:
                print("pause", phase, j, c["id"], str(exc), flush=True)
                stopped.set()
                return False
            except (ValueError, TypeError, KeyError, AssertionError, subprocess.TimeoutExpired) as exc:
                print("retry", phase, j, c["id"], type(exc).__name__, flush=True)
                if attempt < 2:
                    time.sleep(5)
        return False

    print("pending", len(todo), flush=True)
    with futures.ThreadPoolExecutor(workers) as pool:
        if sum(pool.map(work, todo)) != len(todo):
            raise SystemExit("Incomplete. Resume with the same command.")


def validate_extension(cases, original, rows):
    """Rebuild each blind prompt without the private schedule or CLI logs."""
    assert len(rows) == 240
    all_ids = {(r["case_id"], r["blind_id"]) for r in original + rows}
    assert len(all_ids) == len(original) + len(rows)
    coverage = Counter(r["case_id"] for r in original if r["style"])
    for c in cases:
        pair = [r for r in rows if r["case_id"] == c["id"]]
        assert len(pair) == 2 and {r["repeat"] for r in pair} == {1, 2}
        texts = {r["blind_id"]: r["answers"] for r in pair}
        style = coverage[c["id"]] == 50
        phases = ["initial", "style"] if style else ["initial"]
        for r in pair:
            assert r["model"] == r["origin"] == "opus56"
            assert r["returned_model"] == EXT["models"]["opus56"]["response_id"]
            assert r["batch_size"] == 2 and r["batch"] == c["id"] + "-extension"
            assert not {"prior_astra", "prior_neon", "validation", "calibration"}.intersection(r)
            assert bool(r["style"]) == style
            assert set(r["packets"]) == {f"{p}/{j}" for p in phases for j in LOCAL}
        for phase in phases:
            for j in LOCAL:
                key = phase + "/" + j
                ordered = sorted(pair, key=lambda r: r["packets"][key]["position"])
                order = [r["blind_id"] for r in ordered]
                digest = fingerprint(c, texts, phase, order)
                for i, r in enumerate(ordered, 1):
                    assert r["packets"][key] == {
                        "judge": judge_model(j, phase, BASE),
                        "position": i,
                        "digest": digest,
                    }
                    if phase == "initial":
                        assert r["first"][j]["position"] == i


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["generate", "grade", "collect"])
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument(
        "--ready-only", action="store_true", help="Grade complete pairs while generation is running"
    )
    parser.add_argument("--start-case", help="Grade from this question onwards")
    parser.add_argument("--output", type=Path, default=BASE / "opus56.jsonl")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXT["base_sha256"]
    assert hashlib.sha256((V / "cases.json").read_bytes()).hexdigest() == EXT["cases_sha256"]
    MODELS.update(EXT["models"])
    if args.action == "generate":
        generate(args.workers)
    else:
        evaluate(args)


if __name__ == "__main__":
    main()
