"""Resume anonymous quality grading, blind second reads, and two independent style passes."""

import argparse, concurrent.futures as cf, hashlib, random, time, secrets, threading
from pathlib import Path
from protocol import *
from produce import PILOT
from judging import grade, Pause
from generate import case_hash
from common import save, read


def manifest(cases, models, width, base):
    path = base / "schedule.json"
    fingerprint = case_hash([cases, models, width])
    if path.exists():
        obj = read(path)
        if obj["digest"] != fingerprint:
            raise ValueError("Roster or prompts changed")
        return obj["batches"]
    rng = random.SystemRandom()
    batches = {}
    for case in cases:
        cid = case["id"]
        group = [f"{cid}__{m}__{r}" for m in models for r in (1, 2)]
        rng.shuffle(group)
        for i in range(0, len(group), width):
            batches[f"{cid}-{i // width + 1}"] = {
                "case": cid,
                "keys": {"R" + secrets.token_hex(3): name for name in group[i : i + width]},
            }
    save(path, dict(digest=fingerprint, batches=batches))
    return batches


def run(suite, phase, route, workers, wait=True, only=None, route_limit=None):
    base = RUN / "v2" / phase
    pilot = phase == "pilot"
    cases = read(suite)
    batches = manifest(cases, PILOT if pilot else list(MODELS), 8 if pilot else 10, base)
    by_id = {c["id"]: c for c in cases}
    active = {}
    unavailable = set()
    failed = set()
    ready = {}
    reread = {}
    judges = list(JUDGES)
    metered = {}
    enabled = only or judges

    def output(k):
        b, j, s = k
        return base / "grades" / s / j / (b + ".json")

    # Do not silently mix an earlier judge's cached grades into a new run.
    for judge in enabled:
        for stage in ("initial", "review", "style"):
            for path in (base / "grades" / stage / judge).glob("*.json"):
                if read(path)["judge"] != judge_model(judge, stage, base):
                    raise ValueError(f"Cached judge mismatch in {path}. Use a separate run directory.")

    def attempt(k):
        b, j, stage = k
        case = by_id[batches[b]["case"]]
        answers = reread[b] if stage == "review" else ready[b]
        order = sorted(answers)
        random.Random(hashlib.sha256(str(k).encode()).digest()).shuffle(order)
        for n in range(3):
            try:
                result = grade(case, answers, j, stage, base, order, route)
                save(
                    output(k),
                    dict(
                        judge=judge_model(j, stage, base),
                        order=order,
                        grades=result,
                        route=route if j == "neon" else "native",
                    ),
                )
                print("ok", *k, len(order), flush=True)
                return
            except Pause:
                raise
            except RuntimeError:
                if n == 2:
                    raise Pause("Check subscription or judge availability")
            except Exception as exc:
                print("retry", *k, type(exc).__name__, flush=True)
            time.sleep(4 * (n + 1))
        raise ValueError("Validation retries exhausted")

    def collect():
        for b, p in batches.items():
            if b not in ready:
                paths = {sid: base / "results" / (s + ".json") for sid, s in p["keys"].items()}
                if not all(f.exists() for f in paths.values()):
                    continue
                rows = {sid: read(f) for sid, f in paths.items()}
                if any(r["status"] != "completed" for r in rows.values()):
                    continue
                assert all(r["case_sha256"] == case_hash(by_id[p["case"]]) for r in rows.values())
                ready[b] = {sid: [t["text"] for t in r["turns"]] for sid, r in rows.items()}
            if b not in reread and all(output((b, j, "initial")).exists() for j in judges):
                levels = [read(output((b, j, "initial")))["grades"] for j in judges]
                case = by_id[p["case"]]
                reread[b] = {
                    sid: a
                    for sid, a in ready[b].items()
                    if reasons(case, [g[sid] for g in levels], check(case, a), sid)
                }

    pools = {j: cf.ThreadPoolExecutor(n) for j, n in zip(judges, workers)}
    try:
        while True:
            for k, f in list(active.items()):
                if not f.done():
                    continue
                del active[k]
                if exc := f.exception():
                    print("blocked", *k, type(exc).__name__, str(exc)[:65], flush=True)
                    failed.add(k)
                    if isinstance(exc, Pause):
                        unavailable.add(k[1])
            collect()
            if route_limit is not None:
                for f in (base / "meter").glob("*.json"):
                    if f not in metered:
                        record = read(f)
                        metered[f] = record["usd"] if record.get("route", "gemini") == route else 0
                if sum(metered.values()) >= route_limit:
                    if "neon" not in unavailable:
                        print(route, "grading budget reached", flush=True)
                    unavailable.add("neon")
            for j, limit in zip(judges, workers):
                if j not in enabled or j in unavailable:
                    continue
                slots = limit - sum(k[1] == j for k in active)
                if slots <= 0:
                    continue
                for stage in ("review", "initial", "style"):
                    if stage == "style" and j == "neon":
                        continue
                    for b in ready:
                        if slots == 0:
                            break
                        if stage == "review" and not reread.get(b):
                            continue
                        k = b, j, stage
                        if k in active or k in failed or output(k).exists():
                            continue
                        active[k] = pools[j].submit(attempt, k)
                        slots -= 1
            if not active and (not wait or len(ready) == len(batches) or unavailable):
                if failed:
                    raise SystemExit("Missing grades. Resume after checking logs.")
                return
            time.sleep(4)
    finally:
        for p in pools.values():
            p.shutdown()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", type=Path)
    p.add_argument("--phase", choices=["pilot", "main"], required=True)
    p.add_argument("--route", choices=["gemini", "openrouter"], default="openrouter")
    p.add_argument("--workers", type=int, nargs=3, default=[2, 2, 3])
    p.add_argument("--only", nargs="+", choices=list(JUDGES))
    p.add_argument("--route-limit", type=float)
    p.add_argument("--available-only", action="store_true")
    a = p.parse_args()
    run(a.suite, a.phase, a.route, a.workers, not a.available_only, a.only, a.route_limit)
