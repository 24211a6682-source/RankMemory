"""Outcome classification, validation and tenant-scoped Hindsight outcome recall."""
import hashlib
from contextlib import closing
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

from hindsight_client_api.exceptions import NotFoundException

from memory.memory_service import MemoryService, missing_bank
from schemas.outcome import Metrics, OptimizationOutcome
from services.intelligence import Failure
from services.memory_router import MemoryScope
from state.database import setting

Classification = Literal["improved", "degraded", "unchanged", "inconclusive"]
HindsightLabel = Literal["positive", "negative", "neutral", "inconclusive"]

_OUTCOME_MAP: dict[Classification, HindsightLabel] = {
    "improved": "positive",
    "degraded": "negative",
    "unchanged": "neutral",
    "inconclusive": "inconclusive",
}


def classify_outcome(before: Metrics, after: Metrics) -> tuple[Classification, HindsightLabel]:
    """Deterministically classify before/after metrics without fabricating missing observations."""
    b_map = before.model_dump(exclude_none=True)
    a_map = after.model_dump(exclude_none=True)
    common = b_map.keys() & a_map.keys()
    if not common:
        return "inconclusive", "inconclusive"
    directions = set()
    for key in common:
        delta = (a_map[key] > b_map[key]) - (a_map[key] < b_map[key])
        if delta:
            directions.add(-delta if key == "average_search_position" else delta)
    if directions == {1}:
        return "improved", "positive"
    if directions == {-1}:
        return "degraded", "negative"
    if not directions:
        return "unchanged", "neutral"
    return "inconclusive", "inconclusive"


def outcome_document_id(domain: str, experiment_id: str) -> str:
    return hashlib.sha256(f"{domain}|{experiment_id}".encode()).hexdigest()


def build_optimization_outcome(
    *,
    experiment_id: str,
    domain: str,
    affected_url: str,
    issue_id: str,
    strategy: str,
    previous_value: str | None,
    updated_value: str | None,
    implemented_at: datetime,
    evaluated_at: datetime,
    metrics_before: Metrics,
    metrics_after: Metrics,
    evidence: str,
    source: str,
) -> tuple[Classification, OptimizationOutcome]:
    classification, hindsight_label = classify_outcome(metrics_before, metrics_after)
    record = OptimizationOutcome(
        experiment_id=experiment_id,
        domain=domain,
        affected_url=affected_url,
        issue_id=issue_id,
        strategy=strategy,
        previous_value=previous_value,
        updated_value=updated_value,
        implemented_at=implemented_at.astimezone(UTC) if implemented_at.tzinfo else implemented_at.replace(tzinfo=UTC),
        evaluated_at=evaluated_at.astimezone(UTC) if evaluated_at.tzinfo else evaluated_at.replace(tzinfo=UTC),
        metrics_before=metrics_before,
        metrics_after=metrics_after,
        outcome=hindsight_label,
        evidence=evidence,
        source=source,
        data_mode="synthetic",
        measurement_verified=False,
        causality_verified=False,
    )
    return classification, record


def recall_site_outcomes(
    scope: MemoryScope,
    candidates: list[OptimizationOutcome],
    *,
    memory_factory=None,
) -> list[OptimizationOutcome]:
    """Recall and provenance-verify retained outcomes for one tenant site test bank."""
    if not scope.test_mode or not scope.workspace_id or not scope.website_id or not scope.bank_id.startswith("rm-v2-test-"):
        raise PermissionError("Tenant test scope required")
    if memory_factory is None:
        if urlsplit(setting("HINDSIGHT_BASE_URL")).scheme != "https":
            raise Failure(503, "recall_unavailable")
        service = MemoryService(scope)
    else:
        service = memory_factory(scope)
    try:
        with closing(service):
            try:
                recall = service.recall_structured(
                    scope.bank_id,
                    f"{scope.domain} optimization experiment outcomes and audit findings",
                )
            except NotFoundException as exc:
                if not missing_bank(exc, scope.bank_id):
                    raise
                return []
    except Failure:
        raise
    except Exception:
        raise Failure(503, "recall_unavailable") from None

    if recall.bank_id != scope.bank_id:
        raise PermissionError("Unexpected Hindsight bank")

    facts = (*recall.results, *recall.source_facts.values())
    matched: list[OptimizationOutcome] = []
    for row in candidates:
        doc = outcome_document_id(scope.domain, row.experiment_id)
        expected = {
            "domain": scope.domain,
            "environment": "test",
            "data_mode": "synthetic",
            "memory_type": "optimization_outcome",
            "experiment_id": row.experiment_id,
        }
        if row.domain == scope.domain and row.data_mode == "synthetic" and any(
            f.document_id == doc and expected.items() <= (f.metadata or {}).items()
            for f in facts
        ):
            matched.append(row)
    return matched
