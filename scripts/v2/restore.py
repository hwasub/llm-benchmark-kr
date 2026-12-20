"""Import unchanged legacy answers, never legacy grades, for a paired revision."""

from protocol import *
from generate import case_hash
from common import CASES, ROOT
import argparse


def restore(suite, base):
    cases = {c["id"]: c for c in suite}
    seen = set()
    for line in (ROOT / "data/answers.jsonl").read_text().splitlines():
        r = json.loads(line)
        cid, m, rep = r["case_id"], r["model"], r["repeat"]
        case = cases[cid]
        assert all(case[k] == CASES[cid][k] for k in ["prompt", "length", "turns", "checks"])
        k = f"{cid}__{m}__{rep}"
        assert k not in seen
        seen.add(k)
        path = base / "results" / (k + ".json")
        unit = dict(
            case_id=cid,
            model=m,
            repeat=rep,
            case_sha256=case_hash(case),
            status="completed",
            origin="2026-12-v1",
            calls=r["calls"],
            turns=[{"text": s} for s in r["answers"]],
        )
        if path.exists():
            if unit != read(path):
                raise ValueError("Cannot overwrite " + k)
        else:
            save(path, unit)
    assert len(seen) == len(CASES) * len(MODELS) * 2
    print(len(seen), "unchanged answers imported without grades")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", type=Path)
    restore(read(p.parse_args().suite), RUN / "v2/main")
