"""Protected controller and numerical evaluator for bounded configuration RSI."""
import statistics
import time
from collections import defaultdict

from .experiments import build_examples, evaluate, evaluation_evidence
from .inputs import fingerprint
from .local_proposer import local_genome_successors
from .rsi_agents import agent_id, ai_successors, changes, local_successors, random_successors
from .schemas import AgentGenome, RSIRequest

RSI_VERSION = "aquaculture-agent-rsi-v2"
ARMS = ("recursive", "frozen_proposer", "random_search")


def charged_tokens(events):
    calls = {}
    for event in events:
        if event["kind"] == "rsi_provider_reservation":
            calls[event["call_id"]] = event["reserved_tokens"]
        elif event["kind"] == "rsi_provider_usage":
            calls[event["call_id"]] = event["input_tokens"] + event["output_tokens"]
    return sum(calls.values())


def task_suite(records, request):
    cycles = defaultdict(list)
    for row in records:
        if row.get(request.target) is not None:
            cycles[row["cycle_id"]].append(row)
    tasks, excluded = [], []
    for cycle_id, rows in sorted(cycles.items()):
        try:
            parts = build_examples(rows, request.target, request.horizon, request.measured_only)
        except ValueError as exc:
            excluded.append({"cycle_id": cycle_id, "reason": str(exc)})
            continue
        tasks.append({"id": cycle_id, "train": parts["development"] + parts["selection"], "score": parts["test"]})
    if len(tasks) < 6:
        raise ValueError(f"RSI requires at least six eligible cycles for disjoint development, selection and final-test tasks; found {len(tasks)}")
    # Seeded hash order prevents source row order or cycle naming from defining partitions.
    tasks.sort(key=lambda task: fingerprint([request.seed, task["id"]]))
    first, second = len(tasks) // 3, len(tasks) * 2 // 3
    return {"development": tasks[:first], "selection": tasks[first:second], "test": tasks[second:]}, excluded


def assess_agent(genome: AgentGenome, tasks, request, guard=lambda: None, include_predictions=False):
    outcomes = []
    for task in tasks:
        choices = []
        for policy in genome.portfolio:
            guard()
            trained = evaluate(task["train"], policy, request.target, request.horizon)
            choices.append((trained["mae"], policy))
        selected = min(choices, key=lambda choice: choice[0])[1]
        guard()
        scored = evaluate(task["score"], selected, request.target, request.horizon)
        # Normalize per cycle, then weight cycles equally rather than correlated rows.
        scale = max(1e-6, statistics.mean(abs(row["actual"]) for row in task["train"]))
        outcome = {"task_id": task["id"], "loss": scored["mae"] / scale,
                   "mae": scored["mae"], "count": scored["count"], "selected_policy": selected.model_dump()}
        if include_predictions:
            outcome["predictions"] = scored["predictions"]
        outcomes.append(outcome)
    return {"loss": statistics.mean(task["loss"] for task in outcomes), "tasks": outcomes,
            "task_count": len(outcomes), "policy_evaluations": len(tasks) * 5}


def acceptance(parent_score, candidate_score, request):
    gain = parent_score["loss"] - candidate_score["loss"]
    regressions = [after["task_id"] for before, after in zip(parent_score["tasks"], candidate_score["tasks"])
                   if after["loss"] - before["loss"] > max(1e-9, before["loss"] * request.max_task_regression)]
    passed = gain > max(1e-9, parent_score["loss"] * request.min_relative_gain) and not regressions
    return passed, {"gain": gain, "regressed_tasks": regressions,
                    "reason": "selection_gain" if passed else "protected_regression" if regressions else "insufficient_gain"}


def run_rsi(records, request: RSIRequest, checkpoint=lambda event: None, fresh_holdout=True, model=None, prior_usage=()):
    started = time.monotonic()
    def guard():
        if time.monotonic() - started > request.max_seconds:
            raise ValueError("RSI time budget exhausted")
    suite, excluded = task_suite(records, request)
    seed = request.initial_agent
    champion = {arm: seed for arm in ARMS}
    scores = {arm: assess_agent(seed, suite["selection"], request, guard) for arm in ARMS}
    seed_score = scores["recursive"]
    archive, usage, trajectory = [], list(prior_usage), []
    totals = {arm: {"candidate_slots": 0, "policy_evaluations": 0, "proposal_calls": 0} for arm in ARMS}
    seen = {arm: {agent_id(seed)} for arm in ARMS}
    stalls, completed = 0, 0
    for generation in range(request.generations):
        checkpoint({"kind": "rsi_generation", "generation": generation, "champion_id": agent_id(champion["recursive"])})
        improved = False
        for arm in ARMS:
            guard()
            parent = champion[arm] if arm == "recursive" else seed
            feedback = assess_agent(parent, suite["development"], request, guard)
            totals[arm]["policy_evaluations"] += feedback["policy_evaluations"]
            if arm != "random_search" and request.proposer == "anthropic":
                consumed = charged_tokens(usage)
                aggregate_feedback = {"loss": feedback["loss"], "task_count": feedback["task_count"],
                    "selected_policies": [task["selected_policy"] for task in feedback["tasks"]]}
                def record_usage(event):
                    event = {**event, "arm": arm, "generation": generation}
                    checkpoint(event)
                    usage.append(event)
                children, _ = ai_successors(parent, request.candidates_per_generation, aggregate_feedback, model,
                    request.max_output_tokens, min(45, request.max_seconds - (time.monotonic() - started)),
                    request.max_total_tokens - consumed, record_usage)
                if charged_tokens(usage) > request.max_total_tokens:
                    raise ValueError("RSI provider usage exceeded total token budget")
                totals[arm]["proposal_calls"] += 1
            elif arm != "random_search" and request.proposer == "ollama":
                if isinstance(model, dict):
                    arm_model = model.get(arm)
                else:
                    arm_model = model
                if not arm_model:
                    raise ValueError(f"Ollama proposer requires a local model name for arm {arm}")
                consumed = charged_tokens(usage)
                aggregate_feedback = {"loss": feedback["loss"], "task_count": feedback["task_count"],
                    "selected_policies": [task["selected_policy"] for task in feedback["tasks"]]}
                def record_usage(event):
                    event = {**event, "arm": arm, "generation": generation}
                    checkpoint(event)
                    usage.append(event)
                children, _ = local_genome_successors(parent, request.candidates_per_generation, aggregate_feedback,
                    arm_model, request.max_output_tokens, min(600, request.max_seconds - (time.monotonic() - started)),
                    request.max_total_tokens - consumed, record_usage)
                if charged_tokens(usage) > request.max_total_tokens:
                    raise ValueError("RSI provider usage exceeded total token budget")
                totals[arm]["proposal_calls"] += 1
            elif arm == "random_search":
                children = random_successors(request.candidates_per_generation, generation, request.seed)
            else:
                children = local_successors(parent, request.candidates_per_generation, generation, request.seed)
            for index, child in enumerate(children):
                guard()
                identifier = agent_id(child)
                candidate = assess_agent(child, suite["selection"], request, guard)
                totals[arm]["candidate_slots"] += 1
                totals[arm]["policy_evaluations"] += candidate["policy_evaluations"]
                accepted, decision = acceptance(scores[arm], candidate, request)
                if identifier in seen[arm]:
                    accepted, decision = False, {"reason": "duplicate_agent", "gain": 0, "regressed_tasks": []}
                seen[arm].add(identifier)
                entry = {"id": identifier, "parent_id": agent_id(parent), "arm": arm, "generation": generation,
                         "slot": index, "genome": child.model_dump(), "changes": changes(parent, child),
                         "selection": candidate, "accepted": accepted, "decision": decision}
                archive.append(entry)
                checkpoint({"kind": "rsi_candidate", **entry})
                if accepted:
                    champion[arm], scores[arm] = child, candidate
                    if arm == "recursive":
                        improved = True
            trajectory.append({"generation": generation, "arm": arm, "champion_id": agent_id(champion[arm]),
                               "selection_loss": scores[arm]["loss"], **totals[arm]})
        completed += 1
        stalls = 0 if improved else stalls + 1
        if stalls >= request.plateau_generations:
            break  # Stop all arms together to preserve matched evaluation slots.
    checkpoint({"kind": "rsi_search_finished", "generations_completed": completed})
    # Final-task results are computed only after all arms stop; never used to generate or accept a successor.
    final = {"seed": assess_agent(seed, suite["test"], request, guard, include_predictions=True)}
    for arm in ARMS:
        final[arm] = assess_agent(champion[arm], suite["test"], request, guard, include_predictions=True)
    gain = final["seed"]["loss"] - final["recursive"]["loss"]
    beats_seed, final_gate = acceptance(final["seed"], final["recursive"], request)
    beats_controls = all(final["recursive"]["loss"] < final[arm]["loss"] - 1e-9 for arm in ARMS[1:])
    return {
        "scope": "recursive_agent_configuration", "engine_version": RSI_VERSION,
        "claim": "Bounded agent-configuration recursion on aquaculture forecasting tasks; empirical gains require fresh independent trials",
        "evaluation_evidence": evaluation_evidence(
            {name: [row for task in tasks for row in task["score"]] for name, tasks in suite.items()}, request.measured_only),
        "initial_agent": {"id": agent_id(seed), "genome": seed.model_dump(), "selection": seed_score},
        "selected_agents": {arm: {"id": agent_id(champion[arm]), "genome": champion[arm].model_dump()} for arm in ARMS},
        "archive": archive, "trajectory": trajectory, "final_test": final, "heldout_gain": gain,
        "beats_seed": beats_seed, "beats_controls": beats_controls, "final_gate": final_gate,
        "recursion_advantage_observed": fresh_holdout and beats_seed and beats_controls,
        "fresh_holdout": fresh_holdout, "promotion": "research_agent_only", "automatic_operational_promotion": False,
        "generations_completed": completed, "stop_reason": "plateau" if stalls >= request.plateau_generations else "generation_limit",
        "split": {"method": "disjoint_cycle_tasks_with_inner_chronological_labels", "tasks": {key: [task["id"] for task in tasks] for key, tasks in suite.items()},
                  "excluded_cycles": excluded, "cross_farm_transfer_tested": False},
        "budget": {"arms": totals, "matched_candidate_slots": len({value["candidate_slots"] for value in totals.values()}) == 1,
                   "comparison": "Matched agent and policy evaluation slots; provider tokens and wall time reported separately, not equal total compute"},
        "provider_usage": usage, "elapsed_seconds": time.monotonic() - started,
    }
