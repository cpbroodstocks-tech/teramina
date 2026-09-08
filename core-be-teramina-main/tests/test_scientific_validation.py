"""Scientific-validation contracts, integrity checks, and baseline tests."""

import json
from datetime import datetime
from io import StringIO

from django.core.management import call_command

from teramina.cost_data.models.cost_data_model import CostData
from teramina.cost_data.selectors import get_cycle_cost_data
from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import ResultData
from teramina.data_generator.forecast.utils import update_harvest_recommendation_table
from teramina.farm.models.farm_model import Farm
from teramina.harvest.models.harvest_recommendation_model import HarvestRecommendation
from teramina.harvest.models.harvest_record_model import HarvestRecord
from teramina.pond.models.pond_model import Pond
from teramina.scientific_validation.backtesting import (
    aggregate_backtest_predictions,
    backtest_growth,
    backtest_operational_series,
)
from teramina.scientific_validation.schemas import (
    CompletedCycleDataset,
    CostRecord,
    DailyObservation,
    HarvestEvent,
)
from teramina.scientific_validation.services import (
    export_completed_cycle,
    validate_completed_cycle,
)


def _dataset(growth_per_day=0.2, include_final=True):
    observations = [
        DailyObservation(
            doc=doc,
            abw_g=1 + growth_per_day * doc,
            survival_rate=90 - doc * 0.1,
            population=100_000 - doc * 100,
            initial_stocking=100_000,
            biomass_kg=500 + doc * 10,
            feed_given_kg=20,
        )
        for doc in range(1, 121)
    ]
    harvests = (
        [HarvestEvent(harvest_type="final", doc=120, biomass_kg=1700, revenue_idr=100_000_000)]
        if include_final
        else []
    )
    return CompletedCycleDataset(
        cycle={"cycle_id": "cycle-1", "farm_id": "farm-1"},
        daily_observations=observations,
        harvest_events=harvests,
        cost_records=[CostRecord(category="feed", total_idr=10_000_000)],
        measurement_metadata={
            "measurement_methods": {
                "abw": "documented_sampling_protocol",
                "survival_rate": "documented_estimation_protocol",
                "water_quality": "calibrated_meter",
            }
        },
    )


def test_quality_report_accepts_complete_consistent_cycle():
    report = validate_completed_cycle(_dataset())

    assert report.eligible_for_backtest is True
    assert report.score == 100
    assert report.issues == []


def test_quality_report_blocks_negative_data_and_missing_final_harvest():
    dataset = _dataset(include_final=False)
    dataset.daily_observations[10].biomass_kg = -1

    report = validate_completed_cycle(dataset)
    codes = {issue.code for issue in report.issues}

    assert report.eligible_for_backtest is False
    assert {"negative_biomass_kg", "missing_final_harvest"} <= codes


def test_growth_backtest_uses_only_trailing_observations():
    result = backtest_growth(_dataset(growth_per_day=0.2))
    metrics = {
        (row["model"], row["horizon_days"]): row for row in result["metrics"]
    }

    assert metrics[("rolling_adg", 30)]["mae_g"] == 0
    assert metrics[("fixed_adg_0.15", 30)]["mae_g"] == 1.5


def test_operational_backtest_covers_survival_and_biomass():
    result = backtest_operational_series(_dataset())
    metrics = {
        (row["outcome"], row["model"], row["horizon_days"]): row
        for row in result["metrics"]
    }

    assert metrics[("survival_rate", "rolling_trend", 30)]["mae"] == 0
    assert metrics[("biomass_kg", "rolling_trend", 30)]["mae"] == 0
    assert metrics[("survival_rate", "persistence", 30)]["mae"] == 3
    assert metrics[("biomass_kg", "persistence", 30)]["mae"] == 300


def test_aggregate_metrics_retain_cycle_and_farm_counts():
    predictions = [
        {
            "cycle_id": "cycle-1",
            "farm_id": "farm-1",
            "outcome": "abw",
            "unit": "g",
            "model": "rolling_adg",
            "horizon_days": 7,
            "error": 1,
        },
        {
            "cycle_id": "cycle-2",
            "farm_id": "farm-2",
            "outcome": "abw",
            "unit": "g",
            "model": "rolling_adg",
            "horizon_days": 7,
            "error": -1,
        },
    ]

    metrics = aggregate_backtest_predictions(predictions)
    overall = next(row for row in metrics if row["scope"] == "overall")
    assert overall["cycle_count"] == 2
    assert overall["farm_count"] == 2
    assert overall["mae"] == 1
    assert len([row for row in metrics if row["scope"] == "farm"]) == 2


def test_cycle_cost_selector_prefers_explicit_cycle_field():
    CostData(farm_id="cycle-1", data=[{"total": 1}]).save()
    explicit = CostData(cycle_id="cycle-1", data=[{"total": 2}]).save()

    assert get_cycle_cost_data("cycle-1").id == explicit.id


def test_cost_cycle_backfill_is_dry_run_by_default_and_apply_is_explicit():
    cycle = Cycle(name="Completed", start_date=datetime.now(), pond_id="pond-1").save()
    legacy = CostData(farm_id=str(cycle.id), data=[{"total": 1}]).save()
    output = StringIO()

    call_command("backfill_cost_cycle_ids", stdout=output)
    legacy.reload()
    assert legacy.cycle_id is None
    assert "candidates=1, migrated=0" in output.getvalue()

    call_command("backfill_cost_cycle_ids", "--apply", stdout=StringIO())
    legacy.reload()
    assert legacy.cycle_id == str(cycle.id)
    assert legacy.farm_id is None


def test_recommendation_update_persists_reproducibility_provenance():
    provenance = {
        "model_version": "harvest-gate0-v1",
        "input_snapshot": {"historical_rows": [{"doc": 60}]},
        "assumptions": {"partial_harvest_fraction": 0.25},
        "source_dates": {"price_source_date": None},
    }
    update_harvest_recommendation_table(
        "cycle-1", {"final": {"doc": 100, "biomass": 1000}}, provenance
    )

    recommendation = HarvestRecommendation.objects(cycle_id="cycle-1").first()
    assert recommendation.model_version == "harvest-gate0-v1"
    assert recommendation.input_snapshot == provenance["input_snapshot"]
    assert recommendation.generated_at is not None


def test_completed_cycle_export_uses_versioned_canonical_units():
    farm = Farm(name="Farm", location="ID", user_id="user-1").save()
    pond = Pond(name="Pond", size=1000, farm_id=str(farm.id)).save()
    cycle = Cycle(name="Cycle", start_date=datetime.now(), pond_id=str(pond.id), is_active=False).save()
    cycle_id = str(cycle.id)
    ResultData(
        cycle_id=cycle_id,
        result_data=[{"doc": 1, "abw": 1.2, "sr": 99, "biomass_kg": 120}],
    ).save()
    HarvestRecord(
        cycle_id=cycle_id,
        harvest_data={"final": {"doc": 1, "biomass": 120, "revenue": 1_000_000}},
    ).save()
    CostData(cycle_id=cycle_id, data=[{"category": "feed", "total": 100}]).save()

    dataset = export_completed_cycle(cycle_id)

    assert dataset.schema_version == "completed-cycle-v2"
    assert dataset.daily_observations[0].abw_g == 1.2
    assert dataset.harvest_events[0].biomass_kg == 120
    assert dataset.cost_records[0].total_idr == 100

    output = StringIO()
    call_command("validate_completed_cycles", "--cycle-id", cycle_id, stdout=output)
    report = json.loads(output.getvalue())
    assert report["report_version"] == "scientific-validation-v2"
    assert report["cycles"][0]["cycle_id"] == cycle_id
    assert report["evidence_summary"]["eligible_cycle_count"] == 1
    assert report["evidence_summary"]["acceptance_thresholds_configured"] is False
