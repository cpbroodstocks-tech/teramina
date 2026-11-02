"""Read-only provenance and retrospective growth checks on explicitly mapped CSV records."""
import argparse
import csv
import hashlib
import io
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from teramina.scientific_validation.backtesting import backtest_growth
from teramina.scientific_validation.schemas import CompletedCycleDataset, DailyObservation


def review_source(path, specification):
    content = path.read_bytes()
    if len(content) > 5 * 1024 * 1024:
        raise ValueError("Record review supports CSV files up to 5 MB")
    columns = specification["columns"]
    if specification.get("abw_unit") != "g" or set(("doc", "abw")) - columns.keys():
        raise ValueError("Explicit DOC/ABW mappings and gram units are required")
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    if not set(columns.values()).issubset(reader.fieldnames or []):
        raise ValueError("Mapped column is absent")
    observations, source_rows, issues, seen = [], [], [], set()
    for row_number, row in enumerate(reader, 2):
        try:
            if any(row[name] is None for name in columns.values()):
                raise ValueError("Row is shorter than the declared mapping")
            doc = float(row[columns["doc"]])
            if not math.isfinite(doc) or doc < 1 or doc != int(doc) or doc in seen:
                raise ValueError("DOC must be unique, positive and integral")
            raw_abw = row[columns["abw"]].strip()
            abw = float(raw_abw) if raw_abw else None
            if abw is not None and (not math.isfinite(abw) or abw < 0):
                raise ValueError("ABW must be finite and nonnegative")
            seen.add(doc)
            observations.append(DailyObservation(doc=int(doc), abw_g=abw))
            source_rows.append({"row": row_number, "doc": int(doc), "abw_g": abw,
                                "cells": {field: {"column": name, "original": row[name]} for field, name in columns.items()}})
        except (ValueError, TypeError) as exc:
            issues.append({"row": row_number, "reason": str(exc)})
    dataset = CompletedCycleDataset(cycle={"cycle_id": specification["cycle_id"]}, daily_observations=observations,
                                    harvest_events=[], cost_records=[])
    values = sorted((row.doc, row.abw_g) for row in observations if row.abw_g is not None)
    blocked = bool(issues) or len(values) < 3
    last_day = max((day for day, _ in values), default=0)
    tail_start = math.floor(last_day * 0.7) + 1
    backtest = backtest_growth(dataset, checkpoints=tuple(day for day, _ in values if day >= 7), horizons=(7, 14)) if not blocked else {"predictions": []}
    predictions = [row for row in backtest["predictions"] if row["checkpoint_doc"] + row["horizon_days"] >= tail_start]
    locations = {row["doc"]: row["row"] for row in source_rows}
    for row in predictions:
        row["source_cutoff_row"] = locations[row["checkpoint_doc"]]
        row["source_target_row"] = locations[row["checkpoint_doc"] + row["horizon_days"]]
    groups = defaultdict(list)
    for row in predictions:
        groups[(row["model"], row["horizon_days"])].append(row["error_g"])
    metrics = [{"model": model, "horizon_days": horizon, "count": len(errors),
                "mae_g": statistics.mean(abs(error) for error in errors), "bias_g": statistics.mean(errors),
                "rmse_g": math.sqrt(statistics.mean(error ** 2 for error in errors))} for (model, horizon), errors in groups.items()]
    linear_runs = []
    start = 0
    slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(values, values[1:])]
    for end in range(1, len(slopes) + 1):
        if end == len(slopes) or abs(slopes[end] - slopes[start]) > 1e-7:
            if end - start >= 4:
                linear_runs.append({"from_doc": values[start][0], "to_doc": values[end][0], "adg_g_per_day": slopes[start]})
            start = end
    column_quality = {}
    for field, name in columns.items():
        raw = [row["cells"][field]["original"] for row in source_rows]
        present = [value for value in raw if value.strip()]
        column_quality[field] = {"column": name, "missing": len(raw) - len(present), "distinct_reported_values": len(set(present))}
    return {"path": str(path), "source_sha256": hashlib.sha256(content).hexdigest(), "cycle_id": specification["cycle_id"],
            "provenance": specification["provenance"], "measurement_status": specification.get("measurement_status", "unclassified"),
            "rows": len(source_rows), "day_range": [min((day for day, _ in values), default=None), last_day],
            "issues": issues, "backtest_blocked": blocked, "column_quality": column_quality,
            "potential_linear_interpolation_segments": linear_runs,
            "abw_below_feeding_table_minimum": sum(weight < 2 for _, weight in values),
            "tail_target_start_doc": tail_start, "metrics": metrics, "predictions": predictions, "source_rows": source_rows,
            "biological_validation_established": False,
            "limitations": ["Reported daily series may include interpolation; independent measured targets unidentified",
                            "Only early-cycle records; no full-cycle or cross-farm validation",
                            "Feed supplied is not evidence of optimal feeding; missing chemistry/protein prevents feeding-model validation",
                            "Retrospective tail check; no causal conclusions or simulator calibration"]}


def main():
    parser = argparse.ArgumentParser(description="Review explicitly mapped local farm records without changing them")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output must be unused")
    specifications = json.loads(args.manifest.read_text())
    reports = [review_source((args.manifest.parent / entry["path"]).resolve(), entry) for entry in specifications["sources"]]
    source_files = [Path(__file__), Path(__file__).resolve().parents[1] / "scientific_validation/backtesting.py",
                    Path(__file__).resolve().parents[1] / "scientific_validation/schemas.py"]
    report = {"version": "farm-records-review-v1", "mapping_manifest": specifications,
              "implementation": {path.name: path.read_text() for path in source_files}, "sources": reports,
              "biological_validation_established": False, "synthetic_benchmark_modified": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "sources": [{"cycle": row["cycle_id"], "rows": row["rows"],
                       "metrics": row["metrics"], "blocked": row["backtest_blocked"]} for row in reports]}, indent=2))


if __name__ == "__main__":
    main()
