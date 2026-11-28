from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

METRICS = ("abw_g", "feed_given_kg", "biomass_kg", "survival_rate", "do_mg_l", "temperature_c")
COLUMNS = ("record_id", "farm_id", "pond_id", "cycle_id", "doc", "observed_at", *METRICS)
MeasurementStatus = Literal["measured", "estimated", "interpolated", "calculated", "unknown"]
MEASUREMENT_STATUSES = ("measured", "estimated", "interpolated", "calculated", "unknown")


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sheet: str = Field(min_length=1, max_length=100)
    header_row: int = Field(default=1, ge=1, le=100)
    columns: dict[str, str]
    decimal_separator: Literal[".", ","] = "."
    scales: dict[str, float] = Field(default_factory=dict)
    timezone: str = "Asia/Jakarta"
    evidence_kind: Literal["owner_observation", "synthetic", "external_dataset"] = "owner_observation"
    acknowledge_cached_formulas: bool = False
    measurement_statuses: dict[str, MeasurementStatus] = Field(default_factory=dict)
    status_columns: dict[str, str] = Field(default_factory=dict)
    feed_basis: Literal["unknown", "daily", "cumulative"] = "unknown"

    @model_validator(mode="after")
    def validate_columns(self):
        import math
        import re
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        if not {"cycle_id", "doc"}.issubset(self.columns):
            raise ValueError("Map cycle_id and doc (day of culture)")
        if not any(metric in self.columns for metric in METRICS):
            raise ValueError("Map at least one measurement column")
        if set(self.columns) - set(COLUMNS):
            raise ValueError("Unknown mapped field")
        all_columns = [*self.columns.values(), *self.status_columns.values()]
        if any(not re.fullmatch(r"[A-Z]{1,2}", column) for column in all_columns):
            raise ValueError("Use column letters such as A or B")
        if len(set(all_columns)) != len(all_columns):
            raise ValueError("Each source column may be mapped only once")
        if (set(self.measurement_statuses) | set(self.status_columns)) - (set(self.columns) & set(METRICS)):
            raise ValueError("Measurement statuses require a mapped measurement column")
        if set(self.scales) - set(METRICS) or any(not math.isfinite(v) or v <= 0 for v in self.scales.values()):
            raise ValueError("Unit scales must be finite positive numbers for measurement columns")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown timezone") from exc
        return self


class SnapshotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str
    name: str = Field(min_length=1, max_length=100)
    mapping: Mapping


class SheetsRequest(BaseModel):
    spreadsheet_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{10,200}$")
    sheet: str = Field(min_length=1, max_length=100)


class CycleReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: str = Field(min_length=1)
    cycle_id: str = Field(min_length=1, max_length=200)
    start_day: int | None = Field(default=None, ge=1)
    end_day: int | None = Field(default=None, ge=1)
    measured_only: bool = False

    @model_validator(mode="after")
    def validate_period(self):
        if self.start_day is not None and self.end_day is not None and self.start_day > self.end_day:
            raise ValueError("Start day must not exceed end day")
        return self


class CycleComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left_snapshot_id: str = Field(min_length=1)
    right_snapshot_id: str = Field(min_length=1)
    left_cycle_id: str = Field(min_length=1, max_length=200)
    right_cycle_id: str = Field(min_length=1, max_length=200)
    start_day: int | None = Field(default=None, ge=1)
    end_day: int | None = Field(default=None, ge=1)
    measured_only: bool = False

    @model_validator(mode="after")
    def validate_comparison(self):
        if self.start_day is not None and self.end_day is not None and self.start_day > self.end_day:
            raise ValueError("Start day must not exceed end day")
        if self.left_snapshot_id == self.right_snapshot_id and self.left_cycle_id == self.right_cycle_id:
            raise ValueError("Choose different cycles or different dataset versions")
        return self


class ForecastPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["persistence", "trailing_trend", "damped_trend"] = "trailing_trend"
    window: int = Field(default=7, ge=2, le=60)
    damping: float = Field(default=1.0, ge=0, le=1, allow_inf_nan=False)


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: str
    question: str = Field(default="Which forecast improves on persistence for these observations?", min_length=5, max_length=2000)
    target: Literal["abw_g", "feed_given_kg", "biomass_kg", "survival_rate", "do_mg_l", "temperature_c"] = "abw_g"
    horizon: int = Field(default=7, ge=1, le=30)
    measured_only: bool = False
    generations: int = Field(default=1, ge=1, le=5)
    candidates_per_generation: int = Field(default=4, ge=1, le=8)
    policy: ForecastPolicy = Field(default_factory=ForecastPolicy)
    proposer: Literal["deterministic", "anthropic"] = "deterministic"
    max_seconds: int = Field(default=60, ge=5, le=300)
    max_output_tokens: int = Field(default=1024, ge=256, le=2048)
    min_relative_gain: float = Field(default=0.02, ge=0, le=1, allow_inf_nan=False)


class ReferenceRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(pattern=r"^https?://", max_length=2000)
    note: str = Field(default="", max_length=5000)
    kind: Literal["published_finding", "hypothesis", "owner_note"] = "published_finding"


class AgentGenome(BaseModel):
    """Executable agent configuration interpreted by a fixed, protected runtime."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    portfolio: list[ForecastPolicy] = Field(default_factory=lambda: [
        ForecastPolicy(method="persistence"), ForecastPolicy(window=7),
        ForecastPolicy(method="damped_trend", window=7, damping=0.5), ForecastPolicy(window=14),
    ], min_length=4, max_length=4)
    window_step: int = Field(default=3, ge=1, le=14)
    damping_step: float = Field(default=0.25, ge=0.05, le=0.5, allow_inf_nan=False)
    proposal_style: Literal["balanced", "short_history", "long_history"] = "balanced"
    proposal_instruction: str = Field(default="Improve forecast-tool selection and your successor search using development feedback.",
                                      min_length=10, max_length=1200)


class RSIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: str
    seed_agent_id: str | None = None
    question: str = Field(default="Does a research agent improve its successors on unseen aquaculture cycles?", min_length=5, max_length=2000)
    target: Literal["abw_g", "feed_given_kg", "biomass_kg", "survival_rate", "do_mg_l", "temperature_c"] = "abw_g"
    horizon: int = Field(default=7, ge=1, le=30)
    measured_only: bool = False
    generations: int = Field(default=3, ge=1, le=5)
    candidates_per_generation: int = Field(default=3, ge=1, le=4)
    initial_agent: AgentGenome = Field(default_factory=AgentGenome)
    proposer: Literal["deterministic", "anthropic", "ollama"] = "deterministic"
    seed: int = Field(default=17, ge=0, le=2147483647)
    max_seconds: int = Field(default=120, ge=10, le=7200)
    max_output_tokens: int = Field(default=2048, ge=512, le=4096)
    max_total_tokens: int = Field(default=32000, ge=1024, le=2000000)
    min_relative_gain: float = Field(default=0.02, ge=0, le=1, allow_inf_nan=False)
    max_task_regression: float = Field(default=0.05, ge=0, le=1, allow_inf_nan=False)
    plateau_generations: int = Field(default=2, ge=1, le=5)


class CodeRSIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(default="Can agents improve their solving and successor code on synthetic research tasks?", min_length=5, max_length=2000)
    seed_agent_id: str | None = None
    initial_source: str | None = Field(default=None, max_length=16000)
    generations: int = Field(default=3, ge=1, le=5)
    candidates_per_generation: int = Field(default=2, ge=1, le=3)
    proposer: Literal["deterministic", "anthropic", "ollama"] = "deterministic"
    seed: int = Field(default=17, ge=0, le=2147483647)
    max_seconds: int = Field(default=180, ge=10, le=7200)
    max_output_tokens: int = Field(default=4096, ge=1024, le=8192)
    max_total_tokens: int = Field(default=32000, ge=1024, le=2000000)
    min_relative_gain: float = Field(default=0.02, ge=0, le=1, allow_inf_nan=False)
    max_task_regression: float = Field(default=0.05, ge=0, le=1, allow_inf_nan=False)
    plateau_generations: int = Field(default=2, ge=1, le=5)
