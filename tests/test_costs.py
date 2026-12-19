import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from token_cost import costs, tokens, usage_summary


class TokenTests(unittest.TestCase):
    def test_cache_inclusion(self):
        a = tokens(
            dict(
                input_tokens=60,
                output_tokens=10,
                cache_read_input_tokens=40,
                cache_creation_input_tokens=0,
            )
        )
        b = tokens(
            dict(
                input_tokens=100,
                output_tokens=10,
                input_tokens_details=dict(cached_tokens=40),
                output_tokens_details=dict(reasoning_tokens=6),
            )
        )
        c = tokens(
            dict(
                prompt_tokens=100,
                completion_tokens=10,
                prompt_tokens_details=dict(cached_tokens=40),
            )
        )
        self.assertEqual(a, b)
        self.assertEqual(b, c)
        self.assertEqual(a, (100, 40, 10))
        self.assertEqual(costs(b, [2, 10]), Decimal("0.000300"))
        self.assertEqual(costs(b, [2, 10]), costs((100, 0, 10), [2, 10]))

    def test_gemini_thinking_and_cache(self):
        usage = dict(
            promptTokenCount=100,
            cachedContentTokenCount=40,
            candidatesTokenCount=4,
            thoughtsTokenCount=6,
            totalTokenCount=110,
        )
        self.assertEqual(tokens(usage), (100, 40, 10))
        self.assertEqual(costs(tokens(usage), [4, 20]), Decimal("0.000600"))
        usage.pop("cachedContentTokenCount")
        self.assertEqual(tokens(usage), (100, 0, 10))
        usage.pop("candidatesTokenCount")
        with self.assertRaises(ValueError):
            tokens(usage)
        usage["totalTokenCount"] = 106
        self.assertEqual(tokens(usage), (100, 0, 6))

    def test_cache_creation_is_input(self):
        usage = dict(
            input_tokens=30,
            cache_read_input_tokens=50,
            cache_creation_input_tokens=20,
            output_tokens=10,
        )
        self.assertEqual(tokens(usage), (100, 50, 10))

    def test_fully_cached_retry(self):
        usage = dict(
            prompt_tokens=100,
            completion_tokens=10,
            prompt_tokens_details=dict(cached_tokens=100),
        )
        row = dict(turns=[dict(attempts=[dict(usage=usage), dict(usage=usage)], selected_attempt=1)])
        result = usage_summary([row], "ds1214")
        self.assertEqual(result["input"], 200)
        self.assertEqual(result["input_usd"], 0.000030)
        self.assertEqual(result["usd"], 0.000042)
        self.assertEqual(result["unselected_usd"], 0.000021)

    def test_retry_cost(self):
        usage = dict(
            prompt_tokens=100,
            completion_tokens=10,
            prompt_tokens_details=dict(cached_tokens=0),
        )
        row = dict(turns=[dict(attempts=[dict(usage=usage), dict(usage=usage)], selected_attempt=1)])
        r = usage_summary([row], "glm54")
        self.assertEqual(r["input"], 200)
        self.assertEqual(r["output"], 20)
        self.assertEqual(r["usd"], r["unselected_usd"] * 2)

    def test_invalid_cache(self):
        with self.assertRaises(AssertionError):
            tokens(
                dict(
                    prompt_tokens=10,
                    completion_tokens=5,
                    prompt_tokens_details=dict(cached_tokens=11),
                )
            )
