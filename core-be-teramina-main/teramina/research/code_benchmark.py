"""Synthetic development tasks. Expected answers never enter the guest runtime."""
import math
import random
import statistics

from .inputs import fingerprint

BENCHMARK_VERSION = "aquaculture-research-software-v1"
FAMILIES = ("grounded_calculation", "spreadsheet_validation", "forecasting")


def generate_tasks(seed):
    rng = random.Random(seed)
    tasks = []
    for operation in ("mean", "sum", "latest"):
        values = [0, None, round(rng.uniform(0.1, 3), 3), round(rng.uniform(0.1, 3), 3)]
        rows = [{"id": f"sample-{i}", "day": i + 1, "revision": 1,
                 "value": str(value).replace(".", ",") if value is not None else None, "cell": f"'Samples'!C{i + 2}"}
                for i, value in enumerate(values)]
        # A correction supersedes an earlier record; row ordering must not define identity.
        corrected = round(rng.uniform(0.2, 3), 3)
        rows += [{**rows[2], "value": str(corrected).replace(".", ","), "revision": 2, "cell": "'Samples'!C8"}]
        values[2] = corrected
        rng.shuffle(rows)
        present = [value * 1000 for value in values if value is not None]
        expected = {"value": statistics.mean(present) if operation == "mean" else sum(present) if operation == "sum" else present[-1],
                    "cells": ["'Samples'!C5"] if operation == "latest" else ["'Samples'!C2", "'Samples'!C8", "'Samples'!C5"]}
        tasks.append({"family": FAMILIES[0], "input": {"kind": "summary", "operation": operation, "rows": rows,
            "decimal_separator": ",", "scale": 1000}, "expected": expected})
    for issue in ("blank", "negative", "duplicate"):
        rows = [{"id": f"observation-{i}", "value": rng.randint(0, 10), "cell": f"'Water'!D{i + 2}"} for i in range(5)]
        rows[0]["value"] = 0  # Explicit zero is valid.
        invalid = rng.randint(1, 4)
        if issue == "blank":
            rows[invalid]["value"] = None
        elif issue == "negative":
            rows[invalid]["value"] = -2
        else:
            rows[invalid]["id"] = rows[0]["id"]
        tasks.append({"family": FAMILIES[1], "input": {"kind": "validation", "rows": rows},
                      "expected": {"invalid_cells": [rows[invalid]["cell"]]}})
    for regime in ("linear", "accelerating", "decelerating", "stationary", "noisy_linear", "irregular"):
        start, rate = rng.uniform(0.5, 2), rng.uniform(0.03, 0.08)
        curvature = rng.uniform(0.0008, 0.002)
        def value(day):
            if regime == "accelerating":
                return start + rate * day + curvature * day * day
            if regime == "decelerating":
                return start + rate * math.sqrt(day)
            if regime == "stationary":
                return start
            noise = math.sin(day * 0.6) * 0.015 if regime == "noisy_linear" else 0
            return start + rate * day + noise
        cutoff, horizon = rng.randint(42, 60), rng.choice((3, 7, 14))
        history = [[day, value(day)] for day in range(1, cutoff + 1) if regime != "irregular" or day % 3 != 0 or day == cutoff]
        tasks.append({"family": FAMILIES[2], "input": {"kind": "forecast", "history": history, "horizon": horizon},
                      "expected": {"value": value(cutoff + horizon)}})
    for index, task in enumerate(tasks):
        task["id"] = fingerprint([seed, index])[:16]
    return tasks


def benchmark_suite(seed):
    return {split: generate_tasks(seed * 1009 + offset) for split, offset in (("development", 1), ("selection", 2), ("test", 3))}


def grade(task, answer):
    expected = task["expected"]
    if not isinstance(answer, dict) or set(answer) != set(expected):
        return 1.0
    if "invalid_cells" in expected:
        return 0.0 if isinstance(answer["invalid_cells"], list) and all(isinstance(cell, str) for cell in answer["invalid_cells"]) and sorted(answer["invalid_cells"]) == sorted(expected["invalid_cells"]) else 1.0
    value = answer["value"]
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return 1.0
    try:
        if not math.isfinite(value):
            return 1.0
        loss = min(1.0, abs(value - expected["value"]) / max(1e-6, abs(expected["value"])))
    except OverflowError:
        return 1.0
    if "cells" in expected:
        if not isinstance(answer["cells"], list) or not all(isinstance(cell, str) for cell in answer["cells"]) or sorted(answer["cells"]) != sorted(expected["cells"]):
            return 1.0
    return loss
