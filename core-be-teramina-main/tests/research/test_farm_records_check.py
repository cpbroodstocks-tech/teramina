import json

import pytest

from teramina.research.farm_records_check import review_source


SPEC = {"cycle_id": "test", "provenance": "synthetic_test", "abw_unit": "g", "columns": {"doc": "doc", "abw": "abw"}}


def write_series(path, tail_change=0):
    path.write_text("doc,abw\n" + "".join(f"{day},{1 + .1 * day + (tail_change if day == 30 else 0)}\n" for day in range(1, 31)))


def test_sources_preserved_units_and_row_references_recorded(tmp_path):
    path = tmp_path / "cycle.csv"
    write_series(path)
    original = path.read_bytes()
    report = review_source(path, SPEC)
    assert path.read_bytes() == original
    assert report["rows"] == 30 and not report["backtest_blocked"]
    assert all(row["source_cutoff_row"] == row["checkpoint_doc"] + 1 for row in report["predictions"])
    assert report["potential_linear_interpolation_segments"]
    assert not report["biological_validation_established"]


def test_future_target_cannot_change_past_prediction(tmp_path):
    path = tmp_path / "cycle.csv"
    write_series(path)
    before = review_source(path, SPEC)
    write_series(path, tail_change=10)
    after = review_source(path, SPEC)
    targets = lambda report: [row for row in report["predictions"] if row["checkpoint_doc"] + row["horizon_days"] == 30]
    assert [row["predicted_abw_g"] for row in targets(before)] == [row["predicted_abw_g"] for row in targets(after)]
    assert [row["error_g"] for row in targets(before)] != [row["error_g"] for row in targets(after)]


@pytest.mark.parametrize("bad_row", ["2,4", "31,nan", "31,-1", "31.5,4", "32"])
def test_invalid_or_duplicate_data_blocks_backtest(tmp_path, bad_row):
    path = tmp_path / "cycle.csv"
    write_series(path)
    with path.open("a") as stream:
        stream.write(bad_row + "\n")
    report = review_source(path, SPEC)
    assert report["backtest_blocked"] and report["issues"]
    assert report["predictions"] == []


def test_missing_and_zero_are_distinct(tmp_path):
    path = tmp_path / "cycle.csv"
    path.write_text("doc,abw\n1,0\n2,\n3,1\n4,2\n")
    report = review_source(path, SPEC)
    assert report["source_rows"][0]["abw_g"] == 0
    assert report["source_rows"][1]["abw_g"] is None
    assert report["column_quality"]["abw"]["missing"] == 1


def test_explicit_gram_units_required(tmp_path):
    path = tmp_path / "cycle.csv"
    write_series(path)
    with pytest.raises(ValueError, match="gram units"):
        review_source(path, {**SPEC, "abw_unit": "unknown"})
