"""Transactional outcome measurement storage and durable Hindsight outbox processing."""
from contextlib import closing
from datetime import UTC, datetime, timedelta
import json
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select

from memory.memory_service import MemoryService
from schemas.outcome import Metrics, OptimizationOutcome
from services.intelligence import Failure
from services.outcomes import build_optimization_outcome, outcome_document_id
from state.database import setting
from state.models import (
    Execution, Experiment, Measurement, Outcome, OutcomeOutbox, Recommendation, Website,
)
from state.service import Application, MANAGE, READ, utc


def _error_category(exc: Exception) -> str:
    name = type(exc).__name__.lower()
    if isinstance(exc, TimeoutError) or "timeout" in name:
        return "timeout"
    if isinstance(exc, (ValueError, ValidationError, PermissionError)):
        return "invalid"
    if getattr(exc, "status", None) == 429:
        return "rate_limit"
    if isinstance(exc, OSError) or "connect" in name:
        return "network"
    return "provider"


def _serialize_outcome(row: Outcome, box: OutcomeOutbox | None) -> dict:
    return {
        "outcome_id": row.id,
        "experiment_id": row.experiment_id,
        "execution_id": row.execution_id,
        "actor_id": row.actor_id,
        "classification": row.classification,
        "hindsight_outcome": row.hindsight_outcome,
        "implemented_at": utc(row.implemented_at),
        "evaluated_at": utc(row.evaluated_at),
        "metrics_before": row.metrics_before,
        "metrics_after": row.metrics_after,
        "evidence": row.evidence,
        "source": row.source,
        "data_mode": row.data_mode,
        "measurement_verified": row.measurement_verified,
        "causality_verified": row.causality_verified,
        "document_id": row.document_id,
        "created_at": utc(row.created_at),
        "outbox": None if not box else {
            "outbox_id": box.id,
            "status": box.status,
            "attempts": box.attempts,
            "available_at": utc(box.available_at),
            "error_code": box.error_code,
            "receipt": box.receipt,
        },
    }


def _to_schema(website: Website, rec: Recommendation, row: Outcome) -> OptimizationOutcome:
    proposal = rec.proposal or {}
    change = proposal.get("change") or {}
    return OptimizationOutcome(
        experiment_id=str(row.experiment_id),
        domain=website.domain,
        affected_url=proposal["affected_url"],
        issue_id=proposal["issue_id"],
        strategy=proposal.get("advice") or change.get("operation") or "isolated_test",
        previous_value=json.dumps(change.get("before"), sort_keys=True) if change.get("before") is not None else None,
        updated_value=json.dumps(change.get("after"), sort_keys=True) if change.get("after") is not None else None,
        implemented_at=utc(row.implemented_at),
        evaluated_at=utc(row.evaluated_at),
        metrics_before=Metrics.model_validate(row.metrics_before),
        metrics_after=Metrics.model_validate(row.metrics_after),
        outcome=row.hindsight_outcome,
        evidence=row.evidence,
        source=row.source,
        data_mode=row.data_mode,
        measurement_verified=False,
        causality_verified=False,
    )


def record_outcome(
    app: Application,
    workspace: UUID,
    site: UUID,
    execution_id: UUID,
    *,
    metrics_before: Metrics,
    metrics_after: Metrics,
    evidence: str,
    source: str,
    evaluated_at: datetime | None = None,
) -> dict:
    now = datetime.now(UTC)
    eval_time = utc(evaluated_at) if evaluated_at else now
    with app._scope(workspace, MANAGE) as repo:
        website = repo.site(site)
        execution = repo.db.scalar(
            select(Execution).filter_by(workspace_id=workspace, website_id=site, id=execution_id)
        )
        if not execution:
            raise Failure(404, "execution_not_found")
        if execution.status not in ("applied", "rolled_back"):
            raise Failure(409, "execution_not_measurable")
        if repo.db.scalar(select(Outcome.id).filter_by(
            workspace_id=workspace, website_id=site, experiment_id=execution.experiment_id
        )):
            raise Failure(409, "outcome_already_recorded")
        experiment = repo.db.scalar(
            select(Experiment).filter_by(
                workspace_id=workspace, website_id=site, id=execution.experiment_id
            ).with_for_update()
        )
        rec = repo.db.scalar(
            select(Recommendation).filter_by(
                workspace_id=workspace, website_id=site, id=execution.recommendation_id
            )
        )
        if not experiment or not rec or "affected_url" not in (rec.proposal or {}):
            raise Failure(409, "execution_lineage_invalid")

        implemented_at = utc(execution.created_at)
        if eval_time < implemented_at:
            raise Failure(422, "evaluation_precedes_execution")

        proposal = rec.proposal
        change = proposal.get("change") or {}
        try:
            classification, validated = build_optimization_outcome(
                experiment_id=str(experiment.id),
                domain=website.domain,
                affected_url=proposal["affected_url"],
                issue_id=proposal["issue_id"],
                strategy=proposal.get("advice") or change.get("operation") or "isolated_test",
                previous_value=json.dumps(change.get("before"), sort_keys=True) if change.get("before") is not None else None,
                updated_value=json.dumps(change.get("after"), sort_keys=True) if change.get("after") is not None else None,
                implemented_at=implemented_at,
                evaluated_at=eval_time,
                metrics_before=metrics_before,
                metrics_after=metrics_after,
                evidence=evidence,
                source=source,
            )
        except ValidationError:
            raise Failure(422, "invalid_outcome") from None

        # Persist individual before/after Metric rows matching DB constraint enum.
        b_dump = metrics_before.model_dump()
        a_dump = metrics_after.model_dump()
        for metric in ("average_search_position", "organic_clicks", "citation_rate"):
            for moment, vals in ((implemented_at, b_dump), (eval_time, a_dump)):
                val = vals[metric]
                repo.db.add(Measurement(
                    workspace_id=workspace,
                    website_id=site,
                    experiment_id=experiment.id,
                    metric=metric,
                    value=None if val is None else float(val),
                    source=validated.source,
                    origin="unavailable" if val is None else "synthetic",
                    verified=False,
                    observed_at=moment,
                ))

        doc_id = outcome_document_id(website.domain, validated.experiment_id)
        row = Outcome(
            workspace_id=workspace,
            website_id=site,
            experiment_id=experiment.id,
            execution_id=execution.id,
            actor_id=app.actor,
            classification=classification,
            hindsight_outcome=validated.outcome,
            implemented_at=implemented_at,
            evaluated_at=eval_time,
            metrics_before=metrics_before.model_dump(),
            metrics_after=metrics_after.model_dump(),
            evidence=validated.evidence,
            source=validated.source,
            data_mode="synthetic",
            measurement_verified=False,
            causality_verified=False,
            document_id=doc_id,
        )
        repo.db.add(row)
        repo.db.flush()

        box = OutcomeOutbox(
            workspace_id=workspace,
            website_id=site,
            environment="test",
            outcome_id=row.id,
            idempotency_key=f"outcome-{row.id}",
            status="pending",
            attempts=0,
            available_at=now,
        )
        repo.db.add(box)
        if experiment.status == "applied":
            experiment.status = "evaluated"
        repo.db.flush()
        repo.log("outcome.recorded", row.id)
        return _serialize_outcome(row, box)


def list_outcomes(app: Application, workspace: UUID, site: UUID) -> list[dict]:
    with app._scope(workspace, READ) as repo:
        repo.site(site)
        rows = list(repo.db.scalars(
            select(Outcome).filter_by(workspace_id=workspace, website_id=site)
            .order_by(Outcome.evaluated_at.desc(), Outcome.id.desc()).limit(50)
        ))
        if not rows:
            return []
        boxes = {
            box.outcome_id: box
            for box in repo.db.scalars(
                select(OutcomeOutbox).where(
                    OutcomeOutbox.workspace_id == workspace,
                    OutcomeOutbox.website_id == site,
                    OutcomeOutbox.outcome_id.in_([r.id for r in rows]),
                )
            )
        }
        return [_serialize_outcome(r, boxes.get(r.id)) for r in rows]


def stored_optimization_outcomes(app: Application, workspace: UUID, site: UUID) -> list[OptimizationOutcome]:
    with app._scope(workspace, READ) as repo:
        website = repo.site(site)
        rows = list(repo.db.scalars(
            select(Outcome).filter_by(workspace_id=workspace, website_id=site)
            .order_by(Outcome.evaluated_at.desc()).limit(50)
        ))
        if not rows:
            return []
        exps = {
            e.id: e
            for e in repo.db.scalars(
                select(Experiment).where(
                    Experiment.workspace_id == workspace,
                    Experiment.website_id == site,
                    Experiment.id.in_([r.experiment_id for r in rows]),
                )
            )
        }
        recs = {
            rec.id: rec
            for rec in repo.db.scalars(
                select(Recommendation).where(
                    Recommendation.workspace_id == workspace,
                    Recommendation.website_id == site,
                    Recommendation.id.in_([e.recommendation_id for e in exps.values()]),
                )
            )
        }
        result = []
        for row in rows:
            exp = exps.get(row.experiment_id)
            rec = recs.get(exp.recommendation_id) if exp else None
            if rec:
                result.append(_to_schema(website, rec, row))
        return result


def sync_outcome_outbox(
    app: Application,
    workspace: UUID,
    site: UUID,
    *,
    now: datetime | None = None,
    memory_factory=None,
) -> dict:
    """Claim one due OutcomeOutbox item, retain to Hindsight outside DB lock, then finish."""
    ts = utc(now) if now else datetime.now(UTC)
    lease_id = uuid4()
    with app._scope(workspace, MANAGE) as repo:
        website = repo.site(site)
        box = repo.db.scalar(
            select(OutcomeOutbox).where(
                OutcomeOutbox.workspace_id == workspace,
                OutcomeOutbox.website_id == site,
                OutcomeOutbox.status.in_(("pending", "leased", "retry")),
                OutcomeOutbox.available_at <= ts,
            ).order_by(OutcomeOutbox.available_at, OutcomeOutbox.id)
            .limit(1).with_for_update(skip_locked=True)
        )
        if not box:
            return {"processed": 0, "status": "idle"}
        box.status = "leased"
        box.attempts += 1
        box.lease = lease_id
        box.available_at = ts + timedelta(minutes=5)
        outcome_row = repo.db.scalar(
            select(Outcome).filter_by(workspace_id=workspace, website_id=site, id=box.outcome_id)
        )
        exp = repo.db.scalar(
            select(Experiment).filter_by(workspace_id=workspace, website_id=site, id=outcome_row.experiment_id)
        ) if outcome_row else None
        rec = repo.db.scalar(
            select(Recommendation).filter_by(workspace_id=workspace, website_id=site, id=exp.recommendation_id)
        ) if exp else None
        if not outcome_row or not exp or not rec:
            raise Failure(409, "outcome_lineage_invalid")
        payload = _to_schema(website, rec, outcome_row)
        box_id, outcome_id, doc_id = box.id, outcome_row.id, outcome_row.document_id
        repo.db.flush()

    error: str | None = None
    receipt: dict | None = None
    try:
        scope = app.memory_scope(workspace, site, test=True)
        if memory_factory is None:
            if urlsplit(setting("HINDSIGHT_BASE_URL")).scheme != "https":
                raise RuntimeError("Invalid Hindsight URL")
            service = MemoryService(scope)
        else:
            service = memory_factory(scope)
        with closing(service):
            bank_id = service.retain_outcome(payload, test_mode=True)
        receipt = {
            "bank_id": bank_id,
            "document_id": doc_id,
            "retained_at": datetime.now(UTC).isoformat(),
            "environment": "test",
        }
    except Exception as exc:
        error = _error_category(exc)

    finish_ts = utc(now) if now else datetime.now(UTC)
    with app._scope(workspace, MANAGE) as repo:
        repo.site(site)
        box = repo.db.scalar(
            select(OutcomeOutbox).filter_by(
                workspace_id=workspace, website_id=site, id=box_id, status="leased", lease=lease_id
            ).with_for_update()
        )
        if not box or utc(box.available_at) <= finish_ts:
            raise PermissionError("Expired or stale outbox lease")
        box.lease = None
        box.error_code = error
        if error is None:
            box.status = "sent"
            box.receipt = receipt
            repo.log("outcome.retained", outcome_id)
        elif box.attempts >= 5 or error == "invalid":
            box.status = "dead"
            repo.log("outcome.retention_dead", outcome_id)
        else:
            box.status = "retry"
            box.available_at = finish_ts + timedelta(seconds=2 ** box.attempts)
            repo.log("outcome.retention_retry", outcome_id)
        repo.db.flush()
        outcome_row = repo.db.scalar(
            select(Outcome).filter_by(workspace_id=workspace, website_id=site, id=outcome_id)
        )
        return {"processed": 1, "outcome": _serialize_outcome(outcome_row, box)}
