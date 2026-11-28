import pytest

from teramina.research.experiments import build_examples
from teramina.research.farm_world_records import generate_records
from teramina.research.rsi import task_suite
from teramina.research.schemas import RSIRequest


def test_generates_full_cycles_with_measured_cells():
    records, manifest = generate_records(20261128, cycles=9)
    assert len(records) == 9 * 15
    assert len({row["cycle_id"] for row in records}) == 9
    assert manifest["evidence_kind"] == "synthetic_existing_model"
    assert len(manifest["worlds"]) == 9
    for row in records:
        assert row["doc"] in range(2, 17)
        for metric in ("abw_g", "biomass_kg", "feed_given_kg", "survival_rate", "do_mg_l", "temperature_c"):
            assert row[metric] is not None
            assert row["cells"][metric]["measurement_status"] == "measured"
            assert row["cells"][metric]["cell"].startswith("'Worlds'!")


def test_cycles_satisfy_the_rsi_task_gate_at_horizon_one():
    records, _ = generate_records(20261128, cycles=9)
    request = RSIRequest(snapshot_id="probe", target="feed_given_kg", horizon=1)
    suite, excluded = task_suite(records, request)
    assert not excluded
    assert {key: len(tasks) for key, tasks in suite.items()} == {"development": 3, "selection": 3, "test": 3}
    partitions = build_examples(records, "feed_given_kg", 1)
    assert all(len(rows) >= 3 for rows in partitions.values())


def test_generation_is_reproducible_and_seed_specific():
    first = generate_records(20261128, cycles=9)[0]
    replay = generate_records(20261128, cycles=9)[0]
    other = generate_records(20261129, cycles=9)[0]
    assert first == replay
    assert [row["record_id"] for row in first] != [row["record_id"] for row in other]


def test_fewer_than_six_cycles_is_rejected_by_the_generator():
    with pytest.raises(ValueError, match="6–60"):
        generate_records(20261128, cycles=5)
