"""Rescore fixed December batches with the native Codex subscription, preserving blind order."""

import argparse
import concurrent.futures as futures
import hashlib
import json
import random
import subprocess
import threading
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

from protocol import BENCH, DECEMBER_JUDGES, check, read, save, score
from judging import grade, prompt_for, SYSTEM

MODEL = DECEMBER_JUDGES["astra"]
ORIGINAL = "bdd167044724dc695ad85fb699585f11046fd9a3b78eace2062b7f8a5dfdf139"


def encode(row):
    return (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def merge(source, destination, output):
    """Commit only a full pass, retaining the previous judge for the frozen Neon sample."""
    if hashlib.sha256(source.read_bytes()).hexdigest() != ORIGINAL:
        raise ValueError("Expected the original December records")
    replacement = {}
    for name, case, answers, rows in batches(source):
        doc = read(destination / (name + ".json"))
        verify(doc, case, answers)
        for pos, sid in enumerate(doc["order"], 1):
            replacement[case["id"], sid] = dict(**doc["grades"][sid], position=pos)
    assert len(replacement) == 6000
    content = bytearray()
    for row in map(json.loads, source.read_text().splitlines()):
        row["prior_astra"] = row["first"]["astra"]
        row["first"]["astra"] = replacement.pop((row["case_id"], row["blind_id"]))
        row["astra_judge"] = MODEL
        content.extend(encode(row))
    assert not replacement
    temp = output.with_suffix(".tmp")
    temp.write_bytes(content)
    temp.replace(output)


def comparison(cases, rows, samples):
    """Check that every non-Astra field matches the old publication byte for byte."""
    original = hashlib.sha256()
    old, new, fable, models = [], [], [], []
    for record, sample in zip(rows, samples, strict=True):
        rebuilt = record.copy()
        assert rebuilt.pop("astra_judge") == MODEL
        prior = rebuilt.pop("prior_astra")
        assert prior["position"] == record["first"]["astra"]["position"]
        rebuilt["first"] = dict(record["first"], astra=prior)
        original.update(encode(rebuilt))
        old.append(score(cases[record["case_id"]], prior, sample["checks"]))
        new.append(sample["grades"]["astra"]["total"])
        fable.append(sample["grades"]["fable"]["total"])
        models.append(record["model"])
    assert original.hexdigest() == ORIGINAL

    def describe(values):
        by_model = defaultdict(list)
        for m, value in zip(models, values, strict=True):
            by_model[m].append(value)
        return dict(
            mean=mean(values),
            answer_sd=pstdev(values),
            perfect=values.count(100),
            model_sd=pstdev(mean(g) for g in by_model.values()),
            fable_mae=mean(abs(x - y) for x, y in zip(values, fable)),
        )

    return dict(
        original_sha256=ORIGINAL,
        before=describe(old),
        after=describe(new),
        changed=sum(a != b for a, b in zip(old, new)),
        mae=mean(abs(a - b) for a, b in zip(old, new)),
        fell_below_90=sum(a + f >= 180 > b + f for a, b, f in zip(old, new, fable)),
        reached_90=sum(a + f < 180 <= b + f for a, b, f in zip(old, new, fable)),
        combined_flips=sum((a + f >= 180) != (b + f >= 180) for a, b, f in zip(old, new, fable)),
    )


def batches(source):
    cases = {c["id"]: c for c in read(BENCH / "v2/cases.json")}
    groups = defaultdict(list)
    for line in source.read_text().splitlines():
        row = json.loads(line)
        groups[(row["batch"], row["round"])].append(row)
    assert len(groups) == 831 and sum(map(len, groups.values())) == 6000
    for (batch, number), rows in groups.items():
        rows.sort(key=lambda r: r["first"]["astra"]["position"])
        case = cases[rows[0]["case_id"]]
        answers = {r["blind_id"]: r["answers"] for r in rows}
        assert len(answers) == len(rows)
        assert all(
            r["case_id"] == case["id"]
            and r["batch_size"] == len(rows)
            and r["first"]["astra"]["position"] == i
            for i, r in enumerate(rows, 1)
        )
        yield f"{batch}-r{number}", case, answers, rows


def digest(case, answers):
    prompt = SYSTEM + "\n" + prompt_for(case, answers, "initial", Path("main"), list(answers))
    return hashlib.sha256(prompt.encode()).hexdigest()


def verify(doc, case, answers):
    assert doc["judge"] == MODEL and doc["digest"] == digest(case, answers)
    assert doc["order"] == list(answers) and set(doc["grades"]) == set(answers)
    for k, g in doc["grades"].items():
        assert len(g["scores"]) == 5 and all(type(n) is int and 0 <= n <= 5 for n in g["scores"])
        assert g["reason"].strip() and isinstance(g["critical"], str)
        assert 0 <= score(case, g, check(case, answers[k])) <= 100


def run(source, destination, workers):
    stop = threading.Event()
    tasks = []
    for name, case, answers, _ in batches(source):
        path = destination / (name + ".json")
        if path.exists():
            verify(read(path), case, answers)
        else:
            tasks.append((path, case, answers))
    random.Random(20261220).shuffle(tasks)
    print("pending", len(tasks), sum(len(t[2]) for t in tasks), flush=True)

    def work(job):
        path, case, answers = job
        for attempt in range(3):
            if stop.is_set():
                return False
            try:
                start = time.monotonic()
                grades = grade(case, answers, "astra", "initial", Path("main"), list(answers))
                doc = dict(judge=MODEL, digest=digest(case, answers), order=list(answers), grades=grades)
                verify(doc, case, answers)
                save(path, doc)
                print("ok", path.stem, len(answers), round(time.monotonic() - start, 1), flush=True)
                return True
            except RuntimeError as e:
                print("pause", path.stem, str(e)[:80], flush=True)
                stop.set()
                return False
            except (ValueError, TypeError, KeyError, AssertionError, subprocess.TimeoutExpired) as e:
                print("retry", path.stem, type(e).__name__, flush=True)
                if attempt < 2:
                    time.sleep(5)
        return False

    with futures.ThreadPoolExecutor(workers) as pool:
        if sum(pool.map(work, tasks)) != len(tasks):
            raise SystemExit("Incomplete. Resume with the same command.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--merge", type=Path, help="Collect already scored batches into a new JSONL file")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Regrading requires assertions")
    if args.merge:
        merge(args.source, args.destination, args.merge)
    else:
        run(args.source, args.destination, args.workers)
