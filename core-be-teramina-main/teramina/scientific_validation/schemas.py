"""Versioned contracts for completed-cycle validation exports."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DailyObservation(BaseModel):
    model_config = ConfigDict(extra="allow")

    doc: int
    date: Any | None = None
    abw_g: float | None = None
    survival_rate: float | None = None
    population: float | None = None
    biomass_kg: float | None = None
    feed_given_kg: float | None = None
    temperature_c: float | None = None
    dissolved_oxygen_mg_l: float | None = None
    ammonia_mg_l: float | None = None
    salinity_ppt: float | None = None
    ph: float | None = None
    turbidity: float | None = None
    initial_stocking: float | None = None
    fcr: float | None = None
    protein_content_pct: float | None = None


class HarvestEvent(BaseModel):
    harvest_type: str
    doc: int
    biomass_kg: float
    revenue_idr: float | None = None


class CostRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    date: Any | None = None
    category: str = "other"
    description: str = ""
    total_idr: float = 0


class CompletedCycleDataset(BaseModel):
    schema_version: str = "completed-cycle-v2"
    exported_at: datetime = Field(default_factory=datetime.now)
    cycle: dict[str, Any]
    daily_observations: list[DailyObservation]
    harvest_events: list[HarvestEvent]
    cost_records: list[CostRecord]
    measurement_metadata: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)
    interventions: list[dict[str, Any]] = Field(default_factory=list)


class QualityIssue(BaseModel):
    severity: str
    code: str
    message: str
    doc: int | None = None


class QualityReport(BaseModel):
    cycle_id: str
    score: int
    eligible_for_backtest: bool
    issues: list[QualityIssue]
