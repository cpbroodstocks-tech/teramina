from datetime import datetime, timezone
from teramina.cycle_data.services.cycle_state import build_cycle_state


def state(rows, **kwargs):
    return build_cycle_state(rows, cycle_id="c", start_date=datetime(2026, 9, 1),
                             now=datetime(2026, 9, 8, tzinfo=timezone.utc), **kwargs)


def test_zero_missing_future_and_forecast_are_distinct():
    result = state([{"doc": 8, "nh3": 0, "do_avg": 0}, {"doc": 9, "nh3": 9},
                    {"doc": 8, "category": "forecast", "abw": 20}])
    assert result["metrics"]["nh3"]["value"] == 0
    assert result["metrics"]["do_avg"]["value"] == 0
    assert result["metrics"]["abw"]["value"] is None


def test_stale_conflicting_and_duplicate_observations():
    result = state([{"doc": 1, "nh3": .1}, {"doc": 8, "date": "2026-09-06", "nh3": .2},
                    {"doc": 8, "abw": 10}, {"doc": 8, "abw": 11}])
    assert result["metrics"]["nh3"]["freshness"] == "stale"
    assert result["metrics"]["abw"]["freshness"] == "conflict"
    assert {i["code"] for i in result["data_quality"]} == {"date_doc_conflict", "duplicate_measurement"}


def test_biomass_and_sparse_trend_use_observation_dates():
    result = state([{"doc": 5, "do_avg": 6}, {"doc": 8, "do_avg": 3, "abw": 10, "population": 100000}])
    assert result["metrics"]["biomass"]["value"] == 1000
    assert result["metrics"]["biomass"]["provenance"] == "derived"
    assert result["trends"]["do_avg"]["change_per_day"] == -1


def test_decision_cutoff_excludes_later_observations():
    result = state([{"doc": 4, "nh3": .1}, {"doc": 8, "nh3": .8}], doc=4)
    assert result["metrics"]["nh3"]["value"] == .1
    assert result["cutoff"] == "2026-09-04"


def test_farm_partition_never_shares_farms_and_cycle_fallback_is_explicit():
    from teramina.scientific_validation.grouping import grouped_cycle_split
    farms = {"a1": "a", "a2": "a", "b1": "b", "b2": "b"}
    kind, train, test = grouped_cycle_split(farms)
    assert kind == "farm"
    assert set(farms[cid] for cid in train).isdisjoint(farms[cid] for cid in test)
    assert grouped_cycle_split(dict(reversed(list(farms.items())))) == (kind, train, test)
    kind, train, test = grouped_cycle_split({"a1": "a", "a2": "a"})
    assert kind == "cycle" and set(train).isdisjoint(test)


def test_future_time_on_same_farm_day_is_excluded():
    result = state([{"doc": 8, "date": "2026-09-08T23:00:00+07:00", "do_avg": 8}])
    assert result["metrics"]["do_avg"]["value"] is None
