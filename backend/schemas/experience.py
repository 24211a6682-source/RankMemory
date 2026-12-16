"""Preserve Hindsight provenance without promoting retrieved text to verified evidence."""

from pydantic import BaseModel, ConfigDict, Field


class MemoryFact(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True, strict=True)

    id: str
    text: str
    type: str | None = None
    document_id: str | None = None
    occurred_start: str | None = None
    occurred_end: str | None = None
    mentioned_at: str | None = None
    metadata: dict[str, str] | None = None
    tags: list[str] | None = None
    source_fact_ids: list[str] | None = None
    chunk_id: str | None = None


class MemoryRecall(BaseModel):
    model_config = ConfigDict(frozen=True)

    bank_id: str
    results: tuple[MemoryFact, ...]
    source_facts: dict[str, MemoryFact] = Field(default_factory=dict)
    source_facts_truncated: bool | None = None
