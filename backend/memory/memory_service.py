"""One service instance per authorized website and environment."""

import hashlib
import json
from datetime import datetime
from typing import Any, cast

from hindsight_client import Hindsight, RetainResponse

from memory.client import get_hindsight_client
from schemas.experience import MemoryFact, MemoryRecall
from schemas.outcome import OptimizationOutcome
from services.analysis_validator import validate_analysis
from services.identity import canonical_domain, observation_time
from services.memory_router import DataMode, MemoryScope

_ISSUE_FIELDS = (
    "issue_id", "affected_url", "category", "severity", "title", "extracted_value", "evidence", "source",
)


def missing_bank(error, bank_id: str) -> bool:
    """Only the provider's scoped missing-bank response represents empty history."""
    if error.status != 404:
        return False
    try:
        return json.loads(error.body) == {"detail": f"Bank '{bank_id}' not found"}
    except (TypeError, ValueError):
        return False


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class MemoryService:
    def __init__(self, scope: MemoryScope | None = None, *, client: Hindsight | None = None,
                 allow_live_writes: bool = False) -> None:
        if scope is not None and scope.legacy_domain is not None and allow_live_writes:
            raise ValueError("Legacy aliases are read-only")
        if type(allow_live_writes) is not bool or (
            allow_live_writes and (scope is None or scope.test_mode)
        ):
            raise ValueError("Live writes require an explicit live site scope")
        self._scope = scope
        self._allow_live_writes = allow_live_writes
        self._client = client if client is not None else get_hindsight_client()

    @staticmethod
    def get_bank_id(domain: str, synthetic: bool = False) -> str:
        return MemoryScope(domain, synthetic).bank_id

    def _authorized(self, bank_id: str, *, write: bool = False) -> MemoryScope:
        scope = self._scope
        if scope is None or bank_id != scope.bank_id:
            raise PermissionError("Bank outside the active website scope")
        if write and scope.legacy_domain is not None:
            raise PermissionError("Legacy aliases are read-only")
        if write and not scope.test_mode and not self._allow_live_writes:
            raise PermissionError("Live writes disabled")
        return scope

    def create_bank(self, domain: str, synthetic: bool = False) -> str:
        requested = MemoryScope(domain, synthetic)
        if self._scope is not None and self._scope.workspace_id is not None:
            requested = MemoryScope(domain, synthetic, workspace_id=self._scope.workspace_id,
                                    website_id=self._scope.website_id)
        if self._scope is None and requested.test_mode:
            # Compatibility for local scripts. Production callers bind a scope up front.
            self._scope = requested
        scope = self._authorized(requested.bank_id, write=True)
        if requested != scope:
            raise PermissionError("Website mismatch")
        profile = self._client.create_bank(bank_id=scope.bank_id, name=f"RankMemory - {scope.domain}")
        if profile.bank_id != scope.bank_id:
            raise RuntimeError("Hindsight returned an unexpected bank")
        return scope.bank_id

    def delete_test_bank(self) -> bool:
        """Delete only the scoped test bank when removing a website. Never deletes live banks."""
        scope = self._scope
        if (
            scope is None
            or not scope.test_mode
            or scope.legacy_domain is not None
            or not scope.bank_id.startswith("rm-v2-test-")
        ):
            raise PermissionError("Test bank scope required for cleanup")
        from hindsight_client_api.exceptions import NotFoundException

        try:
            self._client.delete_bank(bank_id=scope.bank_id)
            return True
        except NotFoundException as exc:
            if missing_bank(exc, scope.bank_id):
                return True
            raise

    def _route(self, domain: str, mode: DataMode, test_mode: bool | None) -> str:
        if test_mode is None:
            test_mode = self._scope.test_mode if self._scope else True
        requested = MemoryScope.route(domain, mode, test_mode)
        return self.create_bank(requested.domain, requested.test_mode)

    def _store(self, bank_id: str, content: str, document_id: str, metadata: dict[str, str],
               tags: list[str], timestamp: datetime | None = None) -> RetainResponse:
        self._authorized(bank_id, write=True)
        receipt = self._client.retain(
            bank_id=bank_id, content=content, document_id=document_id, timestamp=timestamp,
            metadata=metadata, tags=tags, retain_async=False,
        )
        if receipt.success is not True or receipt.bank_id != bank_id or receipt.var_async:
            raise RuntimeError("Hindsight did not confirm synchronous retention for this site")
        return receipt

    def retain(self, bank_id: str, content: str, document_id: str) -> RetainResponse:
        """Compatibility for unstructured test notes. Never accepted as live evidence."""
        scope = self._authorized(bank_id, write=True)
        if not scope.test_mode:
            raise PermissionError("Live memory requires a validated audit or outcome")
        if not content.strip() or not document_id.strip():
            raise ValueError("Missing note or document identity")
        return self._store(
            bank_id=bank_id, content=content, document_id=document_id,
            tags=["test_note"], metadata={"domain": scope.domain, "environment": "test",
                                         "memory_type": "test_note", "data_mode": "synthetic"},
        )

    def _retain(self, bank_id: str, record: dict[str, Any], document_id: str,
                timestamp: datetime) -> None:
        scope = self._authorized(bank_id, write=True)
        scope.authorize(record["domain"], record["data_mode"])
        identity = "analysis_id" if "analysis_id" in record else "experiment_id"
        metadata = {
            "domain": scope.domain, "data_mode": record["data_mode"],
            "memory_type": record["memory_type"], identity: record[identity],
            "environment": "test" if scope.test_mode else "live",
        }
        self._store(
            bank_id=bank_id, content=json.dumps(record, allow_nan=False),
            document_id=document_id, timestamp=timestamp, metadata=metadata,
            tags=[record["memory_type"], record["data_mode"]],
        )

    def _fact(self, bank_id: str, result: object) -> MemoryFact:
        scope = self._authorized(bank_id)
        fact = MemoryFact.model_validate(result)
        meta = fact.metadata or {}
        if "domain" in meta and canonical_domain(meta["domain"]) != scope.domain:
            raise PermissionError("Retrieved provenance conflicts with site")
        if "data_mode" in meta:
            scope.authorize(scope.domain, cast(DataMode, meta["data_mode"]))
        if not scope.test_mode and {"synthetic", "hybrid"}.intersection(fact.tags or []):
            raise PermissionError("Non-live tags in live recall")
        environment = "test" if scope.test_mode else "live"
        if meta.get("environment", environment) != environment:
            raise PermissionError("Retrieved provenance conflicts with environment")
        return fact

    def recall_structured(self, bank_id: str, query: str) -> MemoryRecall:
        self._authorized(bank_id)
        response = self._client.recall(bank_id=bank_id, query=query, include_source_facts=True)
        return MemoryRecall(
            bank_id=bank_id,
            results=tuple(self._fact(bank_id, item) for item in response.results),
            source_facts={key: self._fact(bank_id, fact)
                          for key, fact in (response.source_facts or {}).items()},
            source_facts_truncated=response.source_facts_truncated,
        )

    def recall(self, bank_id: str, query: str) -> list[str]:
        return [fact.text for fact in self.recall_structured(bank_id, query).results]

    def reflect(self, bank_id: str, query: str) -> str:
        self._authorized(bank_id)
        return self._client.reflect(bank_id=bank_id, query=query).text

    def retain_audit(self, analysis: dict[str, Any], test_mode: bool | None = None) -> str:
        check = validate_analysis(analysis)
        domain = analysis["domain"]
        timestamp = observation_time(analysis["analyzed_at"])
        bank_id = self._route(check.domain, analysis["data_mode"], test_mode)
        scope = self._authorized(bank_id)
        base = {
            "analysis_id": analysis["analysis_id"], "domain": domain,
            "observed_at": analysis["analyzed_at"], "data_mode": analysis["data_mode"],
            "test_mode": scope.test_mode, "optimization_applied": False,
            "outcome_verified": False, "validation_warnings": check.warnings,
            "sources": [{k: s[k] for k in ("module", "provider", "origin", "status")}
                        for s in analysis["data_sources"]],
        }
        issues = analysis["on_page_seo"]["issues"]
        for issue in issues:
            record = {**base, "memory_type": "audit_observation",
                      "issue": {key: issue[key] for key in _ISSUE_FIELDS}}
            key = f"{analysis['analysis_id']}|{issue['issue_id']}|{issue['affected_url']}"
            self._retain(bank_id, record, _digest(key), timestamp)
        if not issues:
            summary = {**base, "memory_type": "audit_summary", "reported_issue_count": 0}
            self._retain(bank_id, summary, _digest(f"audit|{analysis['analysis_id']}"), timestamp)
        return bank_id

    def retain_outcome(self, outcome: OptimizationOutcome, test_mode: bool | None = None) -> str:
        # Revalidate even records made through model_copy or model_construct.
        validated = OptimizationOutcome.model_validate(outcome.model_dump(mode="json"))
        record = validated.model_dump(mode="json")
        bank_id = self._route(validated.domain, validated.data_mode, test_mode)
        record["memory_type"] = "optimization_outcome"
        record["test_mode"] = self._authorized(bank_id).test_mode
        key = f"{validated.domain}|{validated.experiment_id}"
        self._retain(bank_id, record, _digest(key), validated.evaluated_at)
        return bank_id

    def close(self) -> None:
        self._client.close()
