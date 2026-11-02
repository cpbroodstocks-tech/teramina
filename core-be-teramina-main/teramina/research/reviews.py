"""Descriptive cycle reviews; no interpolation, prediction or causal inference."""
import math
from collections import Counter

from .schemas import MEASUREMENT_STATUSES, CycleReviewRequest

REVIEW_VERSION = "cycle-review-v1"


def measurement(record, field, measured_only):
    cell = record.get("cells", {}).get(field, {})
    status = "calculated" if cell.get("formula") else cell.get("measurement_status", "unknown")
    value = record.get(field)
    return {"value": value, "status": status, "source": cell.get("cell"),
            "original": cell.get("original"), "formula": cell.get("formula"),
            "status_source": cell.get("status_cell"),
            "included": value is not None and (not measured_only or status == "measured")}


def build_cycle_review(records, mapping, request: CycleReviewRequest):
    cycle = sorted((row for row in records if row["cycle_id"] == request.cycle_id), key=lambda row: row["doc"])
    if not cycle:
        raise ValueError("Cycle is not present in this dataset")
    start = request.start_day if request.start_day is not None else cycle[0]["doc"]
    end = request.end_day if request.end_day is not None else cycle[-1]["doc"]
    selected = [row for row in cycle if start <= row["doc"] <= end]
    if not selected:
        raise ValueError("No records in the selected culture-day range")
    observations = [{"record_id": row["record_id"], "doc": row["doc"],
                     "day_source": row.get("cells", {}).get("doc", {}).get("cell"),
                     **{field: measurement(row, field, request.measured_only) for field in ("abw_g", "feed_given_kg")}}
                    for row in selected]
    summaries = {}
    for field in ("abw_g", "feed_given_kg"):
        present = [row for row in observations if row[field]["value"] is not None]
        counts = Counter(row[field]["status"] for row in present)
        summaries[field] = {"mapped": field in mapping.get("columns", {}), "recorded_count": len(present),
                            "used_count": sum(row[field]["included"] for row in observations),
                            "missing_rows": len(observations) - len(present),
                            "statuses": {status: counts[status] for status in MEASUREMENT_STATUSES}}
    points = [{"doc": row["doc"], "record_id": row["record_id"], **row["abw_g"]}
              for row in observations if row["abw_g"]["included"]]
    intervals = [{"from_day": before["doc"], "to_day": after["doc"], "elapsed_days": after["doc"] - before["doc"],
                  "change_g": after["value"] - before["value"],
                  "average_daily_change_g": (after["value"] - before["value"]) / (after["doc"] - before["doc"]),
                  "source_cells": [before["source"], after["source"]]}
                 for before, after in zip(points, points[1:])]
    elapsed = points[-1]["doc"] - points[0]["doc"] if len(points) >= 2 else None
    change = points[-1]["value"] - points[0]["value"] if len(points) >= 2 else None
    weight = {**summaries["abw_g"], "first": points[0] if points else None, "last": points[-1] if points else None,
              "change_g": change, "elapsed_days": elapsed,
              "average_daily_change_g": change / elapsed if elapsed else None, "intervals": intervals}
    feed_points = [row["feed_given_kg"] for row in observations if row["feed_given_kg"]["included"]]
    basis = mapping.get("feed_basis", "unknown")
    expected_days = end - start + 1
    feed = {**summaries["feed_given_kg"], "basis": basis,
            "total_kg": math.fsum(row["value"] for row in feed_points) if basis == "daily" and feed_points else None,
            "complete_daily_coverage": basis == "daily" and len(feed_points) == expected_days,
            "source_cells": [row["source"] for row in feed_points]}
    missing_days = expected_days - len(selected)
    limitations = ["Describes recorded values; it does not establish causes, optimal feeding or biological model validity.",
                   "Weight change per elapsed culture day connects recorded endpoints; intervening daily growth is not measured by this calculation."]
    if any(summary["statuses"]["unknown"] for summary in summaries.values()):
        limitations.append("Some measurement histories are unknown; recorded trends cannot be treated as independently measured growth.")
    if request.measured_only:
        limitations.append("Only values labelled measured contribute to calculations. Labels are supplied at import and are not independently verified.")
    if missing_days:
        limitations.append(f"{missing_days} culture days have no imported row in this range; no values were filled in.")
    if not weight["mapped"]:
        limitations.append("Average weight was not mapped in this dataset version.")
    elif weight["used_count"] < 2:
        limitations.append("At least two included weight values on different days are needed to calculate weight change.")
    if not feed["mapped"]:
        limitations.append("Feed was not mapped in this dataset version; no feed total is available.")
    elif basis != "daily":
        limitations.append("Feed total is unavailable: declare daily entries in a new dataset version. Cumulative or unknown entries are not summed.")
    elif not feed["complete_daily_coverage"]:
        limitations.append("Feed sum covers included entries only; missing or excluded days prevent a complete period total.")
    return {"version": REVIEW_VERSION, "cycle_id": request.cycle_id, "measured_only": request.measured_only,
            "period": {"start_day": start, "end_day": end},
            "coverage": {"recorded_days": len(selected), "expected_days": expected_days, "missing_days": missing_days,
                         "source_cells": [row["day_source"] for row in observations]},
            "weight": weight, "feed": feed, "observations": observations, "limitations": limitations}
