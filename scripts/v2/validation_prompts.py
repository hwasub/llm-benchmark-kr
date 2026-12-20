"""Recreate the exact 133 blind validation prompts locally without contacting models."""

import argparse
import json
from collections import Counter
from pathlib import Path
from protocol import BENCH, read
from common import ROOT
from judging import prompt_for, SYSTEM
from selection import sample


def generate(cases, rows):
    groups, jobs = sample(cases, rows)
    index = {(r["case_id"], r["blind_id"]): r["answers"] for r in rows}
    assert Counter(groups.values()) == {"split": 697, "control": 237}
    for batch, (cid, order) in jobs.items():
        answers = {key: index[cid, key] for key in order}
        yield batch, SYSTEM + "\n" + prompt_for(cases[cid], answers, "initial", Path("main"), order)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    cases = {c["id"]: c for c in read(BENCH / "v2/cases.json")}
    data = ROOT / "data/v2/answers.jsonl"
    rows = [json.loads(line) for line in data.read_text().splitlines()]
    args.destination.mkdir(exist_ok=True, parents=True)
    for batch, text in generate(cases, rows):
        (args.destination / (batch + ".txt")).write_text(text)
