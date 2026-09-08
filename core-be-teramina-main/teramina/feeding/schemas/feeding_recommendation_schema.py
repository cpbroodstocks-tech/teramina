# pylint: disable=missing-class-docstring

from typing import Optional, List
from pydantic import BaseModel, Field


class FeedingOverrideSchema(BaseModel):
    recommendation_id: str = ""
    actual_kg: float = Field(ge=0, allow_inf_nan=False)
    override_reason: Optional[str] = ""


class FeedingScenarioSchema(BaseModel):
    doc: int = Field(ge=1)
    n_rations: int = Field(default=4, ge=1, le=10)
    abw: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    population: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    do_avg: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    nh3: float | None = Field(default=None, ge=0, allow_inf_nan=False)
