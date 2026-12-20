"""Run a fresh evaluation against explicitly configured API-compatible services."""

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request

from common import CASES, MODELS, RUN, read, save

SYSTEM = "요청에 맞는 한국어 결과물만 작성하세요. 메타 설명이나 자기소개를 덧붙이지 마세요. 제시된 자료는 가상의 평가용 자료이며, 명시되지 않은 사실을 임의로 보충하지 마세요."
GEMINI_LIMIT = 65536
SUCCESS = {
    "anthropic": "end_turn",
    "oai": "completed",
    "ollama": "stop",
    "gemini": "STOP",
    "openrouter": "stop",
}
TRUNCATED = ("incomplete", "length", "max_tokens", "MAX_TOKENS")
ROUTES = {
    "anthropic": "messages",
    "oai": "responses",
    "ollama": "chat/completions",
    "openrouter": "chat/completions",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def endpoint(provider, model_id=None):
    base = os.environ.get("BENCH_" + provider.upper() + "_BASE_URL", "").rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise ValueError("Configure an HTTPS API base URL for " + provider)
    if provider == "gemini":
        if not model_id:
            raise ValueError("Gemini requires a model ID")
        return base + "/models/" + urllib.parse.quote(model_id, safe="") + ":generateContent"
    return base + "/" + ROUTES[provider]


def case_hash(case):
    return hashlib.sha256(json.dumps(case, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def unpack(stream, host):
    if host == "oai":
        text = []
        for line in stream:
            if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
                continue
            event = json.loads(line[5:])
            if event["type"] == "response.output_text.delta":
                text.append(event["delta"])
            if event["type"] in ("response.completed", "response.failed", "response.incomplete"):
                d = event["response"]
                return "".join(text), d["status"], d
            if event["type"] == "error":
                raise ValueError("SSE error")
        raise ValueError("missing terminal event")
    d = json.load(stream)
    if host == "gemini":
        c = next(iter(d.get("candidates", [])), {})
        parts = c.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        u = d.get("usageMetadata", {})
        return text, c.get("finishReason"), {"model": d.get("modelVersion"), "usage": u}
    if host == "anthropic":
        return "".join(c["text"] for c in d["content"] if c["type"] == "text"), d["stop_reason"], d
    if host == "openrouter" and "error" in d:
        raise ValueError("Provider error")
    choice = d["choices"][0]
    return choice["message"].get("content") or "", choice["finish_reason"], d


def call(key, messages, limit):
    model = MODELS[key]
    host = model["provider"]

    params = dict(model=model["request_id"])
    if host == "gemini":
        params["maxOutputTokens"] = limit
        body = dict(
            systemInstruction={"parts": [{"text": SYSTEM}]},
            contents=[
                {"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                for m in messages
            ],
            generationConfig={"maxOutputTokens": limit},
        )
    elif host == "oai":
        params.update(max_output_tokens=limit, store=False, stream=True)
        body = dict(params, instructions=SYSTEM, input=messages)
    elif host == "anthropic":
        params.update(max_tokens=limit)
        body = dict(params, system=SYSTEM, messages=messages)
    else:
        params.update(max_tokens=limit, stream=False)
        if host == "ollama":
            params["temperature"] = 1
        body = dict(params, messages=[dict(role="system", content=SYSTEM)] + messages)
    headers = {
        "Content-Type": "application/json",
    }
    if host == "anthropic":
        headers["anthropic-version"] = "2023-06-01"
    req = urllib.request.Request(endpoint(host, model["request_id"]), json.dumps(body).encode(), headers)
    start = time.monotonic()
    result = {"request_settings": params}
    try:
        with urllib.request.build_opener(NoRedirect()).open(
            req, timeout=1500 if limit > 16384 else 360
        ) as r:
            text, finish, data = unpack(r, host)
        result.update(
            text=text,
            finish=finish,
            returned_model=data.get("model"),
            usage={
                k: v
                for k, v in data.get("usage", {}).items()
                if k
                in (
                    "promptTokenCount",
                    "cachedContentTokenCount",
                    "candidatesTokenCount",
                    "thoughtsTokenCount",
                    "totalTokenCount",
                    "input_tokens",
                    "output_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                    "input_tokens_details",
                    "prompt_tokens",
                    "completion_tokens",
                    "prompt_tokens_details",
                    "total_tokens",
                )
            },
        )
        if host == "openrouter" and data["choices"][0].get("error"):
            result["error"] = "provider error"
        elif result["returned_model"] != model["response_id"]:
            result["error"] = "model mismatch"
    except urllib.error.HTTPError as e:
        result.update(error="HTTP " + str(e.code), retry_after=e.headers.get("Retry-After"))
    except Exception as e:
        result.update(error=type(e).__name__)
    result["elapsed_seconds"] = round(time.monotonic() - start, 3)
    return result


def generate(job, limits=(8192, 16384), max_attempts=3):
    case, key, rep, folder = job
    path = RUN / folder / f"{case['id']}__{key}__{rep}.json"
    model = MODELS[key]
    host = model["provider"]
    row = dict(
        case_id=case["id"],
        case_sha256=case_hash(case),
        model=key,
        repeat=rep,
        provider=host,
        requested_model=model["request_id"],
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        status="running",
        turns=[],
    )
    if path.exists():
        row = read(path)
        assert row["case_sha256"] == case_hash(case) and row["requested_model"] == model["request_id"]
        if row["status"] == "failed" and limits[1] > 16384:
            if row["turns"][-1]["attempts"][-1].get("finish") not in TRUNCATED:
                return "failed"
            row["status"] = "running"
        if row["status"] != "running":
            return row["status"]
    messages = []
    for i, prompt in enumerate([case["prompt"]] + case["turns"]):
        messages.append(dict(role="user", content=prompt))
        if len(row["turns"]) == i:
            row["turns"].append(dict(prompt=prompt, attempts=[], selected_attempt=None, text=""))
        turn = row["turns"][i]
        attempts = turn["attempts"]
        while turn["selected_attempt"] is None and len(attempts) < max_attempts:
            if len(attempts) >= 3 and attempts[-1].get("finish") not in TRUNCATED:
                break
            limit = limits[0]
            if host == "openrouter":
                limit = model["max_tokens"]
                if len(attempts) >= 3:
                    limit = model.get("extended_max_tokens", limit)
            elif host == "gemini":
                limit = GEMINI_LIMIT
            elif any(a.get("finish") in TRUNCATED for a in attempts):
                limit = limits[1] if len(attempts) >= 3 else 16384
            a = call(key, messages, limit)
            if a.get("error") in ("HTTP 401", "HTTP 402", "HTTP 403", "model mismatch"):
                raise RuntimeError(f"{key} paused: {a['error']}")
            attempts.append(a)
            if not a.get("error") and a["text"].strip() and a["finish"] == SUCCESS[host]:
                turn.update(selected_attempt=len(attempts) - 1, text=a["text"])
            save(path, row)
            print(
                folder,
                key,
                case["id"],
                rep,
                i + 1,
                a.get("error", a.get("finish")),
                len(a.get("text", "")),
                a["elapsed_seconds"],
                flush=True,
            )
            if turn["selected_attempt"] is None and len(attempts) < max_attempts:
                time.sleep(30 if a.get("error") == "HTTP 429" else 2 * len(attempts))
        if turn["selected_attempt"] is None:
            row["status"] = "failed"
            break
        messages.append(dict(role="assistant", content=turn["text"]))
    else:
        row["status"] = "completed"
    save(path, row)
    return row["status"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", choices=list(MODELS), required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--extend-truncated",
        action="store_true",
        help="Allow a fourth attempt after truncation, using the configured extended limit",
    )
    args = parser.parse_args()
    for model in args.models:
        endpoint(MODELS[model]["provider"], MODELS[model]["request_id"])
    rng = random.Random(20260905)
    work = []
    for case in CASES.values():
        group = [(case, m, r, "results") for m in dict.fromkeys(args.models) for r in (1, 2)]
        rng.shuffle(group)
        work.extend(group)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:

        def run(job):
            if args.extend_truncated:
                return generate(job, limits=(8192, 65536), max_attempts=4)
            return generate(job)

        pending = {pool.submit(run, job) for job in work}
        try:
            for f in concurrent.futures.as_completed(pending):
                f.result()
        except BaseException:
            for f in pending:
                f.cancel()
            raise
