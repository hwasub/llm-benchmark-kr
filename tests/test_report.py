"""Offline contract tests for the published dataset."""

import io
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
from generate import SYSTEM, call, endpoint, unpack
from style_results import RULES


class Report(unittest.TestCase):
    def test_models_cases(self):
        self.assertEqual(len(MODELS), 17)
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
        self.assertEqual(sum(len(s["turns"]) for s in report["samples"]), 1428)
        self.assertEqual(len((DOCS / "results.csv").read_text().splitlines()), 18)

    def test_service_must_be_explicit(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                endpoint("anthropic")
            os.environ["BENCH_ANTHROPIC_BASE_URL"] = "https://example.org/v1/"
            self.assertEqual(endpoint("anthropic"), "https://example.org/v1/messages")

    @patch.dict(os.environ, {"BENCH_GEMINI_BASE_URL": "https://example.org/v1beta/"})
    @patch("urllib.request.build_opener")
    def test_gemini_dialogue(self, opener):
        response = {
            "modelVersion": "gemini-4-carbon",
            "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1, "totalTokenCount": 4},
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {
                        "parts": [
                            {"thought": True, "text": "hidden"},
                            {"text": "좋", "thoughtSignature": "private"},
                            {"text": "아요"},
                        ]
                    },
                }
            ],
        }
        opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
        history = [
            {"role": role, "content": str(i)} for i, role in enumerate(("user", "assistant", "user"))
        ]
        result = call("carbon", history, 65536)
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(
            request.full_url, "https://example.org/v1beta/models/gemini-4-carbon:generateContent"
        )
        data = json.loads(request.data)
        self.assertEqual([m["role"] for m in data["contents"]], ["user", "model", "user"])
        self.assertEqual(data["systemInstruction"]["parts"][0]["text"], SYSTEM)
        self.assertEqual(data["generationConfig"]["maxOutputTokens"], 65536)
        self.assertEqual(result["text"], "좋아요")
        self.assertEqual(result["finish"], "STOP")
        self.assertNotIn("error", result)
        self.assertNotIn("private", json.dumps(result))
        opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
        self.assertEqual(call("neon", history, 65536)["error"], "model mismatch")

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
