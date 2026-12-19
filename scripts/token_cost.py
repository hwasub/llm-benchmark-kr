"""Usage from recorded attempts. Rates are quoted in USD per million tokens."""

from decimal import Decimal

from common import BENCH, MODELS, read

PRICES = read(BENCH / "prices_2026-12-19.json")


def tokens(usage):
    # Anthropic read tokens are separate. The other services include them in input.
    if "promptTokenCount" in usage:
        inputs = usage["promptTokenCount"]
        hit = usage.get("cachedContentTokenCount", 0)
        outputs = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
        if usage["totalTokenCount"] != inputs + outputs:
            raise ValueError("Unexpected Gemini token breakdown")
    elif "cache_read_input_tokens" in usage:
        hit = usage["cache_read_input_tokens"]
        inputs = usage["input_tokens"] + hit + usage["cache_creation_input_tokens"]
        outputs = usage["output_tokens"]
    elif "input_tokens" in usage:
        details = usage["input_tokens_details"]
        hit = details["cached_tokens"]
        inputs = usage["input_tokens"]
        outputs = usage["output_tokens"]
    else:
        inputs = usage["prompt_tokens"]
        outputs = usage["completion_tokens"]
        hit = usage["prompt_tokens_details"]["cached_tokens"]
    assert 0 <= hit <= inputs and outputs >= 0
    assert usage.get("total_tokens", inputs + outputs) == inputs + outputs
    return inputs, hit, outputs


def costs(triple, rates):
    """Charge all input tokens once at the model's standard rate."""
    inputs, _, outputs = triple
    normal, output = (Decimal(str(v)) for v in rates)
    return (inputs * normal + outputs * output) / PRICES["per_tokens"]


def usage_summary(records, m):
    turns = [t for d in records for t in d["turns"]]
    entries = [
        (tokens(a["usage"]), i == t["selected_attempt"])
        for t in turns
        for i, a in enumerate(t["attempts"])
    ]
    inputs, hits, outputs = (sum(col) for col in zip(*(triple for triple, _ in entries)))
    rates = PRICES["rates"][m]
    usd = costs((inputs, hits, outputs), rates)
    unselected = sum(costs(v, rates) for v, ok in entries if not ok)
    assert usd == sum(costs(v, rates) for v, _ in entries)
    result = dict(
        requests=len(entries),
        input=inputs,
        cached_input=hits,
        output=outputs,
        input_usd=float(costs((inputs, hits, 0), rates)),
        output_usd=float(costs((0, 0, outputs), rates)),
        usd=float(usd),
        unselected_usd=float(unselected),
        source=MODELS[m]["provider"],
    )
    return result
