from teramina.agent.models.agent_model import ControlLoopRecord
"""Completed-cycle export and deterministic data-quality checks."""

from teramina.cost_data.selectors import get_cycle_cost_data
from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import ResultData
from teramina.farm.models.farm_model import Farm
from teramina.harvest.models.harvest_record_model import HarvestRecord
from teramina.pond.models.pond_model import Pond

from .schemas import (
    CompletedCycleDataset,
    CostRecord,
    DailyObservation,
    HarvestEvent,
    QualityIssue,
    QualityReport,
)


def _number(value):
    if value in (None, ""):
        return None
    return float(value)


def _first_present(row, *keys):
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def _daily_observation(row):
    return DailyObservation(
        doc=int(row["doc"]),
        date=row.get("date"),
        abw_g=_number(_first_present(row, "abw", "adj_abw")),
        survival_rate=_number(_first_present(row, "sr", "survival_rate")),
        population=_number(row.get("population")),
        biomass_kg=_number(_first_present(row, "biomass_kg", "biomass", "pond_biomass")),
        feed_given_kg=_number(row.get("feed_given")),
        temperature_c=_number(row.get("temperature")),
        dissolved_oxygen_mg_l=_number(row.get("do")),
        ammonia_mg_l=_number(row.get("nh3")),
        salinity_ppt=_number(row.get("salinity")),
        ph=_number(_first_present(row, "ph", "ph_morning")),
        turbidity=_number(row.get("turbidity")),
        initial_stocking=_number(row.get("initial_stocking")),
        fcr=_number(_first_present(row, "fcr", "realized_fcr")),
        protein_content_pct=_number(row.get("protein_content")),
    )


def _harvest_events(harvest_data):
    events = []
    for key, value in (harvest_data or {}).items():
        doc = value.get("doc")
        biomass = value.get("biomass")
        if doc in (None, "") or biomass in (None, ""):
            continue
        events.append(
            HarvestEvent(
                harvest_type="final" if key == "final" else "partial",
                doc=int(doc),
                biomass_kg=float(biomass),
                revenue_idr=_number(value.get("revenue")),
            )
        )
    return sorted(events, key=lambda event: event.doc)


def export_completed_cycle(cycle_id: str) -> CompletedCycleDataset:
    """Export one cycle using a stable validation schema."""
    cycle = Cycle.objects(id=cycle_id).first()
    if not cycle:
        raise ValueError(f"Cycle {cycle_id} not found")
    pond = Pond.objects(id=cycle.pond_id).first()
    farm = Farm.objects(id=pond.farm_id).first() if pond else None
    result_doc = ResultData.objects(cycle_id=cycle_id).first()
    harvest_doc = HarvestRecord.objects(cycle_id=cycle_id).first()
    cost_doc = get_cycle_cost_data(cycle_id)

    observations = [
        _daily_observation(row)
        for row in (result_doc.result_data if result_doc else [])
        if row.get("doc") is not None
        and row.get("category", "historical") == "historical"
    ]
    costs = [
        CostRecord(
            date=row.get("date"),
            category=str(row.get("category") or "other"),
            description=str(row.get("description") or ""),
            total_idr=float(row.get("total") or row.get("total_cost") or 0),
        )
        for row in (cost_doc.data if cost_doc else [])
    ]
    return CompletedCycleDataset(
        cycle={
            "cycle_id": cycle_id,
            "cycle_name": cycle.name,
            "start_date": cycle.start_date,
            "is_active": cycle.is_active,
            "pond_id": str(pond.id) if pond else None,
            "pond_name": pond.name if pond else None,
            "pond_size_m2": pond.size if pond else None,
            "pond_depth_m": pond.depth if pond else None,
            "pond_construction": pond.pond_construction if pond else None,
            "pond_shape": pond.pond_shape if pond else None,
            "farm_id": str(farm.id) if farm else None,
            "farm_name": farm.name if farm else None,
            "demo_scenario": cycle.demo_scenario,
            "farm_location": farm.location if farm else None,
            "start_year": cycle.start_date.year if cycle.start_date else None,
            "start_month": cycle.start_date.month if cycle.start_date else None,
        },
        interventions=[loop.to_dict() for loop in ControlLoopRecord.objects(cycle_id=cycle_id)],
        daily_observations=sorted(observations, key=lambda row: row.doc),
        harvest_events=_harvest_events(harvest_doc.harvest_data if harvest_doc else {}),
        cost_records=costs,
        measurement_metadata={
            "units": {
                "abw_g": "g/animal",
                "survival_rate": "stored source scale; expected 0..100",
                "population": "animals",
                "biomass_kg": "kg",
                "feed_given_kg": "kg/day",
                "temperature_c": "degC",
                "dissolved_oxygen_mg_l": "mg/L",
                "ammonia_mg_l": "mg/L",
                "salinity_ppt": "ppt",
                "initial_stocking": "animals",
                "protein_content_pct": "percent",
                "harvest_biomass_kg": "kg",
                "revenue_idr": "IDR",
                "cost_total_idr": "IDR",
            },
            "measurement_methods": {
                "abw": "not_recorded",
                "survival_rate": "not_recorded",
                "water_quality": "not_recorded",
            },
            "missing_value_rule": "null means unavailable; zero remains a measured zero",
            "correction_history": "not_recorded",
        },
        provenance={
            "result_data_last_updated": result_doc.last_updated if result_doc else None,
            "harvest_last_updated": harvest_doc.last_updated if harvest_doc else None,
            "cost_last_updated": cost_doc.last_updated if cost_doc else None,
        },
    )


def validate_completed_cycle(dataset: CompletedCycleDataset) -> QualityReport:
    """Check calculation integrity without imposing uncalibrated thresholds."""
    issues = []
    rows = dataset.daily_observations
    docs = [row.doc for row in rows]
    if not rows:
        issues.append(
            QualityIssue(
                severity="critical",
                code="no_daily_data",
                message="No historical daily observations",
            )
        )
    if docs != sorted(set(docs)):
        issues.append(
            QualityIssue(
                severity="critical",
                code="invalid_doc_sequence",
                message="DOC values are duplicated or not increasing",
            )
        )
    if docs and docs != list(range(docs[0], docs[-1] + 1)):
        issues.append(
            QualityIssue(
                severity="warning",
                code="doc_gaps",
                message="Historical DOC sequence contains gaps",
            )
        )

    previous_survival = None
    for row in rows:
        for field in ("abw_g", "population", "biomass_kg", "feed_given_kg"):
            value = getattr(row, field)
            if value is not None and value < 0:
                issues.append(
                    QualityIssue(
                        severity="critical",
                        code=f"negative_{field}",
                        message=f"{field} is negative",
                        doc=row.doc,
                    )
                )
        if row.survival_rate is not None:
            if row.survival_rate < 0 or row.survival_rate > 100:
                issues.append(
                    QualityIssue(
                        severity="critical",
                        code="survival_out_of_range",
                        message="Survival rate is outside 0..100",
                        doc=row.doc,
                    )
                )
            if previous_survival is not None and row.survival_rate > previous_survival:
                issues.append(
                    QualityIssue(
                        severity="warning",
                        code="survival_increase",
                        message="Survival rate increased and needs measurement review",
                        doc=row.doc,
                    )
                )
            previous_survival = row.survival_rate

    if not dataset.harvest_events or dataset.harvest_events[-1].harvest_type != "final":
        issues.append(
            QualityIssue(
                severity="critical",
                code="missing_final_harvest",
                message="No final harvest is recorded",
            )
        )
    if not dataset.cost_records:
        issues.append(
            QualityIssue(
                severity="warning",
                code="missing_costs",
                message="No cycle-scoped cost records",
            )
        )
    if not any(row.initial_stocking is not None for row in rows):
        issues.append(
            QualityIssue(
                severity="warning",
                code="missing_initial_stocking",
                message="Initial stocking is not recorded in historical observations",
            )
        )
    measurement_methods = dataset.measurement_metadata.get(
        "measurement_methods", {}
    )
    if not measurement_methods or any(
        value == "not_recorded" for value in measurement_methods.values()
    ):
        issues.append(
            QualityIssue(
                severity="warning",
                code="missing_measurement_methods",
                message="One or more measurement methods are not documented",
            )
        )
    if any(event.revenue_idr is None for event in dataset.harvest_events):
        issues.append(
            QualityIssue(
                severity="warning",
                code="missing_harvest_revenue",
                message="One or more harvests have no realized revenue",
            )
        )

    penalties = {"critical": 25, "error": 10, "warning": 2}
    score = max(0, 100 - sum(penalties[issue.severity] for issue in issues))
    eligible = bool(rows) and not any(issue.severity == "critical" for issue in issues)
    return QualityReport(
        cycle_id=str(dataset.cycle["cycle_id"]),
        score=score,
        eligible_for_backtest=eligible,
        issues=issues,
    )
