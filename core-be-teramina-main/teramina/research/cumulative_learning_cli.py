"""Archive development or reserved cumulative-learning experiments."""
import argparse
import gzip
import hashlib
import io
import json
import platform
import time
from importlib.metadata import version
from pathlib import Path

from .artificial_worlds import digest, seed_for
from .cumulative_learning import VERSION, run_experiment
from .farm_model_audit import audit_farm_models


def main():
    parser = argparse.ArgumentParser(description="Evaluate reusable experimental knowledge under uncertain farm scenarios")
    parser.add_argument("--phase", choices=("development", "reserved"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--strategy", choices=("original", "temporal", "sensitivity"), default="original")
    parser.add_argument("--replicates", type=int)
    parser.add_argument("--training-worlds", type=int)
    parser.add_argument("--cohort-worlds", type=int)
    args = parser.parse_args()
    args.seed = args.seed if args.seed is not None else {"original": 161803, "temporal": 271829, "sensitivity": 314159}[args.strategy]
    runner, experiment_version, protocol = run_experiment, VERSION, "CUMULATIVE_LEARNING.md"
    if args.strategy == "temporal":
        from .temporal_learning import VERSION as temporal_version, run_temporal_experiment
        runner, experiment_version, protocol = run_temporal_experiment, temporal_version, "TEMPORAL_LEARNING.md"
    elif args.strategy == "sensitivity":
        if args.training_worlds is not None:
            parser.error("The sensitivity strategy has no memory training worlds")
        from .sensitivity_learning import VERSION as sensitivity_version, run_sensitivity_experiment
        runner, experiment_version, protocol = run_sensitivity_experiment, sensitivity_version, "SENSITIVITY_LEARNING.md"
    request = {key: value for key, value in vars(args).items() if key not in ("output", "strategy") and value is not None}
    output = args.output
    manifest_path, journal_path = output.with_suffix(".manifest.json"), output.with_suffix(".events.jsonl.gz")
    if any(path.exists() for path in (output, manifest_path, journal_path)):
        parser.error("Output paths must be unused; retain previous experiments")
    directory = Path(__file__).resolve().parents[1]
    paths = ["research/cumulative_learning.py", "research/cumulative_learning_cli.py", "research/artificial_worlds.py",
             "research/world_researcher.py", "research/farm_model_worlds.py", "research/farm_model_audit.py",
             "formulas/feed/feed_formula.py", "formulas/feed/fr_main_formula.py", "formulas/weight/weight_adg.py",
             "formulas/weight/simple_weight.py", "formulas/weight/abw_data_preprocessing.py",
             "formulas/population/population_formula_based_adg.py", "formulas/biomass/biomass_formula_based_adg.py",
             "helpers/utils.py", "helpers/constant_value.py", "helpers/data_example/feed_table_temp.csv",
             "helpers/data_example/base_temperature_data.csv"]
    if args.strategy in ("temporal", "sensitivity"):
        paths.append("research/temporal_learning.py")
    if args.strategy == "sensitivity":
        paths.append("research/sensitivity_learning.py")
    sources = {path: (directory / path).read_text() for path in paths}
    manifest = {"version": experiment_version, "strategy": args.strategy, "request": request, "sources": sources,
                "source_hashes": {path: digest(source) for path, source in sources.items()},
                "protocol": (directory.parents[1] / protocol).read_text(),
                "python": platform.python_version(), "packages": {name: version(name) for name in ("numpy", "pandas", "scipy")},
                "model_audit": audit_farm_models(), "reserved_seed_commitment":
                    digest([seed_for(args.seed, "reserved", index, "evaluation") for index in range(args.replicates or 8)])}
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_hash = digest(manifest)
    manifest_path.write_text(json.dumps({"hash": manifest_hash, **manifest}, indent=2) + "\n")
    start = time.monotonic()
    with journal_path.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8") as journal:
            def emit(event):
                journal.write(json.dumps(event, separators=(",", ":"), allow_nan=False) + "\n")
                journal.flush()
                if event["kind"] in ("memory_frozen", "replicate_complete"):
                    print(f"{event['kind']}: curriculum {event['replicate'] + 1}", flush=True)
            result = runner(**request, emit=emit)
    report = {"manifest_hash": manifest_hash, "journal_hash": hashlib.sha256(journal_path.read_bytes()).hexdigest(),
              "request": request, "elapsed_seconds": time.monotonic() - start, "result": result}
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    summary = {"output": str(output), "transfer_gate_passed": result["transfer_gate_passed"],
               "comparisons": result["comparisons"], "counts": result["counts"]}
    if args.strategy == "sensitivity":
        summary["novelty_gate"] = result["novelty_gate"]
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
