"""Local-model proposer backend for the RSI loops (Ollama, OpenAI-compatible chat).

The recursive and frozen proposer arms may use a locally hosted model instead of the
Anthropic API. Token usage is recorded with the same event kinds as the provider path so
the existing budget accounting applies unchanged. Local models are slower and their token
counts carry no cost, but they still respect the run's declared token and wall-time budgets.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from uuid import uuid4

DEFAULT_OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")


def _post(ollama_url, endpoint, payload, timeout):
    request = urllib.request.Request(ollama_url + endpoint, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


def _iter_values(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _iter_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_values(item)


def _extract_sources(content, count):
    """Recover the requested JSON list of Python source strings from raw model output.

    Accepts a bare array or a {"sources": [...]} wrapper at any nesting depth, with or
    without markdown fences, as the first JSON value found in the content. List items may
    be strings or {"source"/"code"/"source_code": ...} wrappers; extra items beyond the
    requested count are dropped, never fewer accepted.
    """
    text = (content or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```\s*$", "", text)
    decoder = json.JSONDecoder()
    for index in range(len(text)):
        candidate = text[index:].lstrip()
        try:
            value, _ = decoder.raw_decode(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(value, (dict, list)):
            continue
        for node in _iter_values(value):
            if isinstance(node, dict) and isinstance(node.get("sources"), list):
                value = node["sources"]
                break
        if isinstance(value, list):
            sources = []
            for item in value:
                if isinstance(item, str) and item.strip():
                    sources.append(item)
                elif isinstance(item, dict):
                    wrapped = next((item.get(key) for key in ("source", "code", "source_code")
                                    if isinstance(item.get(key), str) and item.get(key).strip()), None)
                    if wrapped:
                        sources.append(wrapped)
            if len(sources) >= count:
                return sources[:count]
    raise ValueError("Local proposal did not contain a JSON array of exactly the requested number of source strings")


def _call(model, system, user_payload, max_output_tokens, timeout, ollama_url):
    """One bounded chat call; falls back to the native endpoint when the model emits only reasoning."""
    started = time.monotonic()
    deadline = started + timeout
    base = {"model": model, "stream": False, "num_ctx": 32768}
    remaining = max(1.0, deadline - time.monotonic())
    attempts = []
    for endpoint, messages_key, extra in (
        ("/v1/chat/completions", "openai",
         {"max_tokens": max_output_tokens, "reasoning_effort": "none"}),
        ("/api/chat", "native",
         {"think": False, "options": {"num_predict": max_output_tokens, "num_ctx": 32768}}),
    ):
        payload = {**base, **extra,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_payload}]}
        try:
            response = _post(ollama_url, endpoint, payload, min(timeout, remaining))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
            attempts.append({"endpoint": endpoint, "error": str(exc)[:200]})
            remaining = max(1.0, deadline - time.monotonic())
            continue
        if messages_key == "openai":
            message = response["choices"][0]["message"]
            usage = response.get("usage", {})
            content = message.get("content") or ""
            reasoning_chars = len(message.get("reasoning") or "")
            done_reason = response["choices"][0].get("finish_reason")
            tokens = {"input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
                      "prompt_tokens_details": usage.get("prompt_tokens_details")}
        else:
            message = response.get("message", {})
            content = message.get("content") or ""
            reasoning_chars = len(message.get("reasoning") or "")
            done_reason = response.get("done_reason")
            tokens = {"input_tokens": response.get("prompt_eval_count"), "output_tokens": response.get("eval_count")}
        attempts.append({"endpoint": endpoint, "reasoning_chars": reasoning_chars, "done_reason": done_reason,
                         "content_chars": len(content), "content_head": content[:400].replace("\n", " ")})
        if content.strip():
            return content, tokens, attempts, response
        remaining = max(1.0, deadline - time.monotonic())
    raise ValueError("Local model returned no content on any endpoint: " + json.dumps(attempts))


def _call_structured(model, system, user_payload, count, max_output_tokens, timeout, ollama_url):
    """Grammar-constrained proposal call: the model cannot emit malformed JSON.

    Uses Ollama's native structured output so unescaped quotes and array-size drift are
    rejected at the decoder level instead of by the host parser.
    """
    started = time.monotonic()
    deadline = started + timeout
    payload = {
        "model": model, "stream": False, "think": False,
        "format": {"type": "object",
                   "properties": {"sources": {"type": "array", "items": {"type": "string"},
                                              "minItems": count, "maxItems": count}},
                   "required": ["sources"]},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_payload}],
        "options": {"num_predict": max_output_tokens, "num_ctx": 32768},
    }
    response = _post(ollama_url, "/api/chat", payload, min(timeout, max(1.0, deadline - started)))
    message = response.get("message", {})
    content = message.get("content") or ""
    attempts = [{"endpoint": "/api/chat", "format": "json_schema", "reasoning_chars": len(message.get("reasoning") or ""),
                 "done_reason": response.get("done_reason"), "content_chars": len(content),
                 "content_head": content[:400].replace("\n", " ")}]
    if not content.strip():
        raise ValueError("Local model returned no content under structured output")
    return content, {"input_tokens": response.get("prompt_eval_count"),
                     "output_tokens": response.get("eval_count")}, attempts


def _reserve(call_id, estimated_input_tokens, max_output_tokens, record_usage):
    record_usage({"kind": "rsi_provider_reservation", "call_id": call_id,
                  "reserved_tokens": estimated_input_tokens + max_output_tokens,
                  "input_estimate": "characters_over_four", "provider": "ollama"})


RETRY_HINT = ("\n\nYour previous response was not accepted. Return ONLY a JSON object with a \"sources\" array "
              "containing exactly {count} complete Python source strings, each defining solve(task) and "
              "propose(source, feedback, count, generation, seed). No commentary, no markdown fences.")
LAST_RETRY_HINT = ("\n\nYour last two responses were not accepted. Output ONLY one JSON object with a \"sources\" "
                   "array of exactly {count} complete, non-empty Python source strings. End the object immediately "
                   "after the closing bracket. Do not explain anything.")


def local_codes(parent, proposal, feedback, count, model, request, remaining_tokens, timeout, checkpoint):
    """Ollama-backed successors for code-level RSI; mirrors ai_codes' contract.

    The primary call uses grammar-constrained output; a proposal that still does not parse
    falls back to the OpenAI-compatible endpoint with corrective instructions, up to two
    further attempts, before the call is reported as failed. Every provider call is
    recorded in the usage ledger.
    """
    system = ("Write successors of a MicroPython aquaculture research agent. Return only a JSON object "
              '{"sources": [ ... exactly the requested number of complete Python source strings ... ]}. '
              "Every source must define solve(task) and propose(source, feedback, count, generation, seed). "
              "Only math/json and Python builtins are available. No host files, network or evaluator access. "
              "Improve solving and how descendants propose code. Output ONLY the JSON object, no commentary, "
              "no markdown fences. Current agent instruction: " + proposal["instruction"])
    user_payload = json.dumps({"source": parent, "development": feedback, "count": count})
    estimated_input = (len(system) + len(user_payload) + 3) // 4
    call_id = str(uuid4())
    _reserve(call_id, estimated_input, request.max_output_tokens, checkpoint)
    if estimated_input + request.max_output_tokens > remaining_tokens:
        raise ValueError("Code RSI token budget exhausted")
    attempts, tails = [], []
    for attempt in range(3):
        tokens = None
        try:
            if attempt == 0:
                content, tokens, call_attempts = _call_structured(model, system, user_payload, count,
                                                                  request.max_output_tokens, timeout, DEFAULT_OLLAMA_URL)
            else:
                hint = RETRY_HINT if attempt == 1 else LAST_RETRY_HINT
                content, tokens, call_attempts, _ = _call(model, system, user_payload + hint.format(count=count),
                                                          request.max_output_tokens, timeout, DEFAULT_OLLAMA_URL)
        except ValueError as exc:
            attempts.append({"proposal_attempt": attempt + 1, "error": str(exc)[:200]})
            continue
        for entry in call_attempts:
            entry["proposal_attempt"] = attempt + 1
        attempts.extend(call_attempts)
        tails.append(content[-400:].replace("\n", " "))
        if tokens is not None:
            checkpoint({"kind": "rsi_provider_usage", "call_id": call_id, "model": model, "provider": "ollama",
                        "input_tokens": tokens.get("input_tokens"), "output_tokens": tokens.get("output_tokens"),
                        "attempts": call_attempts, "content_chars": len(content)})
        try:
            values = _extract_sources(content, count)
        except ValueError:
            continue
        return values
    raise ValueError("Local proposal did not contain a JSON array of exactly the requested number of source strings; "
                     "attempts=" + json.dumps(attempts) + "; content_tails=" + json.dumps(tails))


def _genomes_schema(count):
    """Grammar schema for a {"successors": [...]} AgentGenome proposal."""
    return {
        "type": "object",
        "properties": {
            "successors": {
                "type": "array", "minItems": count, "maxItems": count,
                "items": {
                    "type": "object",
                    "properties": {
                        "portfolio": {"type": "array", "minItems": 4, "maxItems": 4,
                                      "items": {"type": "object", "properties": {
                                          "method": {"type": "string",
                                                     "enum": ["persistence", "trailing_trend", "damped_trend"]},
                                          "window": {"type": "integer", "minimum": 2, "maximum": 60},
                                          "damping": {"type": "number", "minimum": 0, "maximum": 1}},
                                          "required": ["method", "window", "damping"]}},
                        "window_step": {"type": "integer", "minimum": 1, "maximum": 14},
                        "damping_step": {"type": "number", "minimum": 0.05, "maximum": 0.5},
                        "proposal_style": {"type": "string",
                                           "enum": ["balanced", "short_history", "long_history"]},
                        "proposal_instruction": {"type": "string", "minLength": 10, "maxLength": 1200},
                    },
                    "required": ["portfolio", "window_step", "damping_step", "proposal_style",
                                 "proposal_instruction"],
                },
            },
        },
        "required": ["successors"],
    }


def _call_structured_genomes(model, system, user_payload, count, max_output_tokens, timeout, ollama_url):
    """Grammar-constrained AgentGenome proposal call via Ollama's native endpoint."""
    started = time.monotonic()
    deadline = started + timeout
    payload = {
        "model": model, "stream": False, "think": False, "format": _genomes_schema(count),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_payload}],
        "options": {"num_predict": max_output_tokens, "num_ctx": 32768},
    }
    response = _post(ollama_url, "/api/chat", payload, min(timeout, max(1.0, deadline - started)))
    message = response.get("message", {})
    content = message.get("content") or ""
    attempts = [{"endpoint": "/api/chat", "format": "json_schema", "reasoning_chars": len(message.get("reasoning") or ""),
                 "done_reason": response.get("done_reason"), "content_chars": len(content),
                 "content_head": content[:400].replace("\n", " ")}]
    if not content.strip():
        raise ValueError("Local model returned no content under structured output")
    return content, {"input_tokens": response.get("prompt_eval_count"),
                     "output_tokens": response.get("eval_count")}, attempts


def _extract_genomes(content, count):
    from .schemas import AgentGenome
    text = (content or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```\s*$", "", text)
    decoder = json.JSONDecoder()
    payload = None
    for index in range(len(text)):
        candidate = text[index:].lstrip()
        try:
            value, _ = decoder.raw_decode(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and isinstance(value.get("successors"), list):
            payload = value["successors"]
            break
        if isinstance(value, list):
            payload = value
            break
    if not isinstance(payload, list) or len(payload) != count:
        raise ValueError("RSI proposer must return the requested number of successors")
    return [AgentGenome.model_validate(value) for value in payload]


GENOME_RETRY_HINT = ("\n\nYour previous response was not accepted. Return ONLY a JSON object with a \"successors\" "
                     "array containing exactly {count} agent configurations matching the given schema. "
                     "No commentary, no markdown fences.")
GENOME_LAST_RETRY_HINT = ("\n\nYour last two responses were not accepted. Output ONLY one JSON object with a "
                          "\"successors\" array of exactly {count} complete agent configurations. "
                          "End the object immediately after the closing bracket. Do not explain anything.")


def local_genome_successors(parent, count, feedback, model, max_tokens, timeout, remaining_tokens, record_usage):
    """Ollama-backed AgentGenome successors for configuration-level RSI; mirrors ai_successors' contract.

    The primary call uses grammar-constrained output; unparseable proposals fall back to the
    OpenAI-compatible endpoint with corrective instructions, up to two further attempts,
    before the call is reported as failed. Every provider call is recorded in the ledger.
    """
    from .schemas import AgentGenome
    system = ("You are a versioned aquaculture research agent proposing your successors. "
              'Return ONLY a JSON object {"successors": [ ... exactly the required number of agent '
              "configurations ... ]}. Change the tool portfolio, mutation settings and proposal_instruction "
              "used by your successors. Keep each portfolio at four tools. No executable code, credentials, "
              "grading rules or claims of efficacy. Your current successor-search instruction follows:\n"
              + parent.proposal_instruction)
    user_payload = json.dumps({"parent_agent": parent.model_dump(), "development_feedback": feedback,
                               "required_candidates": count, "successor_schema": AgentGenome.model_json_schema()})
    call_id = str(uuid4())
    estimated_input = (len(system) + len(user_payload) + 3) // 4
    _reserve(call_id, estimated_input, max_tokens, record_usage)
    if estimated_input + max_tokens > remaining_tokens:
        raise ValueError("RSI total token budget exhausted before a provider call")
    attempts = []
    for attempt in range(3):
        tokens = None
        try:
            if attempt == 0:
                content, tokens, call_attempts = _call_structured_genomes(model, system, user_payload, count,
                                                                          max_tokens, timeout, DEFAULT_OLLAMA_URL)
            else:
                hint = GENOME_RETRY_HINT if attempt == 1 else GENOME_LAST_RETRY_HINT
                content, tokens, call_attempts, _ = _call(model, system, user_payload + hint.format(count=count),
                                                          max_tokens, timeout, DEFAULT_OLLAMA_URL)
        except ValueError as exc:
            attempts.append({"proposal_attempt": attempt + 1, "error": str(exc)[:200]})
            continue
        for entry in call_attempts:
            entry["proposal_attempt"] = attempt + 1
        attempts.extend(call_attempts)
        if tokens is not None:
            record_usage({"kind": "rsi_provider_usage", "call_id": call_id, "model": model, "provider": "ollama",
                          "input_tokens": tokens.get("input_tokens"), "output_tokens": tokens.get("output_tokens"),
                          "attempts": call_attempts, "content_chars": len(content)})
        try:
            children = _extract_genomes(content, count)
        except ValueError:
            continue
        return children, tokens
    raise ValueError("RSI proposer must return the requested number of successors; attempts=" + json.dumps(attempts))
