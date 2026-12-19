"""Offline contract tests for the published dataset."""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import decode
from common import CASES, DOCS, MODELS, ROOT, read
from evaluate import validate
from generate import endpoint, unpack
from style_results import RULES


class Report(unittest.TestCase):
    def test_models_cases(self):
        self.assertEqual(len(MODELS), 13)
        self.assertEqual(sum(len(c["checks"]) for c in CASES.values()), 133)
        self.assertEqual(len(RULES), 33)
        self.assertTrue(all(t.endswith("?") for c in CASES.values() for t in c["checks"]))

    def test_every_answer(self):
        report = read(DOCS / "report.json")
        actual = {}
        for s in report["samples"]:
            key = s["case_id"], s["model"], s["repeat"]
            self.assertNotIn(key, actual)
            actual[key] = s
        expected = {(cid, m, r) for cid in CASES for m in MODELS for r in (1, 2)}
        self.assertEqual(set(actual), expected)
        for line in (ROOT / "data/answers.jsonl").read_text().splitlines():
            key, _, sample = decode(json.loads(line))
            self.assertEqual(actual.pop(key), sample)
        self.assertFalse(actual)
        for key in ("input", "output", "usd", "requests", "cached_input"):
            self.assertAlmostEqual(
                sum(s["usage"][key] for s in report["samples"]), report["cost"]["total"][key]
            )
        self.assertEqual(sum(len(s["turns"]) for s in report["samples"]), 1092)
        self.assertEqual(len((DOCS / "results.csv").read_text().splitlines()), 14)

    def test_service_must_be_explicit(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                endpoint("anthropic")
            os.environ["BENCH_ANTHROPIC_BASE_URL"] = "https://example.org/v1/"
            self.assertEqual(endpoint("anthropic"), "https://example.org/v1/messages")

    def test_extract_public_delta(self):
        stream = [
            b'data: {"type":"response.reasoning_text.delta","delta":"ignore"}',
            b'data: {"type":"response.output_text.delta","delta":"ok"}',
            b'data: {"type":"response.completed","response":{"status":"completed"}}',
        ]
        self.assertEqual(unpack(stream, "oai")[:2], ("ok", "completed"))
        with self.assertRaises(ValueError):
            unpack(stream[:-1], "oai")

    def test_ids(self):
        with self.assertRaises(AssertionError):
            validate([{"sample_id": "a"}], dict(samples=[dict(sample_id="b")]))
