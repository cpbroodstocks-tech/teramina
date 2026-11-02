"""Reproducible descriptive checks on explicitly mapped, local CSV records."""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
from decimal import Decimal
from pathlib import Path

from openpyxl.utils import get_column_letter

from .inputs import map_observations
from .reviews import build_cycle_review
from .schemas import CycleReviewRequest, Mapping


def baseline_source(path, specification):
    content = path.read_bytes()
    if len(content) > 5 * 1024 * 1024:
        raise ValueError("Use a CSV file of at most 5 MB")
    if specification["abw_unit"] != "g":
        raise ValueError("Baseline requires explicitly declared weight units in grams")
    raw = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
    headers = raw[0]
    columns = specification["columns"]
    day_index, weight_index = headers.index(columns["doc"]), headers.index(columns["abw"])
    cycle_index = len(headers)
    rows = [[{"value": value} for value in [*row, "Cycle" if index == 0 else specification["cycle_id"]]]
            for index, row in enumerate(raw)]
    settings = Mapping(sheet=path.name, columns={"cycle_id": get_column_letter(cycle_index + 1),
                       "doc": get_column_letter(day_index + 1), "abw_g": get_column_letter(weight_index + 1)})
    preview = map_observations([{"name": path.name, "rows": rows}], settings)
    if preview["blocked"]:
        raise ValueError(f"Baseline import errors: {preview['errors']}")
    source_hash = hashlib.sha256(content).hexdigest()
    request = CycleReviewRequest(snapshot_id=source_hash, cycle_id=specification["cycle_id"])
    result = build_cycle_review(preview["records"], settings.model_dump(), request)
    # Independent arithmetic reads the original CSV text with Decimal, without using the review's normalized records.
    weights = sorted((int(row[day_index]), Decimal(row[weight_index])) for row in raw[1:] if row[weight_index].strip())
    change = weights[-1][1] - weights[0][1]
    elapsed = weights[-1][0] - weights[0][0]
    expected_daily_change = change / Decimal(elapsed)
    checks = {
        "weight_count_matches_csv": result["weight"]["recorded_count"] == len(weights),
        "endpoint_change_matches_decimal": math.isclose(result["weight"]["change_g"], float(change), abs_tol=1e-12),
        "elapsed_day_change_matches_decimal": math.isclose(result["weight"]["average_daily_change_g"], float(expected_daily_change), abs_tol=1e-12),
        "unknown_weight_history_retained": result["weight"]["statuses"]["unknown"] == len(weights),
        "unconfirmed_feed_not_totalled": result["feed"]["total_kg"] is None,
    }
    if not all(checks.values()):
        raise ValueError(f"Independent baseline checks failed: {checks}")
    return {"path": str(path), "source_sha256": source_hash, "mapping": settings.model_dump(),
            "cycle_id": specification["cycle_id"], "request": request.model_dump(), "review": result,
            "independent_checks": checks, "decimal_reference": {"change_g": str(change), "elapsed_days": elapsed,
                "average_daily_change_g": str(expected_daily_change)},
            "scope": "Descriptive arithmetic only. Measurement history is unknown. Feed units and daily/cumulative meaning are unconfirmed in this manifest; feed is not normalized or totalled."}


def main():
    parser = argparse.ArgumentParser(description="Check cycle-review arithmetic on explicitly mapped local farm CSVs")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output must be unused")
    specifications = json.loads(args.manifest.read_text())
    sources = [baseline_source((args.manifest.parent / item["path"]).resolve(), item) for item in specifications["sources"]]
    source_files = [Path(__file__), *(Path(__file__).with_name(name) for name in ("reviews.py", "inputs.py", "schemas.py"))]
    report = {"version": "cycle-review-baseline-v1", "python": platform.python_version(),
              "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
              "implementation_hashes": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files},
              "sources": sources, "owner_usefulness_assessed": False, "biological_validation_established": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        json.dump(report, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({"output": str(args.output), "sources": [{"cycle": item["cycle_id"],
        "recorded_weights": item["review"]["weight"]["recorded_count"], "change_g": item["review"]["weight"]["change_g"],
        "average_daily_change_g": item["review"]["weight"]["average_daily_change_g"], "checks": item["independent_checks"]} for item in sources]}, indent=2))


if __name__ == "__main__":
    main()
