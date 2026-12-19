"""Exact evidence checks for the supplementary language review."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from style_results import annotate, clean, counts, overlap


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.text = "다음 분기에는 안내를 실시할 예정입니다."
        self.a = dict(rule="K1", quote="안내를 실시할 예정입니다.", turn=1, reason="기능동사")
        self.b = dict(self.a, quote="안내를 실시할")
        self.turns = [dict(text=self.text)]
        self.packet = dict(samples=[dict(sample_id="X", turns=[dict(assistant=self.text)])])

    def test_citation_must_be_literal(self):
        self.assertEqual(clean({"X": [self.a]}, self.packet), {"X": [self.a]})
        for change in [
            dict(quote="안내를 실시합니다."),
            dict(turn=2),
            dict(rule="K6"),
            dict(quote="안내"),
        ]:
            with self.assertRaises(ValueError):
                clean({"X": [dict(self.a, **change)]}, self.packet)
        with self.assertRaises(ValueError):
            clean({}, self.packet)

    def test_agreement_requires_same_rule_and_passage(self):
        self.assertTrue(overlap(self.turns, self.a, self.b))
        self.assertFalse(overlap(self.turns, self.a, dict(self.b, rule="K2")))
        self.assertFalse(overlap(self.turns, self.a, dict(self.b, turn=2)))
        self.assertFalse(overlap(self.turns, self.a, dict(self.b, quote="다음 분기에는 안내를")))
        self.assertFalse(overlap([dict(text=self.text * 2)], self.a, self.b))

    def test_count_each_answer_once(self):
        samples = [dict(sample_id="X", turns=self.turns), dict(sample_id="Y", turns=self.turns)]
        annotate(
            samples,
            {
                "X": dict(astra=[self.a], fable=[self.b, self.a]),
                "Y": dict(astra=[self.a], fable=[dict(self.b, rule="23")]),
            },
        )
        self.assertEqual(
            counts(samples), dict(completed=2, astra=2, fable=2, both=2, shared=1, rules={"K1": 1})
        )
