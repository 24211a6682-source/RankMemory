"""Validated observation records. External inputs cannot self-certify evidence."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StringConstraints,
    field_validator, model_validator,
)

from services.identity import canonical_domain, observation_time, require_site_url

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Metrics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False, strict=True)

    seo_score: float | None = Field(default=None, ge=0, le=100)
    average_search_position: float | None = Field(default=None, ge=1)
    organic_clicks: int | None = Field(default=None, ge=0)
    citation_rate: float | None = Field(default=None, ge=0, le=1)


class OptimizationOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")

    experiment_id: Text
    domain: Text
    affected_url: str
    issue_id: Text
    strategy: Text
    previous_value: str | None = None
    updated_value: str | None = None
    implemented_at: AwareDatetime
    evaluated_at: AwareDatetime
    metrics_before: Metrics
    metrics_after: Metrics
    outcome: Literal["positive", "negative", "neutral", "inconclusive"]
    evidence: Text
    source: Text
    data_mode: Literal["live", "synthetic"]
    measurement_verified: StrictBool = False
    causality_verified: StrictBool = False

    @field_validator("implemented_at", "evaluated_at", mode="before")
    @classmethod
    def normalize_time(cls, value: object) -> datetime:
        if isinstance(value, str):
            return observation_time(value)
        if isinstance(value, datetime) and value.utcoffset() is not None:
            try:
                return value.astimezone(UTC)
            except OverflowError as exc:
                raise ValueError("Timestamp out of range") from exc
        raise ValueError("Expected a timezone-aware timestamp")

    @model_validator(mode="after")
    def validate_outcome(self) -> "OptimizationOutcome":
        require_site_url(self.affected_url, canonical_domain(self.domain))
        if self.evaluated_at < self.implemented_at:
            raise ValueError("Evaluation cannot precede implementation")
        if self.measurement_verified or self.causality_verified:
            raise ValueError("Verification requires an independent trusted evaluator")
        if self.outcome == "inconclusive":
            return self
        before = self.metrics_before.model_dump(exclude_none=True)
        after = self.metrics_after.model_dump(exclude_none=True)
        common = before.keys() & after.keys()
        if not common:
            raise ValueError("A classified outcome needs comparable measurements")
        directions = set()
        for key in common:
            direction = (after[key] > before[key]) - (after[key] < before[key])
            if direction:
                directions.add(-direction if key == "average_search_position" else direction)
        expected = {"positive": {1}, "negative": {-1}, "neutral": set()}
        if directions != expected[self.outcome]:
            raise ValueError("Unsupported outcome direction. Use inconclusive for mixed evidence")
        return self
