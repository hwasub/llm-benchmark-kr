"""Offline contract tests for the published dataset."""

import io
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from decimal import Decimal

from build import decode
from common import CASES, ARCHIVE, MODELS, ROOT, read
from evaluate import batches, validate
from generate import SYSTEM, call, endpoint, generate, unpack
from style_results import RULES
from token_cost import PRICES, costs, tokens


DOCS = ARCHIVE / "2026-12-v1"


class Report(unittest.TestCase):
    def test_models_cases(self):
        self.assertEqual(len(MODELS), 25)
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
        self.assertEqual(sum(len(s["turns"]) for s in report["samples"]), 2100)
        self.assertEqual(len((DOCS / "results.csv").read_text().splitlines()), 26)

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

    @patch.dict(os.environ, {"BENCH_OPENROUTER_BASE_URL": "https://example.org/api/v1/"})
    @patch("urllib.request.build_opener")
    def test_openrouter_dialogue(self, opener):
        keys = [k for k, m in MODELS.items() if m["provider"] == "openrouter"]
        self.assertEqual(len(keys), 8)
        for key in keys:
            model = MODELS[key]
            response = {
                "model": model["response_id"],
                "choices": [
                    {"finish_reason": "stop", "message": {"content": "답안", "reasoning": "hidden"}}
                ],
                "usage": {
                    "prompt_tokens": 110,
                    "completion_tokens": 20,
                    "total_tokens": 130,
                    "prompt_tokens_details": {"cached_tokens": 50},
                    "completion_tokens_details": {"reasoning_tokens": 15},
                    "cost": 1,
                },
            }
            opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
            history = [
                {"role": role, "content": str(i)} for i, role in enumerate(("user", "assistant", "user"))
            ]
            result = call(key, history, model["max_tokens"])
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, "https://example.org/api/v1/chat/completions")
            data = json.loads(request.data)
            self.assertEqual(data["model"], model["request_id"])
            self.assertEqual(data["max_tokens"], 16384 if key == "gemma4" else 65536)
            self.assertEqual(data["messages"], [{"role": "system", "content": SYSTEM}] + history)
            self.assertNotIn("temperature", data)
            self.assertNotIn("error", result)
            self.assertEqual(result["text"], "답안")
            self.assertNotIn("hidden", json.dumps(result))
            self.assertNotIn("cost", result["usage"])
            self.assertEqual(tokens(result["usage"]), (110, 50, 20))
        self.assertEqual(costs((110, 50, 20), PRICES["rates"]["solarmini45"]), Decimal("0.0000057"))

    @patch("generate.time.sleep")
    @patch("generate.call")
    def test_openrouter_truncation(self, request, sleep):
        request.side_effect = [{"text": "", "finish": "length", "elapsed_seconds": 1}] * 3 + [
            {"text": "답안", "finish": "stop", "elapsed_seconds": 1}
        ]
        with (
            TemporaryDirectory() as d,
            patch("generate.RUN", Path(d)),
            patch("sys.stdout", io.StringIO()),
        ):
            job = (CASES["general_1"], "motif3", 1, "results")
            self.assertEqual(generate(job), "failed")
            self.assertEqual(generate(job, limits=(8192, 65536), max_attempts=4), "completed")
        self.assertEqual([c.args[2] for c in request.call_args_list], [65536, 65536, 65536, 131072])

    def test_openrouter_error(self):
        with self.assertRaises(ValueError):
            unpack(io.BytesIO(b'{"error":{"code":502}}'), "openrouter")

    def test_extract_public_delta(self):
        stream = [
            b'data: {"type":"response.reasoning_text.delta","delta":"ignore"}',
            b'data: {"type":"response.output_text.delta","delta":"ok"}',
            b'data: {"type":"response.completed","response":{"status":"completed"}}',
        ]
        self.assertEqual(unpack(stream, "oai")[:2], ("ok", "completed"))
        with self.assertRaises(ValueError):
            unpack(stream[:-1], "oai")

    def test_separate_openrouter_groups(self):
        groups = [
            ["solar4", "motif3", "midm3", "gemma4", "nano5", "flash5"],
            ["minimax4"],
            ["solarmini45"],
        ]
        rows = {f"{rep}-{m}": {"model": m} for group in groups for m in group for rep in (1, 2)}
        result = list(batches(rows, groups))
        self.assertEqual([(n, len(ids)) for n, ids in result], [(0, 12), (12, 2), (14, 2)])
        self.assertEqual([{rows[k]["model"] for k in ids} for _, ids in result], list(map(set, groups)))
        self.assertEqual([len(ids) for _, ids in batches(rows, [list(MODELS)])], [12, 4])

    def test_ids(self):
        with self.assertRaises(AssertionError):
            validate([{"sample_id": "a"}], dict(samples=[dict(sample_id="b")]))
