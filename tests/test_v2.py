"""Independent checks for the new grading protocol, archived records and public pilot."""

import csv, json, sys, unittest
from pathlib import Path
from collections import Counter
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "v2"))
from protocol import check, reasons, score, JUDGES, read
from results import decode, midranks
from diagnostics import repeated, screen
from panel import sample
from experiment import controls


class ProtocolTests(unittest.TestCase):
    def test_tied_ranks(self):
        self.assertEqual(midranks(dict(a=1, b=1, c=3, d=4)), [1.5, 1.5, 3, 4])

    def test_numeric_screen(self):
        rules = read(ROOT / "benchmark/v2/diagnostics.json")
        key = "dialogue_7"

        def find(text):
            r = dict(case_id=key, model="test", repeat=1, turns=[{}, {}, dict(text=text)])
            return screen([r], {key: {}}, rules)[key]["absent"]

        self.assertFalse(find("총액 **4만 3천 원**, 잔액 2,000원"))
        self.assertEqual(find("143000원 12000원")[0]["missing"], ["43,000원", "2,000원"])

    def test_repeat_exclusions(self):
        cases = {k: dict(prompt="하나 둘 셋 넷", turns=[], source_id=k // 2) for k in range(3)}
        samples = [
            dict(case_id=k, turns=[dict(text="하나 둘 셋 넷. 검토해 주시면 감사할 것 같습니다.")])
            for k in cases
        ]
        self.assertEqual(repeated(samples[:2], cases), {})
        self.assertEqual(
            repeated(samples, cases), {"검토해 주시면 감사할 것": 2, "주시면 감사할 것 같습니다": 2}
        )

    def test_experiment(self):
        for c, mode, ans, order in controls():
            self.assertEqual(set(ans), set(order))
            for turns in ans.values():
                self.assertEqual(len(turns), len(c["turns"]) + 1)
                self.assertTrue(all(isinstance(text, str) for text in turns))
        d = read(ROOT / "benchmark/v2/experiment.json")
        self.assertEqual(set(d), {"astra", "fable"})
        for v in d.values():
            self.assertEqual(len(v["paired"]), 48)
            for name in ("repeat", "reverse", "single"):
                values = [abs(r[name] - r["base"]) for r in v["paired"]]
                self.assertEqual(values, v[name]["values"])
                self.assertAlmostEqual(mean(values), v[name]["mean"])
            for name in ("long", "formal"):
                self.assertEqual(v[name]["n"], 6)
                self.assertAlmostEqual(mean(v[name]["values"]), v[name]["mean"])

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
        for v in d["agreement"].values():
            for k in ("initial_flags", "final_flags"):
                self.assertEqual(sum(v[k].values()), len(rows))
            self.assertAlmostEqual(v["critical"], 100 * (1 - v["final_flags"]["one"] / len(rows)))
        for m in d["models"]:
            selected = [s for s in d["samples"] if s["model"] == m]
            avg = mean(
                mean(s["combined"] for s in selected if s["category"] == g) for g in d["categories"]
            )
            self.assertAlmostEqual(avg, d["scores"]["overall"]["combined"][m])
            self.assertAlmostEqual(avg, d["reliability"][m]["fresh"])
            self.assertAlmostEqual(
                sum(s["usage"]["usd"] for s in selected), d["cost"]["models"][m]["usd"]
            )
        self.assertTrue(all(0 <= x <= 1 for x in d["adjusted_p"].values()))
