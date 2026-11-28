"""Standalone development command for configuration-level RSI: no MongoDB or queue needed.

Generates synthetic farm-model cycles through the audited feed/biomass stack, then runs the
protected three-arm RSI controller with per-arm local models. The generated records and the
world manifest are archived next to the output so every run is reproducible.
"""
import argparse
import json

from .farm_world_records import generate_records
from .rsi import run_rsi
from .schemas import RSIRequest


def main():
    parser = argparse.ArgumentParser(description="Run bounded agent-configuration RSI on synthetic farm-model cycles")
    parser.add_argument("--output", type=str, required=True)
    parser.add_argument("--cycles", type=int, default=9, help="Synthetic farm-model cycles (6–60)")
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--target", default="feed_given_kg")
    parser.add_argument("--horizon", type=int, default=1, help="Forecast horizon in days (1 for the 15-day frame)")
    parser.add_argument("--generations", type=int, default=5)
    parser.add_argument("--candidates", type=int, default=3)
    parser.add_argument("--max-seconds", type=int, default=7200)
    parser.add_argument("--max-output-tokens", type=int, default=2048)
    parser.add_argument("--max-total-tokens", type=int, default=2000000)
    parser.add_argument("--plateau", type=int, default=2)
    parser.add_argument("--recursive-model", default="gpt-oss:20b", help="Recursive-arm proposer (main thinktank)")
    parser.add_argument("--frozen-model", default="qwen3.5:4b", help="Frozen-arm proposer (supporting control)")
    options = parser.parse_args()
    from pathlib import Path
    output = Path(options.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    records, manifest = generate_records(options.seed, options.cycles)
    output.with_suffix(".records.json").write_text(json.dumps({"records": records, "manifest": manifest}, indent=2) + "\n")
    request = RSIRequest(snapshot_id=f"synthetic-farm-model-worlds-{options.seed}", target=options.target,
                         horizon=options.horizon, generations=options.generations,
                         candidates_per_generation=options.candidates, proposer="ollama", seed=options.seed,
                         max_seconds=options.max_seconds, max_output_tokens=options.max_output_tokens,
                         max_total_tokens=options.max_total_tokens, plateau_generations=options.plateau)
    models = {"recursive": options.recursive_model, "frozen_proposer": options.frozen_model}
    journal = output.with_suffix(".events.jsonl")
    prior = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
    prior_usage = [event for event in prior if event["kind"] in {"rsi_provider_reservation", "rsi_provider_usage"}]
    def checkpoint(event):
        with journal.open("a") as stream:
            stream.write(json.dumps(event) + "\n")
    try:
        result = run_rsi(records, request, checkpoint=checkpoint, fresh_holdout=not output.exists(),
                         model=models, prior_usage=prior_usage)
    except Exception as exc:
        error = {"request": request.model_dump(), "models": models, "error": str(exc)}
        output.with_suffix(".error.json").write_text(json.dumps(error, indent=2) + "\n")
        print(json.dumps({"output": str(output), "error": str(exc)}))
        raise
    payload = {"request": request.model_dump(), "models": models,
               "records_manifest": manifest, "result": result}
    output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"output": str(output), "generations": result["generations_completed"],
                      "losses": {arm: score["loss"] for arm, score in result["final_test"].items()},
                      "beats_seed": result["beats_seed"], "beats_controls": result["beats_controls"],
                      "recursion_advantage_observed": result["recursion_advantage_observed"]}))


if __name__ == "__main__":
    main()
