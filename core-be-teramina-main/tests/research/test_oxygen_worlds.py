"""Oxygen world admission audit and mechanical invariants."""

from teramina.research.oxygen_world_audit import audit_oxygen_worlds
from teramina.research.oxygen_worlds import OxygenWorld, WorldParams, oxygen_saturation, photosynthesis


def test_admission_audit_passes():
    result = audit_oxygen_worlds()
    assert result["status"] == "admitted_with_restrictions"
    assert result["biological_validation"] == "not_established"
    assert all(check["passed"] for check in result["checks"])


def test_seed_reproducibility():
    a = OxygenWorld(WorldParams(), seed=17).truth(24)
    b = OxygenWorld(WorldParams(), seed=17).truth(24)
    assert [row["do_true"] for row in a] == [row["do_true"] for row in b]


def test_photosynthesis_is_zero_at_night():
    assert all(photosynthesis(h, 1.0) == 0.0 for h in (0, 3, 5, 19, 23))
    assert photosynthesis(12, 1.0) == 1.0


def test_saturation_falls_with_temperature():
    assert oxygen_saturation(30, 15) < oxygen_saturation(26, 15)


def test_oxygen_stays_nonnegative():
    truth = OxygenWorld(WorldParams(l_mean_mg_l_h=0.9), seed=3).truth(96)
    assert min(row["do_true"] for row in truth) >= 0.0


def test_demand_drift_mechanism():
    truth = OxygenWorld(
        WorldParams(drift_onset_hours=12, drift_rate_mg_l_h2=0.05), seed=17
    ).truth(24)
    before = max(row["L"] for row in truth if row["t_hours"] < 12)
    after = max(row["L"] for row in truth if row["t_hours"] >= 20)
    assert after > before + 0.2
