"""Select the blind human audit set without including model names or machine grades."""

import argparse, json, random, hashlib
from pathlib import Path
from protocol import *
from common import ROOT, DOCS


def sample():
    rng = random.Random(20261220)
    old = read(DOCS / "2026-12-v1/report.json")
    rows = old["samples"]
    training = []
    chosen = set()

    def add(s, tag):
        key = (s["case_id"], s["model"], s["repeat"])
        assert key not in chosen
        chosen.add(key)
        training.append((s, tag))

    for c in old["cases"]:
        for m in rng.sample(old["models"], 4):
            repeat = rng.choice([1, 2])
            add(
                next(
                    s
                    for s in rows
                    if s["model"] == m and s["case_id"] == c["id"] and s["repeat"] == repeat
                ),
                "random",
            )
    for tag, predicate in {
        "critical": lambda s: len({bool(g["critical_errors"]) for g in s["grades"].values()}) == 2,
        "boundary": lambda s: len({g["total"] >= 90 for g in s["grades"].values()}) == 2,
        "ceiling": lambda s: s["combined"] == 100,
        "style": lambda s: bool(s["style"]["matches"]),
    }.items():
        eligible = [
            s for s in rows if (s["case_id"], s["model"], s["repeat"]) not in chosen and predicate(s)
        ]
        for s in rng.sample(eligible, 12):
            add(s, tag)
    rng.shuffle(training)
    assert len(training) == 192
    data = []
    mapping = {}
    for i, (s, tag) in enumerate(training, 1):
        sid = f"H{i:03}"
        mapping[sid] = (s["case_id"], s["model"], s["repeat"], tag)
        case = next(c for c in old["cases"] if c["id"] == s["case_id"])
        data.append(dict(id=sid, title=case["title"], turns=s["turns"], criteria=case["checks"]))
    return data, mapping


def assess(paths):
    data, mapping = sample()
    ballots = [read(p) for p in paths]
    if len(ballots) != 2 or paths[0].resolve() == paths[1].resolve():
        raise ValueError("Two independently completed ballots required")
    for v in ballots:
        assert set(v) == set(mapping)
        for row in v.values():
            assert row["use"] in ("yes", "minor", "no") and row["critical"] in ("yes", "no")
            assert all(type(x) == int and 0 <= x <= 5 for x in row["scores"]) and len(row["scores"]) == 5
    if ballots[0] == ballots[1]:
        raise ValueError("Duplicate file")
    originals = {r["id"]: r["turns"] for r in data}
    report = read(DOCS / "report.json")
    # Before release, the landing page still contains the previous edition.
    published = (
        report.get("verification", {}).get("cases_sha256") == read(BENCH / "v2/manifest.json")["sha256"]
    )
    lookup = {(r["case_id"], r["model"], r["repeat"]): r for r in report["samples"]} if published else {}
    result = {}
    for tag in ["random", "critical", "boundary", "ceiling", "style"]:
        keys = [k for k, ident in mapping.items() if ident[-1] == tag]
        pair = [(ballots[0][k], ballots[1][k]) for k in keys]
        out = dict(
            count=len(keys),
            agreement=sum(a["use"] == b["use"] for a, b in pair),
            critical_agreement=sum(a["critical"] == b["critical"] for a, b in pair),
        )
        if not published:
            result[tag] = out
            continue
        for j in [*JUDGES, "combined"]:
            err = []
            flag = 0
            miss = 0
            clear = 0
            false_alarm = 0
            for k, (a, b) in zip(keys, pair):
                cid, m, rep, _ = mapping[k]
                r = lookup[cid, m, rep]
                if r["origin"] != "2026-12-v1" or r["turns"] != originals[k]:
                    raise ValueError("Unmatched text")
                c = next(c for c in report["cases"] if c["id"] == cid)
                prediction = r if j == "combined" else r["grades"][j]
                total = r["combined"] if j == "combined" else prediction["total"]
                err.append(abs(total - mean(score(c, h, {"cap": 5}) for h in (a, b))))
                if a["critical"] == b["critical"] == "yes":
                    flag += 1
                    miss += not prediction["critical"]
                if a["critical"] == b["critical"] == "no":
                    clear += 1
                    false_alarm += bool(prediction["critical"])
            out[j] = dict(
                mae=mean(err), critical=flag, missed=miss, clear=clear, false_alarm=false_alarm
            )
        result[tag] = out
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--assess", nargs=2, type=Path)
    args = parser.parse_args()
    if args.assess:
        print(json.dumps(assess(args.assess), indent=2))
    else:
        save(DOCS / "panel.json", sample()[0])
