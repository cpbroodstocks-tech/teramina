"""Protected code-evolution controller; all candidate execution is in WebAssembly."""
import difflib
import hashlib
import json
import random
import statistics
import time
from pathlib import Path
from uuid import uuid4

from .code_benchmark import BENCHMARK_VERSION, FAMILIES, benchmark_suite, grade
from .code_sandbox import FUEL_PER_CALL, run_agent, sandbox_provenance, validate_source
from .code_seed import SEED_SOURCE
from .inputs import fingerprint
from .local_proposer import local_codes
from .rsi import ARMS, acceptance, charged_tokens
from .schemas import CodeRSIRequest

PROTECTED_FILES = ("code_rsi.py", "code_benchmark.py", "code_sandbox.py", "code_seed.py", "_wasm_worker.py", "schemas.py", "rsi.py", "inputs.py", "local_proposer.py")
PROTECTED_SOURCES = {name: Path(__file__).with_name(name).read_text() for name in PROTECTED_FILES}
PROTECTED_HASHES = {name: hashlib.sha256(source.encode()).hexdigest() for name, source in PROTECTED_SOURCES.items()}


def verify_controller():
    if any(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() != digest for name, digest in PROTECTED_HASHES.items()):
        raise ValueError("Protected controller changed; restart before running code evolution")


def code_id(source):
    return hashlib.sha256(source.encode()).hexdigest()


def evaluate_source(source, tasks, request, guard):
    guard()
    try:
        answers, usage = run_agent(source, "solve", [task["input"] for task in tasks], timeout=guard())
        if not isinstance(answers, list) or len(answers) != len(tasks):
            raise ValueError("Agent must return one answer per task")
        losses = [grade(task, answer) for task, answer in zip(tasks, answers)]
        error = ""
    except ValueError as exc:
        losses, usage, error = [1.0] * len(tasks), {"fuel_used": FUEL_PER_CALL, "upper_bound": True}, str(exc)
    family = [{"task_id": name, "loss": statistics.mean(loss for task, loss in zip(tasks, losses) if task["family"] == name)}
              for name in FAMILIES]
    return {"loss": statistics.mean(row["loss"] for row in family), "tasks": family, "task_count": len(tasks),
            "case_losses": [{"id": task["id"], "family": task["family"], "loss": loss} for task, loss in zip(tasks, losses)],
            "error": error, "usage": usage}


def ai_codes(parent, proposal, feedback, count, model, request, remaining_tokens, timeout, checkpoint):
    from anthropic import Anthropic
    system = ("Write successors of a MicroPython aquaculture research agent. Return only a JSON array of "
              "exactly the requested number of complete Python source strings. Every source must define "
              "solve(task) and propose(source, feedback, count, generation, seed). Only math/json and Python builtins "
              "are available. No host files, network or evaluator access. Improve solving and how descendants propose code. "
              "Current agent instruction: " + proposal["instruction"])
    messages = [{"role": "user", "content": json.dumps({"source": parent, "development": feedback, "count": count})}]
    client = Anthropic(timeout=timeout, max_retries=0)
    deadline = time.monotonic() + timeout
    counted = client.messages.count_tokens(model=model, system=system, messages=messages).input_tokens
    if counted + request.max_output_tokens > remaining_tokens:
        raise ValueError("Code RSI token budget exhausted")
    call_id = str(uuid4())
    checkpoint({"kind": "rsi_provider_reservation", "call_id": call_id, "reserved_tokens": counted + request.max_output_tokens})
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ValueError("Code proposal time budget exhausted")
    response = client.with_options(timeout=remaining).messages.create(model=model, system=system, messages=messages, max_tokens=request.max_output_tokens)
    raw = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
    checkpoint({"kind": "rsi_provider_usage", "call_id": call_id, "model": getattr(response, "model", model),
                "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens,
                "response_hash": fingerprint(raw), "prompt_hash": fingerprint([system, messages])})
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("AI code proposal was not valid JSON") from exc
    if not isinstance(values, list) or len(values) != count:
        raise ValueError("AI code proposal count is invalid")
    return values


def run_code_rsi(request: CodeRSIRequest, checkpoint=lambda event: None, *, fresh_holdout=True, model=None, prior_usage=()):
    verify_controller()
    started = time.monotonic()
    def guard():
        remaining = request.max_seconds - (time.monotonic() - started)
        if remaining <= 0:
            raise ValueError("Code RSI time budget exhausted")
        return min(8, remaining)
    suite = benchmark_suite(request.seed)
    seed = validate_source(request.initial_source or SEED_SOURCE)
    champions = {arm: seed for arm in ARMS}
    baseline = evaluate_source(seed, suite["selection"], request, guard)
    if baseline["error"]:
        raise ValueError("Seed agent failed in the sandbox: " + baseline["error"])
    scores = {arm: baseline for arm in ARMS}
    archive, trajectory, ledger = [], [], list(prior_usage)
    totals = {arm: {"candidate_slots": 0, "policy_evaluations": 0, "proposal_calls": 0, "fuel_used": 0} for arm in ARMS}
    seen = {arm: {code_id(seed)} for arm in ARMS}
    stalls, completed = 0, 0
    for generation in range(request.generations):
        improved = False
        for arm in ARMS:
            checkpoint({"kind": "rsi_generation", "arm": arm, "generation": generation, "champion_id": code_id(champions[arm])})
            parent = champions[arm] if arm == "recursive" else seed
            development = evaluate_source(parent, suite["development"], request, guard)
            feedback = {"loss": development["loss"], "families": development["tasks"]}
            totals[arm]["fuel_used"] += development["usage"]["fuel_used"]
            proposal, usage = run_agent(parent, "propose", {"feedback": feedback, "count": request.candidates_per_generation,
                "generation": generation, "seed": request.seed}, timeout=guard())
            totals[arm]["fuel_used"] += usage["fuel_used"]
            if not isinstance(proposal, dict) or set(proposal) != {"sources", "instruction"} or not isinstance(proposal["instruction"], str) or len(proposal["instruction"]) > 1200:
                raise ValueError("Agent proposal protocol is invalid")
            def record_usage(event):
                event = {**event, "arm": arm, "generation": generation}
                checkpoint(event)
                ledger.append(event)
            if arm != "random_search" and request.proposer == "anthropic":
                children = ai_codes(parent, proposal, feedback, request.candidates_per_generation, model, request,
                    request.max_total_tokens - charged_tokens(ledger), min(45, request.max_seconds - (time.monotonic() - started)), record_usage)
                totals[arm]["proposal_calls"] += 1
                if charged_tokens(ledger) > request.max_total_tokens:
                    raise ValueError("Code RSI exceeded its token budget")
            elif arm != "random_search" and request.proposer == "ollama":
                if not model:
                    raise ValueError("Ollama proposer requires a local model name")
                children = local_codes(parent, proposal, feedback, request.candidates_per_generation, model, request,
                    request.max_total_tokens - charged_tokens(ledger), min(600, request.max_seconds - (time.monotonic() - started)), record_usage)
                totals[arm]["proposal_calls"] += 1
                if charged_tokens(ledger) > request.max_total_tokens:
                    raise ValueError("Code RSI exceeded its token budget")
            elif arm == "random_search":
                rng = random.Random(request.seed + generation)
                children = [seed.replace("WINDOW = 14", f"WINDOW = {rng.randint(2, 60)}").replace("STEP = 4", f"STEP = {rng.randint(1, 8)}")
                            for _ in range(request.candidates_per_generation)]
            else:
                children = proposal["sources"]
            if not isinstance(children, list) or len(children) != request.candidates_per_generation:
                raise ValueError("Successor count is invalid")
            for slot, child in enumerate(children):
                guard()
                try:
                    validate_source(child)
                    scored = evaluate_source(child, suite["selection"], request, guard)
                    if not scored["error"]:
                        preview, proposal_usage = run_agent(child, "propose", {"feedback": feedback, "count": request.candidates_per_generation,
                            "generation": generation + 1, "seed": request.seed}, timeout=guard())
                        scored["usage"]["fuel_used"] += proposal_usage["fuel_used"]
                        if not isinstance(preview, dict) or set(preview) != {"sources", "instruction"} or not isinstance(preview["sources"], list) or len(preview["sources"]) != request.candidates_per_generation or not isinstance(preview["instruction"], str) or len(preview["instruction"]) > 1200:
                            raise ValueError("Successor cannot propose further agents")
                except ValueError as exc:
                    scored = {"loss": 1.0, "tasks": [{"task_id": family, "loss": 1.0} for family in FAMILIES],
                              "error": str(exc), "usage": {"fuel_used": 0}}
                if not isinstance(child, str) or len(child.encode()) > 16000:
                    child = "# Invalid source artifact"
                identifier = code_id(child)
                passed, decision = acceptance(scores[arm], scored, request)
                if scored["error"] or identifier in seen[arm]:
                    passed, decision = False, {"reason": "invalid_agent" if scored["error"] else "duplicate_agent", "gain": 0, "regressed_tasks": []}
                seen[arm].add(identifier)
                totals[arm]["candidate_slots"] += 1
                totals[arm]["policy_evaluations"] += len(suite["selection"])
                totals[arm]["fuel_used"] += scored["usage"]["fuel_used"]
                diff = "".join(difflib.unified_diff(parent.splitlines(True), child.splitlines(True), fromfile="parent.py", tofile="successor.py"))
                entry = {"id": identifier, "parent_id": code_id(parent), "arm": arm, "generation": generation, "slot": slot,
                         "genome": {"source": child}, "changes": {"source": diff}, "selection": scored, "accepted": passed, "decision": decision}
                archive.append(entry)
                checkpoint({"kind": "rsi_candidate", **entry})
                if passed:
                    champions[arm], scores[arm] = child, scored
                    improved |= arm == "recursive"
            trajectory.append({"generation": generation, "arm": arm, "champion_id": code_id(champions[arm]), "selection_loss": scores[arm]["loss"], **totals[arm]})
        completed += 1
        stalls = 0 if improved else stalls + 1
        if stalls >= request.plateau_generations:
            break
    checkpoint({"kind": "rsi_search_finished", "generations_completed": completed})
    final = {"seed": evaluate_source(seed, suite["test"], request, guard)}
    final.update({arm: evaluate_source(source, suite["test"], request, guard) for arm, source in champions.items()})
    guard()
    verify_controller()
    beats_seed, final_gate = acceptance(final["seed"], final["recursive"], request)
    beats_controls = all(final["recursive"]["loss"] < final[arm]["loss"] - 1e-9 for arm in ARMS[1:])
    return {"scope": "recursive_agent_code", "claim": "Synthetic software benchmark; biological usefulness and general RSI remain unestablished",
        "initial_agent": {"id": code_id(seed), "genome": {"source": seed}},
        "selected_agents": {arm: {"id": code_id(source), "genome": {"source": source}} for arm, source in champions.items()},
        "archive": archive, "trajectory": trajectory, "final_test": final, "final_gate": final_gate,
        "beats_seed": beats_seed, "beats_controls": beats_controls, "fresh_holdout": fresh_holdout,
        "recursion_advantage_observed": fresh_holdout and beats_seed and beats_controls,
        "automatic_operational_promotion": False, "promotion": "research_agent_only", "provider_usage": ledger,
        "generations_completed": completed, "stop_reason": "plateau" if stalls >= request.plateau_generations else "generation_limit",
        "split": {"tasks": {key: [task["id"] for task in tasks] for key, tasks in suite.items()}, "excluded_cycles": []},
        "benchmark": {"version": BENCHMARK_VERSION, "hash": fingerprint(suite), "evidence_kind": "synthetic", "seed": request.seed,
                      "families": FAMILIES, "unseen_task_families": False}, "sandbox": sandbox_provenance(),
        "budget": {"arms": totals, "matched_candidate_slots": len({item["candidate_slots"] for item in totals.values()}) == 1,
                   "comparison": "Equal candidate slots and per-call fuel ceilings; actual fuel, tokens and wall time may differ"},
        "controller_hashes": dict(PROTECTED_HASHES), "controller_sources": dict(PROTECTED_SOURCES),
        "elapsed_seconds": time.monotonic() - started}
