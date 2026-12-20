"""Independent checks for the new grading protocol, archived records and public pilot."""

import csv, json, sys, unittest
from pathlib import Path
from collections import Counter
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "v2"))
from protocol import check, reasons, score, JUDGES, read
from results import decode
from panel import sample


class ProtocolTests(unittest.TestCase):
    def test_raw_json(self):
        case = {"rules": dict(fields=dict(name=4)), "length": None, "prompt": "", "turns": []}
        for t in [
            '{"name":"12345"}',
            '{"name":"a","name":"b"}',
            '{"name":3}',
            '{"name":"가","b":1}',
            '```json\n{"name":"가"}\n```',
        ]:
            self.assertTrue(check(case, [t])["errors"])
        self.assertFalse(check(case, ['{"name":"가"}'])["errors"])

    def test_turns(self):
        case = {
            "rules": dict(caps=[5, 4, 6], forbid=["초안"], once=["{x}"]),
            "length": None,
            "prompt": "",
            "turns": ["", ""],
        }
        self.assertFalse(check(case, ["초안", "수정", "{x}"])["errors"])
        self.assertEqual(check(case, ["초안", "너무나도 깁니다", "{x}"])["cap"], 2)
        self.assertTrue(check(case, ["A", "B", "{x}{x}"])["errors"])

    def test_review(self):
        c = {"category": "general"}
        mark = lambda v, a=False: dict(scores=v, critical="사실 오류" if a else "")
        perfect = mark([5] * 5)
        chk = {"errors": [], "cap": 5}
        self.assertIn("항목", reasons(c, [perfect, perfect, mark([5, 5, 5, 5, 3])], chk, "A"))
        self.assertIn("중대 오류", reasons(c, [perfect, perfect, mark([5] * 5, True)], chk, "A"))
        self.assertIn("총점", reasons(c, [perfect, perfect, mark([4, 4, 5, 5, 5])], chk, "A"))
        self.assertEqual(score(c, perfect, {"cap": 3}), 96)

    def test_panel(self):
        data, keys = sample()
        self.assertEqual(data, read(ROOT / "docs/panel.json"))
        self.assertEqual(len({v[:3] for v in keys.values()}), 192)
        self.assertEqual(
            Counter(v[-1] for v in keys.values()),
            dict(random=144, critical=12, boundary=12, ceiling=12, style=12),
        )
        self.assertTrue(all(set(r) == {"id", "turns", "title", "criteria"} for r in data))

    def test_pilot(self):
        folder = ROOT / "docs/2026-12-v2-preview"
        d = read(folder / "report.json")
        c = {x["id"]: x for x in d["cases"]}
        getkey = lambda r: (r["case_id"], r["model"], r["repeat"])
        samples = {getkey(r): r for r in d["samples"]}
        rows = [json.loads(line) for line in (ROOT / "data/v2/pilot.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), len(c) * 8 * 2)
        self.assertEqual(len(samples), len(rows))
        for r in rows:
            self.assertEqual(decode(c[r["case_id"]], r), samples.pop(getkey(r)))
        self.assertFalse(samples)
        self.assertEqual(len(d["pairwise_ci"]), 28)
        for m in d["models"]:
            selected = [s for s in d["samples"] if s["model"] == m]
            avg = mean(
                mean(s["combined"] for s in selected if s["category"] == g) for g in d["categories"]
            )
            self.assertAlmostEqual(avg, d["scores"]["overall"]["combined"][m])
            self.assertAlmostEqual(
                sum(s["usage"]["usd"] for s in selected), d["cost"]["models"][m]["usd"]
            )
        self.assertTrue(all(0 <= x <= 1 for x in d["adjusted_p"].values()))
