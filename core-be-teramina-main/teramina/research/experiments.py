"""Bounded policy search with chronological embargoes and a withheld final test.

Candidates are validated data, never executable Python. This is policy optimization,
not a claim that the agent has recursively improved its own implementation.
"""
import hashlib
import json
import math
import os
import statistics
import time
from collections import Counter, defaultdict

from .inputs import fingerprint
from .reviews import measurement
from .schemas import ExperimentRequest, ForecastPolicy

ENGINE_VERSION = "aquaculture-forecast-v2"


def build_examples(records, target, horizon, measured_only=False):
    cycles = defaultdict(list)
    for record in records:
        if measurement(record, target, measured_only)["included"]:
            cycles[record["cycle_id"]].append(record)
    partitions = {"development": [], "selection": [], "test": []}
    for cycle_id, rows in sorted(cycles.items()):
        rows = sorted(rows, key=lambda row: row["doc"])
        if len(rows) < 12:
            continue
        first_cut = rows[int(len(rows) * 0.5)]["doc"]
        second_cut = rows[int(len(rows) * 0.75)]["doc"]
        by_day = {row["doc"]: row for row in rows}
        for i in range(2, len(rows)):
            current = rows[i]
            target_day = current["doc"] + horizon
            actual = by_day.get(target_day)
            if actual is None:
                continue
            if target_day <= first_cut:
                split = "development"
            elif current["doc"] >= first_cut and target_day <= second_cut:
                split = "selection"
            elif current["doc"] >= second_cut:
                split = "test"
            else:
                continue  # Purge labels that cross a partition boundary.
            partitions[split].append({
                "cycle_id": cycle_id, "cutoff": current["doc"], "target_day": target_day,
                "history": [(r["doc"], r[target]) for r in rows[max(0, i - 60):i + 1]],
                "actual": actual[target], "source": actual["cells"][target]["cell"],
                "measurement_status": measurement(actual, target, measured_only)["status"],
                "history_statuses": [measurement(r, target, measured_only)["status"] for r in rows[max(0, i - 60):i + 1]],
            })
    counts = {key: len(value) for key, value in partitions.items()}
    if any(count < 3 for count in counts.values()):
        qualifier = " measured" if measured_only else ""
        raise ValueError(f"Insufficient{qualifier} observations for purged development/selection/test splits: {counts}. Use more dated samples or a shorter horizon.")
    return partitions


def evaluation_evidence(partitions, measured_only):
    return {
        "mode": "measured_only" if measured_only else "recorded_series",
        "target_status_counts": {name: dict(Counter(row["measurement_status"] for row in rows)) for name, rows in partitions.items()},
        "history_status_counts": {name: dict(Counter(status for row in rows for status in row["history_statuses"]))
                                  for name, rows in partitions.items()},
        "biological_validation": False,
        "warning": ("Scores use only history and targets labelled measured in the import. Labels are not independent verification or biological validation."
                    if measured_only else "Scores describe agreement with the recorded series, including any estimated, interpolated, calculated or unknown values. They do not establish accuracy against independent biological measurements."),
    }


def predict(history, horizon, policy: ForecastPolicy, target):
    day, value = history[-1]
    prior = [(d, v) for d, v in history[:-1] if d >= day - policy.window]
    trend = (value - prior[0][1]) / (day - prior[0][0]) if prior else 0
    if policy.method == "persistence":
        trend = 0
    if policy.method == "damped_trend":
        trend *= policy.damping
    forecast = value + trend * horizon
    if target != "temperature_c":
        forecast = max(0, forecast)
    if target == "survival_rate":
        forecast = min(100, forecast)
    if not math.isfinite(forecast):
        raise ValueError("Forecast exceeded finite numeric bounds")
    return forecast


def evaluate(examples, policy, target, horizon):
    predictions = []
    for example in examples:
        value = predict(example["history"], horizon, policy, target)
        predictions.append({key: example[key] for key in ("cycle_id", "cutoff", "target_day", "actual", "source", "measurement_status")} | {
            "predicted": value, "error": value - example["actual"],
        })
    errors = [row["error"] for row in predictions]
    return {"mae": statistics.mean(abs(e) for e in errors),
            "rmse": math.sqrt(statistics.mean(e * e for e in errors)),
            "bias": statistics.mean(errors), "count": len(errors), "predictions": predictions}


def proposals(parent, count, generation):
    choices = [
        ForecastPolicy(method="trailing_trend", window=7),
        ForecastPolicy(method="damped_trend", window=7, damping=0.5),
        ForecastPolicy(method="trailing_trend", window=14),
        ForecastPolicy(method="persistence"),
    ] if generation == 0 else [
        ForecastPolicy(method="trailing_trend", window=max(2, parent.window - 3)),
        ForecastPolicy(method="trailing_trend", window=min(60, parent.window + 7)),
        ForecastPolicy(method="damped_trend", window=parent.window, damping=max(0, parent.damping - 0.25)),
        ForecastPolicy(method="damped_trend", window=parent.window, damping=min(1, parent.damping + 0.25)),
    ]
    while len(choices) < count:
        choices.append(ForecastPolicy(method="damped_trend", window=min(60, 3 + len(choices) * 3), damping=0.75))
    return choices[:count]


def ai_proposals(parent, count, feedback, max_tokens, timeout):
    from anthropic import Anthropic
    model = os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6")
    client = Anthropic(timeout=timeout, max_retries=0)
    response = client.messages.create(
        model=model, max_tokens=max_tokens,
        system=("Propose bounded forecasting configurations for aquaculture research. "
                "Return only a JSON array of policies with method (persistence, trailing_trend, damped_trend), "
                "window (integer 2..60) and damping (0..1). No code. Do not claim causal or biological efficacy."),
        messages=[{"role": "user", "content": json.dumps({"parent": parent.model_dump(), "count": count,
                                                            "development_feedback": feedback})}],
    )
    raw = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
    payload = json.loads(raw)
    if not isinstance(payload, list) or not 1 <= len(payload) <= count:
        raise ValueError("Agent returned an invalid number of candidate policies")
    policies = [ForecastPolicy.model_validate(item) for item in payload]
    return policies, {"model": model, "input_tokens": response.usage.input_tokens,
                      "output_tokens": response.usage.output_tokens,
                      "response_hash": hashlib.sha256(raw.encode()).hexdigest()}


def run_experiment(records, request: ExperimentRequest, checkpoint=lambda event: None, fresh_holdout=True):
    started = time.monotonic()
    partitions = build_examples(records, request.target, request.horizon, request.measured_only)
    baseline = ForecastPolicy(method="persistence")
    champion = baseline
    baseline_selection = evaluate(partitions["selection"], baseline, request.target, request.horizon)
    champion_score = baseline_selection["mae"]
    archive, seen, usage = [], set(), []
    for generation in range(request.generations):
        checkpoint({"kind": "generation", "generation": generation, "elapsed_seconds": time.monotonic() - started})
        remaining = request.max_seconds - (time.monotonic() - started)
        if remaining <= 0:
            raise ValueError("Experiment time budget exhausted")
        feedback = evaluate(partitions["development"], champion, request.target, request.horizon)
        feedback = {key: value for key, value in feedback.items() if key != "predictions"}
        if request.proposer == "anthropic":
            candidates, tokens = ai_proposals(champion, request.candidates_per_generation, feedback,
                                              request.max_output_tokens, min(remaining, 45))
            usage.append(tokens)
        else:
            candidates = proposals(champion, request.candidates_per_generation, generation)
        if generation == 0:
            candidates = [request.policy, *candidates][:request.candidates_per_generation]
        parent = fingerprint(champion.model_dump())
        for candidate in candidates:
            if time.monotonic() - started > request.max_seconds:
                raise ValueError("Experiment time budget exhausted")
            candidate_id = fingerprint(candidate.model_dump())
            if candidate_id in seen:
                continue
            seen.add(candidate_id)
            development = evaluate(partitions["development"], candidate, request.target, request.horizon)
            selection = evaluate(partitions["selection"], candidate, request.target, request.horizon)
            improvement = champion_score - selection["mae"]
            accepted = improvement > max(1e-9, champion_score * request.min_relative_gain)
            entry = {"id": candidate_id, "parent_id": parent, "generation": generation,
                     "policy": candidate.model_dump(), "development_mae": development["mae"],
                     "selection_mae": selection["mae"], "accepted_on_selection": accepted}
            archive.append(entry)
            checkpoint({"kind": "candidate", **entry})
            if accepted:
                champion, champion_score = candidate, selection["mae"]
    # The final test is evaluated only after search stops, never passed to the proposer.
    baseline_test = evaluate(partitions["test"], baseline, request.target, request.horizon)
    final_test = evaluate(partitions["test"], champion, request.target, request.horizon)
    selection_residuals = [abs(p["error"]) for p in evaluate(partitions["selection"], champion, request.target, request.horizon)["predictions"]]
    radius = sorted(selection_residuals)[min(len(selection_residuals) - 1, math.ceil(0.9 * (len(selection_residuals) + 1)) - 1)]
    covered = 0
    for row in final_test["predictions"]:
        row["lower"] = row["predicted"] - radius
        row["upper"] = row["predicted"] + radius
        covered += row["lower"] <= row["actual"] <= row["upper"]
    gain = baseline_test["mae"] - final_test["mae"]
    return {
        "engine_version": ENGINE_VERSION, "scope": "forecast_policy_search",
        "claim": "Exploratory policy optimization; no recursive agent-code improvement or causal efficacy claim",
        "evaluation_evidence": evaluation_evidence(partitions, request.measured_only),
        "baseline": baseline.model_dump(), "selected_policy": champion.model_dump(),
        "baseline_test": baseline_test, "selected_test": final_test, "candidates": archive,
        "heldout_gain": gain, "meets_gain_threshold": gain > max(1e-9, baseline_test["mae"] * request.min_relative_gain),
        "fresh_holdout": fresh_holdout,
        "promotion": "research_comparison_only",
        "split": {"method": "within_cycle_chronological_with_label_embargo", "counts": {k: len(v) for k, v in partitions.items()},
                  "cross_farm_transfer_tested": False},
        "uncertainty": {"method": "selection_residual_radius", "radius": radius,
                        "observed_test_coverage": covered / final_test["count"],
                        "warning": "Exploratory intervals; selection reuse and correlated samples prevent a calibrated coverage guarantee"},
        "provider_usage": usage, "elapsed_seconds": time.monotonic() - started,
    }
