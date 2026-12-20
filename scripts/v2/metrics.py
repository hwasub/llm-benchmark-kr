"""December model comparisons. Calibration and opponents stay fixed when a model is added."""

from statistics import mean, pstdev
from results import inference

WEIGHTS = {"astra": 0.5, "fable": 0.5}


def compare_metrics(report, reference):
    models = report["models"]
    assert len(reference) == len(set(reference)) == 25 and set(reference) <= set(models)
    scores = report["scores"]["overall"]
    totals = {(c["id"], m): [] for c in report["cases"] for m in models}
    for sample in report["samples"]:
        totals[sample["case_id"], sample["model"]].append(
            {j: sample["grades"][j]["total"] for j in WEIGHTS}
        )
    assert all(len(rows) == 2 for rows in totals.values())

    def scale(values):
        return {"mean": mean(values), "sd": pstdev(values)}

    scales = {j: scale([scores[j][m] for m in reference]) for j in WEIGHTS}

    def weighted(row):
        return sum(w * (row[j] - scales[j]["mean"]) / scales[j]["sd"] for j, w in WEIGHTS.items())

    final = scale([weighted({j: scores[j][m] for j in WEIGHTS}) for m in reference])

    def tscore(row):
        return 50 + 10 * (weighted(row) - final["mean"]) / final["sd"]

    # Linear calibration permits averaging the contributions of resampled questions.
    # Never refit the reference distribution on a bootstrap sample.
    def win_rate(cid, m):
        opponents = [n for n in reference if n != m]
        return 100 * mean(
            (a[j] > b[j]) + 0.5 * (a[j] == b[j])
            for n in opponents
            for a in totals[cid, m]
            for b in totals[cid, n]
            for j in WEIGHTS
        )

    def summarize(metric):
        rows = {c["id"]: [metric(c["id"], m) for m in models] for c in report["cases"]}
        point = dict(zip(models, map(mean, zip(*rows.values()))))
        order = sorted(models, key=point.get, reverse=True)
        ordered = {cid: [row[models.index(m)] for m in order] for cid, row in rows.items()}
        ci, pairs, p, span = inference(report["cases"], order, ordered, report["verification"]["rounds"])
        return dict(scores=point, ci=ci, pairwise_ci=pairs, adjusted_p=p, rank_span=span)

    return dict(
        reference=reference,
        calibration=dict(weights=WEIGHTS, judges=scales, combined=final),
        tscore=summarize(lambda cid, m: mean(map(tscore, totals[cid, m]))),
        win=summarize(win_rate),
    )
