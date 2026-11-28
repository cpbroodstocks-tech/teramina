"""Synthetic farm-model cycles for configuration-level RSI tasks.

Each cycle is a 15-day daily series produced through the audited farm feed/biomass stack
(farm_model_worlds.FarmWorld) under a seeded, day-varying water schedule plus per-day
measurement noise. Evidence kind: synthetic. These records satisfy the RSI task gate
(disjoint development/selection/test cycles) that the two real farm records cannot.
"""
import math
import random
from datetime import date, timedelta

from .artificial_worlds import seed_for
from .farm_model_worlds import NOISE_KG, FarmContext, FarmWorld

VERSION = "farm-world-records-v1"
START_DATE = date(2024, 1, 1)
METRICS = ("abw_g", "biomass_kg", "feed_given_kg", "survival_rate", "do_mg_l", "temperature_c")
COLUMNS = {"abw_g": "B", "biomass_kg": "C", "feed_given_kg": "D", "survival_rate": "E",
           "do_mg_l": "F", "temperature_c": "G"}
MECHANISM_WEIGHTS = (("temperature", 0.3), ("water_adjusted", 0.3), ("dpi", 0.2),
                     ("partial_harvest", 0.1), ("declining_survival", 0.1))


def water_schedule(day, phase):
    """Day-varying, per-cycle-phased water inputs inside the audited domains."""
    temperature = 24 + 3 * math.sin(2 * math.pi * day / 9 + phase)
    oxygen = 4.5 + 1.5 * math.cos(2 * math.pi * day / 7 + phase)
    ammonia = 0.4 + 0.25 * math.sin(2 * math.pi * day / 5 + phase)
    return (max(19.0, min(32.0, temperature)),
            max(2.0, min(9.0, oxygen)),
            max(0.0, min(2.09, ammonia)))


def generate_records(seed, cycles=9):
    if not 6 <= cycles <= 60:
        raise ValueError("Synthetic farm-model RSI requires 6–60 cycles for the disjoint task splits")
    rng = random.Random(seed_for(seed, "farm-world-records", VERSION))
    records, manifest = [], []
    for index in range(cycles):
        mechanism = rng.choices([name for name, _ in MECHANISM_WEIGHTS],
                                weights=[weight for _, weight in MECHANISM_WEIGHTS])[0]
        protein = rng.choice((32, 36, 40))
        context = FarmContext(rng.choice((5.0, 10.0, 12.0, 16.0)),
                              rng.choice((80000, 100000, 120000, 160000)),
                              rng.choice((0.75, 0.8, 0.85, 0.9)))
        world = FarmWorld(mechanism, protein, context, seed_for(seed, "farm-world-records", index))
        cycle_id = f"farmworld-{seed}-{index:02d}"
        phase = rng.uniform(0, 2 * math.pi)
        for day in range(15):
            doc = day + 2
            temperature, oxygen, ammonia = water_schedule(day, phase)
            values = world.output((day, round(temperature, 3), round(oxygen, 3), round(ammonia, 3)))
            noise = random.Random(seed_for(world.seed, "measure", doc)).uniform(-NOISE_KG, NOISE_KG)
            survival = values["population_count"] / context.stocking_count * 100
            metrics = {"abw_g": values["weight_g"], "biomass_kg": values["biomass_kg"],
                       "feed_given_kg": max(0.0, values["feed_kg_per_day"] + noise),
                       "survival_rate": survival, "do_mg_l": oxygen, "temperature_c": temperature}
            row = {"record_id": f"{cycle_id}-{doc}", "farm_id": "farm-model-worlds", "pond_id": f"pond-{index:02d}",
                   "cycle_id": cycle_id, "doc": doc, "observed_at": (START_DATE + timedelta(days=doc)).isoformat(),
                   "cells": {"doc": {"cell": f"'Worlds'!A{doc + 1}", "original": str(doc)}}}
            for metric in METRICS:
                value = round(metrics[metric], 4)
                row[metric] = value
                row["cells"][metric] = {"cell": f"'Worlds'!{COLUMNS[metric]}{doc + 1}",
                                        "measurement_status": "measured", "original": str(value)}
            records.append(row)
        manifest.append({"cycle_id": cycle_id, "mechanism": mechanism, "protein": protein,
                         "context": {"initial_weight_g": context.initial_weight_g,
                                     "stocking_count": context.stocking_count,
                                     "survival_fraction": context.survival_fraction},
                         "phase": round(phase, 6), "world_seed": world.seed,
                         "evidence_kind": "synthetic_existing_model"})
    return records, {"version": VERSION, "seed": seed, "cycles": cycles, "evidence_kind": "synthetic_existing_model",
                     "limitations": ["Existing farm code is a conditional scenario generator, not a calibrated pond simulator",
                                     "Constant 0.15 g/day growth and prescribed survival; no causal feed-to-growth feedback",
                                     "Fifteen-day cycles bound the usable forecast horizon; horizon 1 keeps every per-cycle split at three or more examples"],
                     "worlds": manifest}
