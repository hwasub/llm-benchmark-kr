"""Usage from recorded attempts. Rates are quoted in USD per million tokens."""

from decimal import Decimal

from common import BENCH, MODELS, read

PRICES = read(BENCH / "prices_2026-12-19.json")


def tokens(usage):
    # Anthropic read tokens are separate. The other two services include them in input.
    if "cache_read_input_tokens" in usage:
        hit = usage["cache_read_input_tokens"]
        assert usage["cache_creation_input_tokens"] == 0, "Add cache write charges before pricing"
        inputs = usage["input_tokens"] + hit
        outputs = usage["output_tokens"]
    elif "input_tokens" in usage:
        details = usage["input_tokens_details"]
        hit = details["cached_tokens"]
        assert details.get("cache_write_tokens", 0) == 0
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
    inputs, hit, outputs = triple
    normal, cached, output = map(lambda v: Decimal(str(v)), rates)
    return ((inputs - hit) * normal + hit * cached + outputs * output) / PRICES["per_tokens"]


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
    if m in PRICES["peak"]:
        result["peak_usd"] = float(costs((inputs, hits, outputs), PRICES["peak"][m]))
    return result
