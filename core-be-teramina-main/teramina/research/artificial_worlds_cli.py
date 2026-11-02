"""Run and archive the artificial-world protocol without infrastructure or APIs."""
import argparse
import hashlib
import json
import platform
import time
from importlib.metadata import version
from pathlib import Path

from .artificial_worlds import VERSION, digest, run_trial


def main():
    parser = argparse.ArgumentParser(description="Test cumulative learning in hidden artificial worlds")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--replicates", type=int, default=8)
    parser.add_argument("--training-worlds", type=int, default=18)
    parser.add_argument("--cohort-worlds", type=int, default=12)
    parser.add_argument("--budget", type=int, default=6)
    parser.add_argument("--world-family", choices=("toy", "farm"), default="toy")
    args = parser.parse_args()
    output = args.output
    manifest_path = output.with_suffix(".manifest.json")
    journal_path = output.with_suffix(".events.jsonl")
    if any(path.exists() for path in (output, manifest_path, journal_path)):
        parser.error("Output, manifest and journal paths must be unused; retain prior results")
    request = {key: value for key, value in vars(args).items() if key not in ("output", "world_family")}
    directory = Path(__file__).parent
    sources = {name: (directory / name).read_text() for name in
               ("world_researcher.py", "artificial_worlds.py", "artificial_worlds_cli.py")}
    protocol = directory.parents[2] / "ARTIFICIAL_WORLD_RESEARCH.md"
    benchmark = None
    audit = None
    packages = {}
    if args.world_family == "farm":
        from .farm_model_worlds import FarmBenchmark
        from .farm_model_audit import audit_farm_models
        benchmark = FarmBenchmark()
        audit = audit_farm_models()
        protocol = directory.parents[2] / "FARM_MODEL_SIMULATION.md"
        paths = ["research/farm_model_worlds.py", "research/farm_model_audit.py",
                 "formulas/feed/feed_formula.py", "formulas/feed/fr_main_formula.py",
                 "formulas/biomass/biomass_formula_based_adg.py", "formulas/population/population_formula_based_adg.py",
                 "formulas/weight/weight_adg.py", "formulas/weight/abw_data_preprocessing.py", "formulas/weight/simple_weight.py",
                 "helpers/utils.py", "helpers/constant_value.py", "helpers/data_example/feed_table_temp.csv",
                 "helpers/data_example/base_temperature_data.csv"]
        sources.update({path: (directory.parent / path).read_text() for path in paths})
        packages = {name: version(name) for name in ("numpy", "pandas", "scipy")}
    manifest = {"version": benchmark.version if benchmark else VERSION, "world_family": args.world_family,
                "request": request, "python": platform.python_version(), "packages": packages, "model_audit": audit,
                "sources": sources, "source_hashes": {name: digest(source) for name, source in sources.items()},
                "protocol": protocol.read_text(), "public_exploratory_benchmark": True}
    manifest_hash = digest(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({"hash": manifest_hash, **manifest}, indent=2) + "\n")
    started = time.monotonic()
    with journal_path.open("x") as journal:
        def checkpoint(event):
            journal.write(json.dumps(event, separators=(",", ":"), allow_nan=False) + "\n")
            journal.flush()
            if event["kind"] == "replicate_complete":
                print(f"Completed curriculum {event['replicate'] + 1}/{args.replicates}", flush=True)
        result = run_trial(**request, checkpoint=checkpoint, benchmark=benchmark)
        if benchmark:
            result["model_audit"] = audit
            result["loss_unit"] = "kg feed/day per kg initial biomass; abstention penalty 2"
    report = {"manifest_hash": manifest_hash, "request": request, "elapsed_seconds": time.monotonic() - started,
              "journal_hash": hashlib.sha256(journal_path.read_bytes()).hexdigest(), "result": result}
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(output), "comparisons": result["comparisons"],
                      "familiar_memory_benefit_observed": result["familiar_memory_benefit_observed"],
                      "broader_transfer_gate_passed": result["broader_transfer_gate_passed"]}, indent=2))


if __name__ == "__main__":
    main()
