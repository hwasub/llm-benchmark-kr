"""Cross-check the complete published edition against its anonymous first reads."""

import csv
import hashlib
import json
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, pstdev

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/v2"))
from protocol import check, RUBRIC, read
from results import MODELS, PRICES
from extend import validate_extension
from selection import sample
from validation_prompts import generate
from token_cost import costs


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = ROOT / "docs"
        cls.data = read(cls.folder / "report.json")
        cls.raw = ROOT / "data/v2/answers.jsonl"
        cls.addition = cls.raw.with_name("opus56.jsonl")
        cls.reference = list(map(json.loads, cls.raw.read_text().splitlines()))
        cls.extra = list(map(json.loads, cls.addition.read_text().splitlines()))
        cls.rows = cls.reference + cls.extra
        cls.cases = {c["id"]: c for c in cls.data["cases"]}

    def test_public_pages(self):
        for name in ("2026-12-v1", "2026-12-v2-preview", "panel.html", "panel.js", "panel.json"):
            self.assertFalse((self.folder / name).exists(), name)
        for path in [
            *self.folder.glob("*.html"),
            *self.folder.glob("answers/*.html"),
            self.folder / "app.js",
            self.folder / "report.md",
            self.folder / "results.csv",
            self.folder / "summary.json",
        ]:
            text = path.read_text()
            for phrase in (
                "2026-12-v1",
                "2026-12-v2-preview",
                "이전 12월",
                "12월 개정판",
                "블라인드 검토",
                "panel.html",
                "미채택 시도 비용",
                "실사용 성공",
                "성공 답안",
                "비용 효율이 가장 높습니다",
                "서버가 사용량을 반환한 시도만",
            ):
                self.assertFalse(phrase in text, (path, phrase))

    def test_regrade(self):
        v = self.data["verification"]
        self.assertEqual(v["judges"], {"astra": "gpt-6.3-astra", "fable": "claude-fable-5-1"})
        self.assertEqual(v["neon_selection_judges"]["astra"], "gpt-6-astra")
        self.assertEqual(v["style_judges"]["astra"], "gpt-6-astra")
        self.assertEqual(v["reference_batches"], 831)
        self.assertEqual(v["extension_batches"], 120)
        self.assertEqual(v["prompt_batches"], 951)
        change = self.data["regrade"]
        previous = hashlib.sha256()
        by_batch = defaultdict(list)
        flips = 0
        old, new = [], []
        for row, sample in zip(self.reference, self.data["samples"][:6000], strict=True):
            record = row.copy()
            self.assertEqual(record.pop("astra_judge"), v["judges"]["astra"])
            prior = record.pop("prior_astra")
            self.assertEqual(prior["position"], record["first"]["astra"]["position"])
            by_batch[row["batch"], row["round"]].append(prior["position"])
            record["first"] = dict(record["first"], astra=prior)
            previous.update(
                (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
            )
            marks = prior["scores"].copy()
            marks[4] = min(marks[4], sample["checks"]["cap"])
            weights = RUBRIC["weights"][sample["category"]]
            old.append(sum(w * x for w, x in zip(weights, marks, strict=True)) / 5)
            new.append(sample["grades"]["astra"]["total"])
            flips += ((old[-1] + sample["grades"]["fable"]["total"]) >= 180) != (
                sample["combined"] >= 90
            )
        self.assertEqual(len(by_batch), 831)
        for positions in by_batch.values():
            self.assertEqual(sorted(positions), list(range(1, len(positions) + 1)))
        self.assertEqual(
            previous.hexdigest(), "bdd167044724dc695ad85fb699585f11046fd9a3b78eace2062b7f8a5dfdf139"
        )
        self.assertEqual(change["original_sha256"], previous.hexdigest())
        self.assertAlmostEqual(change["before"]["answer_sd"], pstdev(old))
        self.assertAlmostEqual(change["after"]["answer_sd"], pstdev(new))
        self.assertAlmostEqual(
            change["after"]["model_sd"],
            pstdev(
                self.data["scores"]["overall"]["astra"][m] for m in self.data["metrics"]["reference"]
            ),
        )
        self.assertEqual(change["combined_flips"], flips)
        self.assertEqual(change["fell_below_90"] + change["reached_90"], flips)
        self.assertEqual(change["changed"], sum(a != b for a, b in zip(old, new)))
        self.assertFalse("__astra_" in (self.folder / "score-guide.html").read_text())

    def test_repeat_experiment(self):
        old = read(ROOT / "benchmark/v2/experiment-pilot.json")
        now = self.data["experiment"]
        self.assertEqual(now["fable"], old["fable"])
        self.assertEqual(self.data["regrade"]["previous_experiment"], old["astra"])
        self.assertNotEqual(now["astra"], old["astra"])
        for j in (now["astra"], old["astra"], now["fable"]):
            self.assertEqual(len(j["paired"]), 48)
            for k in ("repeat", "reverse", "single"):
                gaps = [abs(x["base"] - x[k]) for x in j["paired"]]
                self.assertEqual(gaps, j[k]["values"])
                self.assertAlmostEqual(mean(gaps), j[k]["mean"])
            for k in ("long", "formal"):
                self.assertEqual(j[k]["n"], 6)

    def test_coverage(self):
        d = self.data
        v = d["verification"]
        self.assertEqual(len(self.reference), 6000)
        self.assertEqual(len(self.extra), 240)
        self.assertEqual(
            v["reference_sha256"], "2a89fe18fe6edad52db0e189c6c61a3e8c67fcae3fca6a5241d6354d8c111b5f"
        )
        self.assertEqual(hashlib.sha256(self.raw.read_bytes()).hexdigest(), v["reference_sha256"])
        self.assertEqual(hashlib.sha256(self.addition.read_bytes()).hexdigest(), v["extension_sha256"])
        self.assertEqual(
            hashlib.sha256(self.raw.read_bytes() + self.addition.read_bytes()).hexdigest(), v["sha256"]
        )
        validate_extension(read(ROOT / "benchmark/v2/cases.json"), self.reference, self.extra)
        self.assertEqual(PRICES["rates"]["opus56"], [4, 20])
        self.assertTrue(all(r["returned_model"] == "claude-opus-5-6" for r in self.extra))
        self.assertEqual(
            hashlib.sha256((ROOT / "benchmark/v2/cases.json").read_bytes()).hexdigest(),
            v["cases_sha256"],
        )
        self.assertEqual(v["cases_sha256"], read(ROOT / "benchmark/v2/manifest.json")["sha256"])
        self.assertEqual((v["answers"], v["turns"], v["initial"]), (6240, 7280, 12480))
        self.assertEqual(set(d["judges"]), {"astra", "fable"})
        self.assertEqual(
            Counter(c["category"] for c in self.cases.values()), {k: 10 for k in d["categories"]}
        )
        self.assertEqual(len(self.rows), 6240)
        self.assertEqual(
            {(r["case_id"], r["model"], r["repeat"]) for r in self.rows},
            {(c, m, i) for c in self.cases for m in MODELS for i in (1, 2)},
        )
        self.assertEqual(len(d["pairwise_ci"]), 325)
        self.assertTrue(all(0 <= p <= 1 for p in d["adjusted_p"].values()))
        self.assertEqual(d["verification"], read(self.folder / "verification.json"))
        self.assertEqual(
            read(self.folder / "summary.json"), {k: v for k, v in d.items() if k != "samples"}
        )
        for c in d["categories"]:
            self.assertEqual(
                read(self.folder / "answers" / (c + ".json")),
                [s for s in d["samples"] if s["category"] == c],
            )

    def test_scores_and_costs(self):
        scores = defaultdict(list)
        usage = defaultdict(Counter)
        flags = Counter()
        for r, s in zip(self.rows, self.data["samples"], strict=True):
            c = self.cases[r["case_id"]]
            self.assertEqual(set(s["grades"]), {"astra", "fable"})
            self.assertEqual([t["text"] for t in s["turns"]], r["answers"])
            self.assertEqual(s["checks"], check(c, r["answers"]))
            self.assertFalse(r["review"])
            totals = []
            for j in ("astra", "fable"):
                g = r["first"][j]
                capped = g["scores"][:4] + [min(g["scores"][4], s["checks"]["cap"])]
                total = (
                    sum(
                        w * mark
                        for w, mark in zip(RUBRIC["weights"][c["category"]], capped, strict=True)
                    )
                    / 5
                )
                self.assertEqual(total, s["grades"][j]["total"])
                totals.append(total)
            self.assertEqual(mean(totals), s["combined"])
            scores[r["model"]].append(s["combined"])
            for a in r["calls"]:
                usage[r["model"]].update(input=a["input"], output=a["output"])
            if s.get("neon"):
                g = s["neon"]
                group = g["cohort"]
                flags[group] += int((s["combined"] >= 90) != (sum(totals) + g["total"] >= 270))
        with (self.folder / "results.csv").open(encoding="utf-8-sig") as csvfile:
            lines = list(csv.reader(csvfile))
        self.assertEqual(len(lines), 27)
        for m, x in scores.items():
            self.assertAlmostEqual(self.data["scores"]["overall"]["combined"][m], mean(x))
            row = next(r for r in lines if r[0] == MODELS[m]["name"])
            self.assertEqual(float(row[1]), round(mean(x), 4))
            c = usage[m]
            self.assertAlmostEqual(
                float(costs((c["input"], 0, c["output"]), PRICES["rates"][m])), float(row[12])
            )
        for group, n in flags.items():
            self.assertEqual(n, self.data["validation"]["groups"][group]["pass_flip"])

    def test_metrics(self):
        d = self.data
        metrics = d["metrics"]
        models = metrics["reference"]
        self.assertEqual(set(d["models"]) - set(models), {"opus56"})
        self.assertEqual(models, read(ROOT / "benchmark/v2/reference-models.json"))
        self.assertEqual(len(models), 25)

        def standard(values):
            mu = mean(values[m] for m in models)
            sd = pstdev(values[m] for m in models)
            return {m: (x - mu) / sd for m, x in values.items()}

        a, f = (standard(d["scores"]["overall"][j]) for j in ("astra", "fable"))
        self.assertEqual(metrics["calibration"]["weights"], {"astra": 0.5, "fable": 0.5})
        expected = standard({m: (a[m] + f[m]) / 2 for m in d["models"]})
        for m in d["models"]:
            self.assertAlmostEqual(metrics["tscore"]["scores"][m], 50 + 10 * expected[m])
        # Count all lower and tied scores in the reference answers, excluding both own repeats.
        cases = defaultdict(list)
        for sample in d["samples"]:
            cases[sample["case_id"]].append(sample)
        wins = Counter()
        for answers in cases.values():
            for judge in ("astra", "fable"):
                for sample in answers:
                    m = sample["model"]
                    score = sample["grades"][judge]["total"]
                    others = [
                        s["grades"][judge]["total"]
                        for s in answers
                        if s["model"] in models and s["model"] != m
                    ]
                    wins[m] += sum(n < score for n in others) + 0.5 * others.count(score)
        for m in d["models"]:
            n = 48 if m in models else 50
            self.assertAlmostEqual(metrics["win"]["scores"][m], 100 * wins[m] / (120 * 2 * 2 * n))
        with (self.folder / "results.csv").open(encoding="utf-8-sig") as fp:
            rows = {r["모델"]: r for r in csv.DictReader(fp)}
        for key, heading in (("tscore", "T점수"), ("win", "상대 승률 (%)")):
            metric = metrics[key]
            self.assertEqual(len(metric["pairwise_ci"]), 325)
            self.assertEqual(set(metric["pairwise_ci"]), set(metric["adjusted_p"]))
            self.assertAlmostEqual(mean(metric["scores"][m] for m in models), 50)
            for m, val in metric["scores"].items():
                self.assertEqual(float(rows[d["names"][m]][heading]), round(val, 4))
                low, high = metric["ci"][m]
                self.assertTrue(low <= val <= high)

    def test_blinded_selection(self):
        chosen, batches = sample(self.cases, self.reference)
        self.assertEqual(Counter(chosen.values()), {"split": 697, "control": 237})
        controls = Counter(cid for (cid, k), v in chosen.items() if v == "control")
        self.assertEqual(len(controls), 79)
        self.assertEqual(set(controls.values()), {3})
        self.assertEqual(len(batches), 133)
        self.assertEqual(sample(self.cases, list(reversed(self.reference)))[0], chosen)
        self.assertEqual(sum(bool(r["prior_neon"]) for r in self.reference), 2110)
        self.assertEqual(sum(bool(r.get("calibration")) for r in self.reference), 80)
        for r in self.reference:
            key = r["case_id"], r["blind_id"]
            self.assertEqual(key in chosen, bool(r.get("validation")))
            if key in chosen:
                self.assertFalse(r["prior_neon"])
                self.assertEqual(chosen[key], r["validation"]["group"])
        for b, prompt in generate(self.cases, self.reference):
            self.assertTrue(all(k in prompt for k in batches[b][1]))
            self.assertNotIn('"prior_neon"', prompt)
            self.assertNotIn('"validation"', prompt)

    def test_style_denominator(self):
        d = self.data
        self.assertEqual(sum(s["style"] is not None for s in d["samples"]), 5311)
        subset = [s for s in d["samples"] if s["matched_style"]]
        self.assertEqual(len(subset), 3588)
        self.assertTrue(all(s["style"] is not None for s in subset))
        self.assertEqual(set(Counter(s["case_id"] for s in subset).values()), {52})
        self.assertEqual(set(Counter(s["model"] for s in subset).values()), {138})
        self.assertEqual(
            sum(bool(s["style"]["matches"]) for s in subset), d["style"]["overall"]["shared"]
        )
