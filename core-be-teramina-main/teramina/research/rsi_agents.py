"""Typed agents can change their tools and their own successor proposal strategy.

This module receives development feedback only. The evaluator owns task labels,
selection, acceptance and budgets; genomes cannot supply code or grader settings.
"""
import json
import random
import time
from uuid import uuid4

from .inputs import fingerprint
from .schemas import AgentGenome, ForecastPolicy


def agent_id(genome):
    return fingerprint(genome.model_dump())


def local_successors(parent: AgentGenome, count, generation, seed):
    rng = random.Random(seed + generation)
    directions = [-1, 1, -1, 1] if parent.proposal_style != "long_history" else [1, -1, 1, -1]
    children = []
    for index in range(count):
        direction = directions[index]
        policies = []
        for policy in parent.portfolio:
            if policy.method == "persistence":
                policies.append(policy.model_copy())
            else:
                policies.append(ForecastPolicy(method=policy.method,
                    window=max(2, min(60, policy.window + direction * parent.window_step)),
                    damping=max(0, min(1, policy.damping + direction * parent.damping_step))))
        if index >= 2:
            policies[index % 4] = ForecastPolicy(window=rng.randint(2, 60), method="damped_trend", damping=rng.choice([0.25, 0.5, 0.75, 1]))
        children.append(AgentGenome(portfolio=policies,
            window_step=max(1, min(14, parent.window_step + direction)),
            damping_step=max(0.05, min(0.5, parent.damping_step + direction * 0.05)),
            proposal_style="short_history" if direction < 0 else "long_history",
            proposal_instruction=parent.proposal_instruction))
    return children


def random_successors(count, generation, seed):
    rng = random.Random(seed + generation)
    return [AgentGenome(portfolio=[ForecastPolicy(method=rng.choice(["persistence", "trailing_trend", "damped_trend"]),
        window=rng.randint(2, 60), damping=rng.choice([0.25, 0.5, 0.75, 1])) for _ in range(4)],
        window_step=rng.randint(1, 14), damping_step=rng.choice([0.1, 0.25, 0.5]),
        proposal_style=rng.choice(["balanced", "short_history", "long_history"])) for _ in range(count)]


def ai_successors(parent, count, feedback, model, max_tokens, timeout, remaining_tokens, record_usage=lambda event: None):
    from anthropic import Anthropic
    schema = AgentGenome.model_json_schema()
    messages = [{"role": "user", "content": json.dumps({
        "parent_agent": parent.model_dump(), "development_feedback": feedback,
        "required_candidates": count, "successor_schema": schema,
    })}]
    system = ("You are a versioned aquaculture research agent proposing your successors. "
              "Return ONLY a JSON array of exactly the required number of agent configurations. "
              "Change the tool portfolio, mutation settings and proposal_instruction used by your successors. "
              "Keep each portfolio at four tools. No executable code, credentials, grading rules or claims of efficacy. "
              "Your current successor-search instruction follows:\n" + parent.proposal_instruction)
    client = Anthropic(timeout=timeout, max_retries=0)
    deadline = time.monotonic() + timeout
    input_tokens = client.messages.count_tokens(model=model, system=system, messages=messages).input_tokens
    if input_tokens + max_tokens > remaining_tokens:
        raise ValueError("RSI total token budget exhausted before a provider call")
    call_id = str(uuid4())
    record_usage({"kind": "rsi_provider_reservation", "call_id": call_id, "reserved_tokens": input_tokens + max_tokens})
    remaining_seconds = deadline - time.monotonic()
    if remaining_seconds <= 0:
        raise ValueError("RSI proposal time budget exhausted")
    response = client.with_options(timeout=remaining_seconds).messages.create(
        model=model, system=system, messages=messages, max_tokens=max_tokens)
    raw = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
    usage = {"call_id": call_id, "model": getattr(response, "model", model), "requested_model": model,
             "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
             "response_hash": fingerprint(raw), "prompt_hash": fingerprint({"system": system, "messages": messages}),
             "counted_input_tokens": input_tokens}
    record_usage({"kind": "rsi_provider_usage", **usage})
    payload = json.loads(raw)
    if not isinstance(payload, list) or len(payload) != count:
        raise ValueError("RSI proposer must return the requested number of successors")
    return [AgentGenome.model_validate(value) for value in payload], usage


def changes(parent, successor):
    before, after = parent.model_dump(), successor.model_dump()
    return {key: {"before": before[key], "after": after[key]} for key in before if before[key] != after[key]}
