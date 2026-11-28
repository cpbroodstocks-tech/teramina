"""Standalone development command: no MongoDB, farm records, login or queue needed."""
import argparse
import json
import os
from pathlib import Path

from .code_rsi import run_code_rsi
from .schemas import CodeRSIRequest


def main():
    parser = argparse.ArgumentParser(description="Run synthetic aquaculture agent-code evolution inside WebAssembly")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--generations", type=int, default=3)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--source", type=Path, help="Continue or roll back to an exported source artifact")
    parser.add_argument("--proposer", choices=["deterministic", "anthropic", "ollama"], default="deterministic")
    parser.add_argument("--model", help="Proposer model name; required for ollama (or set RESEARCH_AGENT_MODEL)")
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--max-seconds", type=int, default=180)
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--max-total-tokens", type=int, default=32000)
    parser.add_argument("--plateau", type=int, default=2)
    options = parser.parse_args()
    model = options.model or os.getenv("RESEARCH_AGENT_MODEL")
    if options.proposer == "anthropic" and not model:
        model = "claude-sonnet-4-6"
    if options.proposer == "ollama" and not model:
        parser.error("--model is required when --proposer ollama")
    options.output.parent.mkdir(parents=True, exist_ok=True)
    request = CodeRSIRequest(generations=options.generations, seed=options.seed, proposer=options.proposer,
                             candidates_per_generation=options.candidates, max_seconds=options.max_seconds,
                             max_output_tokens=options.max_output_tokens, max_total_tokens=options.max_total_tokens,
                             plateau_generations=options.plateau,
                             initial_source=options.source.read_text() if options.source else None)
    journal = options.output.with_suffix(".events.jsonl")
    prior = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
    prior_usage = [event for event in prior if event["kind"] in {"rsi_provider_reservation", "rsi_provider_usage"}]
    def checkpoint(event):
        with journal.open("a") as stream:
            stream.write(json.dumps(event) + "\n")
    try:
        result = run_code_rsi(request, checkpoint=checkpoint, prior_usage=prior_usage,
                              fresh_holdout=not options.output.exists(), model=model)
    except Exception as exc:
        error = {"request": request.model_dump(), "error": str(exc), "model": model}
        options.output.with_suffix(".error.json").write_text(json.dumps(error, indent=2) + "\n")
        print(json.dumps({"output": str(options.output), "error": str(exc)}))
        raise
    options.output.write_text(json.dumps({"request": request.model_dump(), "result": result}, indent=2) + "\n")
    print(json.dumps({"output": str(options.output), "generations": result["generations_completed"],
                      "losses": {arm: score["loss"] for arm, score in result["final_test"].items()},
                      "recursion_advantage_observed": result["recursion_advantage_observed"]}))


if __name__ == "__main__":
    main()
