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
    parser.add_argument("--proposer", choices=["deterministic", "anthropic"], default="deterministic")
    options = parser.parse_args()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    request = CodeRSIRequest(generations=options.generations, seed=options.seed, proposer=options.proposer,
                             initial_source=options.source.read_text() if options.source else None)
    journal = options.output.with_suffix(".events.jsonl")
    prior = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
    prior_usage = [event for event in prior if event["kind"] in {"rsi_provider_reservation", "rsi_provider_usage"}]
    def checkpoint(event):
        with journal.open("a") as stream:
            stream.write(json.dumps(event) + "\n")
    result = run_code_rsi(request, checkpoint=checkpoint, prior_usage=prior_usage,
                          fresh_holdout=not options.output.exists(), model=os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6"))
    options.output.write_text(json.dumps({"request": request.model_dump(), "result": result}, indent=2) + "\n")
    print(json.dumps({"output": str(options.output), "generations": result["generations_completed"],
                      "losses": {arm: score["loss"] for arm, score in result["final_test"].items()},
                      "recursion_advantage_observed": result["recursion_advantage_observed"]}))


if __name__ == "__main__":
    main()
