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
from protocol import check, RUBRIC, MODELS, read
from selection import sample
from validation_prompts import generate
from token_cost import costs, PRICES


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = ROOT / "docs"
        cls.data = read(cls.folder / "report.json")
        cls.raw = ROOT / "data/v2/answers.jsonl"
        cls.rows = [json.loads(line) for line in cls.raw.read_text().splitlines()]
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

    def test_coverage(self):
        d = self.data
        v = d["verification"]
        self.assertEqual(hashlib.sha256(self.raw.read_bytes()).hexdigest(), v["sha256"])
        self.assertEqual(
            hashlib.sha256((ROOT / "benchmark/v2/cases.json").read_bytes()).hexdigest(),
            v["cases_sha256"],
        )
        self.assertEqual(v["cases_sha256"], read(ROOT / "benchmark/v2/manifest.json")["sha256"])
        self.assertEqual((v["answers"], v["turns"], v["initial"]), (6000, 7000, 12000))
        self.assertEqual(set(d["judges"]), {"astra", "fable"})
        self.assertEqual(
            Counter(c["category"] for c in self.cases.values()), {k: 10 for k in d["categories"]}
        )
        self.assertEqual(len(self.rows), 6000)
        self.assertEqual(
            {(r["case_id"], r["model"], r["repeat"]) for r in self.rows},
            {(c, m, i) for c in self.cases for m in MODELS for i in (1, 2)},
        )
        self.assertEqual(len(d["pairwise_ci"]), 300)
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
        self.assertEqual(len(lines), 26)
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
        self.assertEqual(set(models), set(d["models"]))
        self.assertEqual(len(models), 25)

        def standard(values):
            mu = mean(values.values())
            sd = pstdev(values.values())
            return {m: (x - mu) / sd for m, x in values.items()}

        a, f = (standard(d["scores"]["overall"][j]) for j in ("astra", "fable"))
        expected = standard({m: 0.4 * a[m] + 0.6 * f[m] for m in models})
        for m in models:
            self.assertAlmostEqual(metrics["tscore"]["scores"][m], 50 + 10 * expected[m])
        # Count all lower and tied scores in the 48 other answers, excluding both own repeats.
        cases = defaultdict(list)
        for sample in d["samples"]:
            cases[sample["case_id"]].append(sample)
        wins = Counter()
        for answers in cases.values():
            for judge in ("astra", "fable"):
                for sample in answers:
                    m = sample["model"]
                    score = sample["grades"][judge]["total"]
                    others = [s["grades"][judge]["total"] for s in answers if s["model"] != m]
                    wins[m] += sum(n < score for n in others) + 0.5 * others.count(score)
        for m in models:
            self.assertAlmostEqual(metrics["win"]["scores"][m], 100 * wins[m] / (120 * 2 * 2 * 48))
        with (self.folder / "results.csv").open(encoding="utf-8-sig") as fp:
            rows = {r["모델"]: r for r in csv.DictReader(fp)}
        for key, heading in (("tscore", "T점수"), ("win", "상대 승률 (%)")):
            metric = metrics[key]
            self.assertEqual(len(metric["pairwise_ci"]), 300)
            self.assertEqual(set(metric["pairwise_ci"]), set(metric["adjusted_p"]))
            self.assertAlmostEqual(mean(metric["scores"].values()), 50)
            for m, val in metric["scores"].items():
                self.assertEqual(float(rows[d["names"][m]][heading]), round(val, 4))
                low, high = metric["ci"][m]
                self.assertTrue(low <= val <= high)

    def test_blinded_selection(self):
        chosen, batches = sample(self.cases, self.rows)
        self.assertEqual(Counter(chosen.values()), {"split": 697, "control": 237})
        controls = Counter(cid for (cid, k), v in chosen.items() if v == "control")
        self.assertEqual(len(controls), 79)
        self.assertEqual(set(controls.values()), {3})
        self.assertEqual(len(batches), 133)
        self.assertEqual(sample(self.cases, list(reversed(self.rows)))[0], chosen)
        self.assertEqual(sum(bool(r["prior_neon"]) for r in self.rows), 2110)
        self.assertEqual(sum(bool(r.get("calibration")) for r in self.rows), 80)
        for r in self.rows:
            key = r["case_id"], r["blind_id"]
            self.assertEqual(key in chosen, bool(r.get("validation")))
            if key in chosen:
                self.assertFalse(r["prior_neon"])
                self.assertEqual(chosen[key], r["validation"]["group"])
        for b, prompt in generate(self.cases, self.rows):
            self.assertTrue(all(k in prompt for k in batches[b][1]))
            self.assertNotIn('"prior_neon"', prompt)
            self.assertNotIn('"validation"', prompt)

    def test_style_denominator(self):
        d = self.data
        self.assertEqual(sum(s["style"] is not None for s in d["samples"]), 5173)
        subset = [s for s in d["samples"] if s["matched_style"]]
        self.assertEqual(len(subset), 3450)
        self.assertTrue(all(s["style"] is not None for s in subset))
        self.assertEqual(set(Counter(s["case_id"] for s in subset).values()), {50})
        self.assertEqual(set(Counter(s["model"] for s in subset).values()), {138})
        self.assertEqual(
            sum(bool(s["style"]["matches"]) for s in subset), d["style"]["overall"]["shared"]
        )
