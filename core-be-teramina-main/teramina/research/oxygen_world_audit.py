"""Executable, bounded admission checks for the oxygen worlds.

Mirrors farm_model_audit.py: mechanical invariants only, no biological
certification. A world that fails any check is refused for experiments —
invalid model output is never clipped or imputed downstream.
"""

import hashlib
import json

from .oxygen_worlds import (
    DT_MINUTES,
    OxygenWorld,
    WorldParams,
    oxygen_saturation,
    photosynthesis,
)

DT_H = DT_MINUTES / 60


def audit_oxygen_worlds():
    checks = []

    def require(name, condition, detail):
        if not condition:
            raise ValueError(f"Oxygen world admission failed: {name}")
        checks.append({"check": name, "passed": True, "detail": detail})

    # Photochemistry window: no production outside 06:00-18:00.
    require(
        "photosynthesis_window",
        all(photosynthesis(h, 1.0) == 0.0 for h in list(range(0, 24)) if h < 6 or h >= 18)
        and photosynthesis(12, 1.0) == 1.0,
        "P is zero at night and peaks at noon by construction",
    )

    # Saturation is monotone decreasing in temperature.
    require(
        "saturation_monotone",
        all(
            oxygen_saturation(t2, 15) < oxygen_saturation(t1, 15)
            for t1, t2 in ((26, 30), (30, 34))
        ),
        "O* falls as temperature rises",
    )

    baseline = WorldParams()
    world = OxygenWorld(baseline, seed=17)
    truth = world.truth(48)

    # Early morning (05:00-06:00): aerator off, no light. The planted balance
    # dO = dt * (kLa_surface*(O_sat - O) + P - L) must hold exactly per step.
    pairs = [
        (a, b)
        for a, b in zip(truth, truth[1:])
        if 5.0 <= a["t_hours"] % 24 < 6.0
    ]
    errors = [
        (b["do_true"] - a["do_true"])
        - DT_H * (baseline.surface_kla_per_h * (a["saturation"] - a["do_true"]) + a["P"] - b["L"])
        for a, b in pairs
    ]
    require(
        "balance_identity_holds",
        bool(pairs) and max(abs(e) for e in errors) < 1e-6,
        f"{len(pairs)} early-morning step pairs reproduce the planted balance exactly",
    )

    # Aerator asymptote: night aerator pulls O toward saturation, never above.
    night = [row for row in truth if row["aeration"] and row["t_hours"] % 24 >= 19]
    require(
        "aerator_never_exceeds_saturation",
        night and all(row["do_true"] <= row["saturation"] + 1e-9 for row in night),
        "with kLa > 0, O approaches O* from below",
    )

    # Reproducibility: same seed and params -> identical truth digest.
    digest = lambda rows: hashlib.sha256(  # noqa: E731
        json.dumps([round(r["do_true"], 9) for r in rows]).encode()
    ).hexdigest()
    require(
        "seed_reproducibility",
        digest(OxygenWorld(baseline, seed=17).truth(48)) == digest(truth),
        "identical seed yields identical truth series",
    )

    # Sensor bias shifts measurements only; truth is untouched. State seeding
    # excludes bias/noise, so the biased world's truth equals the baseline's.
    biased = OxygenWorld(WorldParams(sensor_bias=0.4, sensor_noise_sd=0.0), seed=17)
    measured = list(biased.stream_rows(2))
    biased_truth = biased.truth(48)
    require(
        "bias_shifts_measurements_only",
        measured
        and abs(measured[0]["do_mg_l"] - biased_truth[0]["do_true"] - 0.4) < 1e-3
        and abs(biased_truth[0]["do_true"] - truth[0]["do_true"]) < 1e-9,
        "measurement = truth + bias (4-decimal stream rounding); truth unchanged",
    )

    # kLa error scales the aerator response: after one evening hour of aeration
    # from the same initial state, the full-gain world is measurably higher.
    weak = OxygenWorld(WorldParams(aerator_gain_factor=0.5), seed=17).truth(24)
    strong = OxygenWorld(WorldParams(aerator_gain_factor=1.0), seed=17).truth(24)
    weak_o = next(row for row in weak if row["t_hours"] == 20.0)["do_true"]
    strong_o = next(row for row in strong if row["t_hours"] == 20.0)["do_true"]
    require(
        "kla_error_scales_aeration",
        strong_o > weak_o + 0.2,
        f"evening O at t=20h: half-gain {weak_o:.3f} < full-gain {strong_o:.3f}",
    )

    # Demand drift raises L linearly after onset.
    drifting = OxygenWorld(
        WorldParams(drift_onset_hours=12, drift_rate_mg_l_h2=0.05), seed=17
    ).truth(24)
    before = [r for r in drifting if r["t_hours"] < 12]
    after = [r for r in drifting if r["t_hours"] >= 20]
    require(
        "drift_raises_demand",
        after and after[-1]["L"] > before[-1]["L"] + 0.2,
        f"L rises from {before[-1]['L']:.3f} to {after[-1]['L']:.3f} after onset",
    )

    # Algal crash collapses photosynthesis in daylight.
    crashed = OxygenWorld(
        WorldParams(crash_onset_hours=20), seed=17
    ).truth(48)
    daytime = [r for r in crashed if 6 <= r["t_hours"] % 24 < 18]
    require(
        "crash_collapses_photosynthesis",
        daytime and all(r["P"] == 0.0 for r in daytime if r["t_hours"] >= 20),
        "P is zero during daylight after the crash onset",
    )

    # Stream contract: rows carry only contract fields, never planted truth.
    row = next(world.stream_rows(1))
    require(
        "stream_contract",
        set(row) == {"ts", "do_mg_l", "temperature_c", "depth_m", "aeration_state",
                     "sensor_status", "provenance"},
        "stream rows expose contract fields only; planted truth is host-only",
    )

    return {
        "status": "admitted_with_restrictions",
        "biological_validation": "not_established",
        "checks": checks,
        "restrictions": [
            "Single compartment, prescribed aeration schedule (19:00-05:00), constant temperature/salinity",
            "L is a random walk with planted mechanisms; no feedback from O to L",
            "O is clamped at zero — the clamp is part of the planted world, not an imputation",
            "Sensor noise is Gaussian and independent per step",
        ],
    }
