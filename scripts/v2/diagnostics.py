"""Supplementary text checks. These never change grades, caps or pass counts."""

import re
import unicodedata
from collections import defaultdict


def normalized(text):
    return unicodedata.normalize("NFKC", text).replace("**", "").replace("__", "")


def phrases(text):
    for line in re.split(r"[.!?。！？\n]+", normalized(text)):
        words = re.findall(r"[가-힣A-Za-z0-9]+", line)
        for i in range(len(words) - 3):
            yield " ".join(words[i : i + 4])


def repeated(samples, cases):
    """Count phrases found in at least two distinct sources for one model."""
    copies = defaultdict(set)
    for s in samples:
        c = cases[s["case_id"]]
        given = {phrase for t in [c["prompt"], *c["turns"]] for phrase in phrases(t)}
        for t in s["turns"]:
            for phrase in set(phrases(t["text"])) - given:
                copies[phrase].add(c["source_id"])
    return dict(sorted((k, len(v)) for k, v in copies.items() if len(v) > 1))


def screen(samples, cases, specs):
    checks = {}
    for cid, specs_for_case in specs.items():
        if cid not in cases:
            continue
        entries = [s for s in samples if s["case_id"] == cid]
        absent = []
        for s in entries:
            missing = [
                title
                for title, turn, pattern in specs_for_case
                if not re.search(pattern, normalized(s["turns"][turn - 1]["text"]))
            ]
            if missing:
                absent.append(dict(model=s["model"], repeat=s["repeat"], missing=missing))
        checks[cid] = dict(expected=[t for t, _, _ in specs_for_case], n=len(entries), absent=absent)
    return checks
