"""Generate one evaluation partition. API base URLs are supplied by the environment."""

import argparse, concurrent.futures as cf, random, sys, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import RUN, MODELS, read, save
import generate as gen

PILOT = ["fable52", "astra63", "neon", "luna6", "flash5", "solarmini45", "minimax4", "motif3"]


def resume_transient(path, case, m):
    if not path.exists():
        return
    row = read(path)
    if row["status"] != "failed":
        return
    if row["case_sha256"] != gen.case_hash(case) or row["requested_model"] != MODELS[m]["request_id"]:
        raise ValueError("Record mismatch")
    t = row["turns"][-1]
    kept = []
    for a in t["attempts"]:
        if not a.get("usage") and a.get("error") in (
            "HTTP 429",
            "HTTP 502",
            "HTTP 503",
            "HTTP 504",
            "TimeoutError",
            "URLError",
        ):
            t.setdefault("unmetered_attempts", []).append(a)
        else:
            kept.append(a)
    if len(kept) < len(t["attempts"]) and len(kept) < 3 and t["selected_attempt"] is None:
        t["attempts"] = kept
        row["status"] = "running"
        save(path, row)


def produce(suite, models, folder, workers):
    rng = random.Random(25122026)
    jobs = []
    for case in suite:
        group = [(case, m, r, folder) for m in models for r in (1, 2)]
        rng.shuffle(group)
        jobs.extend(group)
    stops = set()
    locks = {m: threading.Semaphore(32 if m == "motif3" else 9) for m in models}

    def task(job):
        case, m, r, _ = job
        provider = MODELS[m]["provider"]
        with locks[m]:
            if provider in stops:
                return
            try:
                path = RUN / folder / f"{case['id']}__{m}__{r}.json"
                resume_transient(path, case, m)
                progress = gen.generate(job)
                if progress == "failed":
                    p = RUN / folder / f"{case['id']}__{m}__{r}.json"
                    if read(p)["turns"][-1]["attempts"][-1].get("finish") in gen.TRUNCATED:
                        gen.generate(job, limits=(8192, 65536), max_attempts=4)
            except RuntimeError as e:
                print("pause", provider, str(e), flush=True)
                stops.add(provider)

    with cf.ThreadPoolExecutor(workers) as pool:
        list(pool.map(task, jobs))
    if stops:
        raise SystemExit("Provider unavailable: " + ",".join(sorted(stops)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("suite", type=Path)
    p.add_argument("--phase", choices=["pilot", "main"], required=True)
    p.add_argument("--models", choices=list(MODELS), nargs="+")
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    models = args.models or (PILOT if args.phase == "pilot" else list(MODELS))
    produce(read(args.suite), list(dict.fromkeys(models)), "v2/" + args.phase + "/results", args.workers)
