"""Planted-truth oxygen worlds at sensor grain.

The host owns these worlds: every parameter below is planted and hidden from
estimators. Worlds emit contract-v3 streams for the replay harness, and a
separate truth series that only the host's audit, tests and gates may read.

Mechanisms (one world can carry several):
- baseline           constant night demand L, diurnal photosynthesis P
- demand_drift       L rises linearly after drift_onset_hours
- sensor_bias        measurements shifted by a fixed offset (truth unchanged)
- kla_error          aerator transfer scaled by aerator_gain_factor
- algal_crash        photosynthesis collapses to zero after crash_onset_hours

The oxygen balance per 15-minute step:

    dO/dt = kLa * (O_sat - O) + P - L

Aeration schedule: ON from 19:00 to 05:00 (night), OFF during the day.
"""

import hashlib
import json
import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

VERSION = "oxygen-world-v1"
DT_MINUTES = 15
MECHANISMS = ("baseline", "demand_drift", "sensor_bias", "kla_error", "algal_crash")


def seed_for(*parts):
    return int(
        hashlib.sha256(
            json.dumps(parts, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()[:16],
        16,
    )


def _finite(value):
    """Stable digest form for non-finite sentinel floats (inf onsets)."""
    return str(value) if isinstance(value, float) and not math.isfinite(value) else value


def oxygen_saturation(temp_c, salinity_ppt):
    """Compact freshwater/salinity saturation fit, mg/L. Monotone in T."""
    freshwater = 14.61996 - 0.40420 * temp_c + 0.00842 * temp_c**2 - 0.00009 * temp_c**3
    return freshwater * (1 - salinity_ppt * 0.00075)


def photosynthesis(hour, peak):
    """Zero before 06:00 and from 18:00; sinusoidal peak at 12:00."""
    if hour < 6 or hour >= 18:
        return 0.0
    return peak * math.sin(math.pi * (hour - 6) / 12)


def aeration_on(hour, start=19, end=5):
    return hour >= start or hour < end


@dataclass(frozen=True)
class WorldParams:
    temp_c: float = 28.0
    salinity_ppt: float = 15.0
    surface_kla_per_h: float = 0.05
    aerator_kla_per_h: float = 1.8
    l_mean_mg_l_h: float = 0.30
    l_sigma_per_step: float = 0.012
    p_peak_mg_l_h: float = 0.50
    sensor_noise_sd: float = 0.05
    sensor_bias: float = 0.0
    aerator_gain_factor: float = 1.0
    drift_onset_hours: float = float("inf")
    drift_rate_mg_l_h2: float = 0.0
    crash_onset_hours: float = float("inf")
    initial_do_mg_l: float = 5.0
    # World hours are pond-local (Asia/Jakarta): hour 0 = local midnight, so
    # the planted diurnal cycle aligns with the local dawn window.
    start_iso: str = "2026-01-01T00:00:00+07:00"


class OxygenWorld:
    def __init__(self, params=None, seed=17):
        self.params = params or WorldParams()
        self.seed = seed

    def _state_seed(self, kind):
        # sensor_bias and sensor_noise_sd never affect the planted state.
        state_params = {
            key: _finite(value)
            for key, value in vars(self.params).items()
            if key not in ("sensor_bias", "sensor_noise_sd")
        }
        return seed_for(self.seed, kind, state_params)

    # ------------------------------------------------------------------ truth
    def trajectory(self, hours, dt_minutes=DT_MINUTES):
        """Yield (t_hours, O_true, L, P, aeration, saturation) step by step."""
        p = self.params
        rng = random.Random(self._state_seed("state"))
        l_rng = random.Random(self._state_seed("l"))
        dt_h = dt_minutes / 60
        steps = int(round(hours * 60 / dt_minutes))
        oxygen = p.initial_do_mg_l
        demand = p.l_mean_mg_l_h
        saturation = oxygen_saturation(p.temp_c, p.salinity_ppt)
        for step in range(steps):
            t = step * dt_h
            hour = t % 24
            demand = max(
                0.0,
                demand
                + l_rng.gauss(0, p.l_sigma_per_step)
                + (p.drift_rate_mg_l_h2 * dt_h if t >= p.drift_onset_hours else 0.0),
            )
            production = 0.0 if t >= p.crash_onset_hours else photosynthesis(hour, p.p_peak_mg_l_h)
            aerating = aeration_on(hour)
            kla = (p.aerator_kla_per_h if aerating else p.surface_kla_per_h) * p.aerator_gain_factor
            oxygen = max(0.0, oxygen + dt_h * (kla * (saturation - oxygen) + production - demand))
            yield t, oxygen, demand, production, aerating, saturation

    def truth(self, hours, dt_minutes=DT_MINUTES):
        """Host-only ground truth series."""
        return [
            {"t_hours": t, "do_true": oxygen, "L": demand, "P": production,
             "aeration": aerating, "saturation": saturation}
            for t, oxygen, demand, production, aerating, saturation in self.trajectory(hours, dt_minutes)
        ]

    # ---------------------------------------------------------------- stream
    def stream_rows(self, days, dt_minutes=DT_MINUTES, timezone="Asia/Jakarta"):
        """Contract-v3 rows only. No planted truth ever leaves this method."""
        p = self.params
        rng = random.Random(seed_for(self.seed, "sensor", {k: _finite(v) for k, v in vars(p).items()}))
        base = datetime.fromisoformat(p.start_iso)
        for t, oxygen, _demand, _production, aerating, _saturation in self.trajectory(days * 24, dt_minutes):
            measured = oxygen + p.sensor_bias + rng.gauss(0, p.sensor_noise_sd)
            yield {
                "ts": base + timedelta(hours=t),
                "do_mg_l": round(max(0.0, measured), 4),
                "temperature_c": p.temp_c,
                "depth_m": 0.5,
                "aeration_state": aerating,
                "sensor_status": "ok",
                "provenance": {
                    "do_mg_l": "measured",
                    "temperature_c": "measured",
                    "aeration_state": "recorded",
                },
            }
