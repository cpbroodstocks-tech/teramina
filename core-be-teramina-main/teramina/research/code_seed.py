"""Inspectable bootstrap agent. Local proposals are explicit template mutations."""

SEED_SOURCE = '''WINDOW = 14
STEP = 4

def numeric(value, separator="."):
    if isinstance(value, str):
        value = value.replace(separator, ".")
    return float(value)

def forecast(task):
    history = sorted(task["history"])[-WINDOW:]
    first_day, first = history[0]
    last_day, last = history[-1]
    slope = (last - first) / (last_day - first_day)
    return last + slope * task["horizon"]

def solve(task):
    if task["kind"] == "forecast":
        return {"value": forecast(task)}
    if task["kind"] == "validation":
        seen, bad = set(), []
        for row in task["rows"]:
            if row["id"] in seen or row["value"] is None or row["value"] < 0:
                bad.append(row["cell"])
            seen.add(row["id"])
        return {"invalid_cells": sorted(bad)}
    current = {}
    for row in task["rows"]:
        if row["id"] not in current or row["revision"] > current[row["id"]]["revision"]:
            current[row["id"]] = row
    rows = sorted([row for row in current.values() if row["value"] is not None], key=lambda row: row["day"])
    if task["operation"] == "latest":
        rows = rows[-1:]
    values = [numeric(row["value"], task["decimal_separator"]) * task["scale"] for row in rows]
    value = sum(values) / len(values) if task["operation"] == "mean" else sum(values)
    return {"value": value, "cells": [row["cell"] for row in rows]}

def propose(source, feedback, count, generation, seed):
    step = STEP
    shorter = source.replace("WINDOW = " + str(WINDOW), "WINDOW = " + str(max(2, WINDOW-step)))
    shorter = shorter.replace("STEP = " + str(STEP), "STEP = " + str(max(1, STEP-1)))
    longer = source.replace("WINDOW = " + str(WINDOW), "WINDOW = " + str(min(60, WINDOW+step)))
    original = "    slope = (last - first) / (last_day - first_day)"
    regression = "    mean_day = sum(row[0] for row in history) / len(history)\\n    mean_value = sum(row[1] for row in history) / len(history)\\n    slope = sum((row[0]-mean_day)*(row[1]-mean_value) for row in history) / sum((row[0]-mean_day)**2 for row in history)"
    alternative = source.replace("\\n" + original + "\\n", "\\n" + regression + "\\n")
    choices = [shorter, alternative, longer]
    return {"sources": choices[:count], "instruction": "Improve solve and propose from development feedback. Preserve source citations, corrections and valid zeros."}
'''
