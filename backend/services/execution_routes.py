"""Authenticated Phase 9 routes for plans, immutable approvals, authority and controlled execution."""
import asyncio
from datetime import datetime
import os
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from schemas.outcome import Metrics
from services import grounded, preview
from services.intelligence import Failure
from services.outcomes import recall_site_outcomes
from state import execution_store as store
from state import outcome_store
from state.dependencies import application
from state.service import Application

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/websites/{website_id}")


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class AuthorityInput(StrictInput):
    status: Literal["authorized", "revoked"]
    proof_ref: str | None = Field(default=None, max_length=200)
    ttl_hours: int = Field(default=24, ge=1, le=72)


class DecisionInput(StrictInput):
    decision: Literal["approved", "rejected"]
    change_hash: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(default="", max_length=500)


class ExecuteInput(StrictInput):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_:-]+$")


class RollbackInput(StrictInput):
    reason: str = Field(default="", max_length=300)


class OutcomeInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    metrics_before: Metrics
    metrics_after: Metrics
    evidence: str = Field(min_length=1, max_length=1000)
    source: str = Field(min_length=1, max_length=200)
    evaluated_at: datetime | None = None


@router.get("/authority")
def get_authority(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    return store.authority_status(client, workspace_id, website_id)


@router.post("/authority")
def update_authority(
    workspace_id: UUID,
    website_id: UUID,
    body: AuthorityInput,
    client: Application = Depends(application),
):
    return store.set_authority(
        client, workspace_id, website_id,
        status=body.status, proof_ref=body.proof_ref, ttl_hours=body.ttl_hours,
    )


@router.get("/plans")
def get_plans(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    return store.list_plans(client, workspace_id, website_id)


@router.post("/audits/{audit_id}/plans", status_code=201)
async def create_plan(
    workspace_id: UUID,
    website_id: UUID,
    audit_id: UUID,
    options: preview.Options = preview.Options(),
    client: Application = Depends(application),
):
    snapshot = await asyncio.to_thread(preview.load, client, workspace_id, website_id, audit_id, allow_real=True)
    mode = os.getenv("RM_PREVIEW_MODE", "mock")
    if options.history == "hindsight":
        scope = await asyncio.to_thread(client.memory_scope, workspace_id, website_id, test=True)
        candidates = await asyncio.to_thread(outcome_store.stored_optimization_outcomes, client, workspace_id, website_id)
        recalled = await asyncio.to_thread(recall_site_outcomes, scope, candidates)
        plan = preview.generate(snapshot, audit_id, "hindsight", recalled)
    elif snapshot["adapter"] == "real":
        if options.history != "none":
            raise Failure(409, "real_audit_requires_groq_without_history")
        if mode == "groq":
            plan = await grounded.infer(snapshot, audit_id, "none", [])
        elif mode == "mock":
            plan = preview.generate(snapshot, audit_id, "none")
        else:
            raise Failure(503, "preview_configuration")
    elif mode == "groq":
        scope = await asyncio.to_thread(client.memory_scope, workspace_id, website_id, test=True)
        plan = await grounded.run(snapshot, audit_id, scope, options.history)
    elif mode == "mock":
        records = preview.history_for(snapshot["report"]) if options.history != "none" else ()
        plan = preview.generate(snapshot, audit_id, options.history, records)
    else:
        raise Failure(503, "preview_configuration")
    return await asyncio.to_thread(store.save_plan, client, workspace_id, website_id, audit_id, plan, snapshot["report"])


@router.post("/recommendations/{recommendation_id}/decisions", status_code=201)
def decide(
    workspace_id: UUID,
    website_id: UUID,
    recommendation_id: UUID,
    body: DecisionInput,
    client: Application = Depends(application),
):
    return store.decide_recommendation(
        client, workspace_id, website_id, recommendation_id,
        decision=body.decision, change_hash=body.change_hash, reason=body.reason,
    )


@router.post("/approvals/{approval_id}/executions")
def execute(
    workspace_id: UUID,
    website_id: UUID,
    approval_id: UUID,
    body: ExecuteInput,
    client: Application = Depends(application),
):
    return store.execute_approval(
        client, workspace_id, website_id, approval_id, idempotency_key=body.idempotency_key
    )


@router.post("/executions/{execution_id}/rollback")
def rollback(
    workspace_id: UUID,
    website_id: UUID,
    execution_id: UUID,
    body: RollbackInput = RollbackInput(),
    client: Application = Depends(application),
):
    return store.rollback_execution(client, workspace_id, website_id, execution_id, reason=body.reason)


@router.get("/executions")
def executions(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    return store.execution_history(client, workspace_id, website_id)


@router.post("/executions/{execution_id}/outcomes", status_code=201)
def record_outcome(
    workspace_id: UUID,
    website_id: UUID,
    execution_id: UUID,
    body: OutcomeInput,
    client: Application = Depends(application),
):
    return outcome_store.record_outcome(
        client,
        workspace_id,
        website_id,
        execution_id,
        metrics_before=body.metrics_before,
        metrics_after=body.metrics_after,
        evidence=body.evidence,
        source=body.source,
        evaluated_at=body.evaluated_at,
    )


@router.get("/outcomes")
def outcomes(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    return outcome_store.list_outcomes(client, workspace_id, website_id)


@router.post("/outcomes/sync")
async def sync_outcomes(workspace_id: UUID, website_id: UUID, client: Application = Depends(application)):
    processed = []
    for _ in range(10):
        res = await asyncio.to_thread(outcome_store.sync_outcome_outbox, client, workspace_id, website_id)
        if res["processed"] == 0:
            break
        processed.append(res["outcome"])
    return {"processed": len(processed), "outcomes": processed}
