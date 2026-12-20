"""Deterministic sampling for independent Neon validation."""

from collections import defaultdict
from hashlib import sha256
from math import ceil
from protocol import check, score


def sample(cases, rows):
    groups = defaultdict(lambda: {"split": [], "control": []})
    for row in rows:
        if row.get("prior_neon"):
            continue
        cid = row["case_id"]
        c = cases[cid]
        chk = check(c, row["answers"])
        # Neon saw a fixed sample selected BEFORE the GPT-6.3 Astra regrade.
        a = row.get("prior_astra", row["first"]["astra"])
        f = row["first"]["fable"]
        split = (score(c, a, chk) >= 90) != (score(c, f, chk) >= 90) or bool(a["critical"]) != bool(
            f["critical"]
        )
        groups[cid]["split" if split else "control"].append(row["blind_id"])
    selected = {}
    jobs = {}
    for cid, g in sorted(groups.items()):

        def key(salt, k):
            return sha256(f"20261220/{salt}/{cid}/{k}".encode()).digest()

        controls = sorted(g["control"], key=lambda k: key("control", k))[:3]
        ids = sorted(g["split"] + controls, key=lambda k: key("order", k))
        for k in ids:
            selected[cid, k] = "control" if k in controls else "split"
        count = ceil(len(ids) / 10)
        for i in range(count):
            jobs[f"{cid}-{i + 1}"] = (cid, ids[i::count])
    return selected, jobs


def validate(cases, rows, samples):
    """Verify inclusion, keep independent grades outside each official score."""
    groups, jobs = sample(cases, rows)
    planned = {(cid, k): (b, i + 1) for b, (cid, keys) in jobs.items() for i, k in enumerate(keys)}
    subsets = defaultdict(list)
    old_pairs = []
    changes = []
    assert len(planned) == len(groups) == 934
    assert len(set((r["case_id"], r["blind_id"]) for r in rows)) == len(rows)
    for row, s in zip(rows, samples, strict=True):
        key = row["case_id"], row["blind_id"]
        prior = row["prior_neon"]
        extra = row.get("validation")
        assert bool(extra) == (key in groups)
        if extra:
            assert not prior and groups[key] == extra["group"]
            assert (extra["batch"], extra["position"]) == planned[key]
        if not prior and not extra:
            continue
        c = cases[row["case_id"]]
        g = prior or extra

        def point(mark):
            assert len(mark["scores"]) == 5 and all(
                type(n) == int and 0 <= n <= 5 for n in mark["scores"]
            )
            assert mark["reason"].strip() and isinstance(mark["critical"], str)
            return score(c, mark, s["checks"])

        total = point(g)
        kind = "prior" if prior else extra["group"]
        s["neon"] = dict(**g, total=total, cohort=kind)
        if row.get("calibration"):
            assert prior and c["tier"] == "기존"
            old_pairs.append((total, point(row["calibration"])))
        a, f = [s["grades"][j] for j in ("astra", "fable")]
        p = s["combined"]
        trio = (a["total"] + f["total"] + total) / 3
        critical = sum(bool(x["critical"]) for x in (a, f, g)) >= 2
        if (p >= 90) != (trio >= 90):
            changes.append(
                dict(
                    cohort=kind,
                    case_id=s["case_id"],
                    model=s["model"],
                    repeat=s["repeat"],
                    astra=a["total"],
                    fable=f["total"],
                    neon=total,
                    official=p,
                    trio=trio,
                )
            )
        subsets[kind].append(
            dict(
                category=c["category"],
                diff=abs(total - p),
                shift=trio - p,
                pass_flip=(p >= 90) != (trio >= 90),
                critical_flip=s["critical"] != critical,
                pass_split=(a["total"] >= 90) != (f["total"] >= 90),
                critical_split=bool(a["critical"]) != bool(f["critical"]),
                near_a=abs(total - a["total"]) < abs(total - f["total"]),
                near_f=abs(total - f["total"]) < abs(total - a["total"]),
            )
        )
    assert len(old_pairs) == 80 and {k: len(v) for k, v in subsets.items()} == dict(
        prior=2110, split=697, control=237
    )

    def summarize(items):
        return dict(
            n=len(items),
            mae=sum(s["diff"] for s in items) / len(items),
            shift=sum(s["shift"] for s in items) / len(items),
            **{
                k: sum(s[k] for s in items)
                for k in (
                    "pass_flip",
                    "critical_flip",
                    "pass_split",
                    "critical_split",
                    "near_a",
                    "near_f",
                )
            },
        )

    return dict(
        changes=changes,
        groups={k: summarize(subsets[k]) for k in ("prior", "split", "control")},
        domains={
            c: {k: sum(s["category"] == c for s in subsets[k]) for k in subsets}
            for c in dict.fromkeys(x["category"] for x in cases.values())
        },
        calibration=dict(
            n=len(old_pairs),
            same=sum(x == y for x, y in old_pairs),
            mae=sum(abs(y - x) for x, y in old_pairs) / len(old_pairs),
            delta=sum(y - x for x, y in old_pairs) / len(old_pairs),
            flips=sum((x >= 90) != (y >= 90) for x, y in old_pairs),
        ),
    )
