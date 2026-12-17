"""Transactional persistence for plans, immutable approvals, authority and controlled execution."""
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select

from services.execution import IsolatedTestAdapter, build_change_preview, canonical_change_hash
from services.intelligence import Failure
from state.models import (
    Activity, Analysis, Approval, Authority, Execution, Experiment, Issue, Recommendation, Workspace,
)
from state.service import ANALYZE, Application, MANAGE, READ, utc


def _authority_valid(repo, workspace: UUID, site: UUID, now: datetime) -> tuple[Authority | None, bool, UUID | None]:
    auth = repo.db.scalar(select(Authority).filter_by(workspace_id=workspace, website_id=site))
    owner = repo.db.scalar(select(Workspace.owner_id).filter_by(id=workspace))
    valid = bool(
        auth and auth.status == "authorized" and auth.granted_by == owner and auth.proof_ref
        and auth.verified_at and auth.expires_at
        and utc(auth.verified_at) <= now < utc(auth.expires_at)
    )
    return auth, valid, owner


def _require_authority(repo, workspace: UUID, site: UUID, now: datetime) -> Authority:
    auth, valid, _ = _authority_valid(repo, workspace, site, now)
    if not valid or auth is None:
        raise Failure(403, "execution_not_authorized")
    return auth


def _serialize_approval(row: Approval) -> dict:
    return {
        "approval_id": row.id,
        "recommendation_id": row.recommendation_id,
        "actor_id": row.actor_id,
        "decision": row.decision,
        "change_hash": row.change_hash,
        "reason": row.reason,
        "expires_at": utc(row.expires_at) if row.expires_at else None,
        "created_at": utc(row.created_at),
    }


def _serialize_execution(row: Execution, *, replayed: bool = False) -> dict:
    return {
        "execution_id": row.id,
        "recommendation_id": row.recommendation_id,
        "approval_id": row.approval_id,
        "experiment_id": row.experiment_id,
        "actor_id": row.actor_id,
        "idempotency_key": row.idempotency_key,
        "connector": row.connector,
        "environment": row.environment,
        "change_hash": row.change_hash,
        "status": row.status,
        "before_state": row.before_state,
        "after_state": row.after_state,
        "receipt": row.receipt,
        "rolled_back_by": row.rolled_back_by,
        "rolled_back_at": utc(row.rolled_back_at) if row.rolled_back_at else None,
        "rollback_receipt": row.rollback_receipt,
        "error_code": row.error_code,
        "created_at": utc(row.created_at),
        "replayed": replayed,
    }


def _serialize_recommendation(rec: Recommendation, approval: Approval | None, execution: Execution | None) -> dict:
    return {
        "recommendation_id": rec.id,
        "plan_id": rec.plan_id,
        "analysis_id": rec.analysis_id,
        "issue_id": rec.issue_id,
        "status": rec.status,
        "change_hash": rec.change_hash,
        "proposal": rec.proposal,
        "created_at": utc(rec.created_at),
        "approval": _serialize_approval(approval) if approval else None,
        "execution": _serialize_execution(execution) if execution else None,
    }


def authority_status(app: Application, workspace: UUID, site: UUID) -> dict:
    now = datetime.now(UTC)
    with app._scope(workspace, READ) as repo:
        repo.site(site)
        auth, valid, _ = _authority_valid(repo, workspace, site, now)
        if not auth:
            raise Failure(404, "authority_not_found")
        return {
            "status": auth.status,
            "proof_ref": auth.proof_ref,
            "verified_at": utc(auth.verified_at) if auth.verified_at else None,
            "expires_at": utc(auth.expires_at) if auth.expires_at else None,
            "granted_by": auth.granted_by,
            "can_execute": valid,
            "adapter": IsolatedTestAdapter.name,
        }


def set_authority(
    app: Application,
    workspace: UUID,
    site: UUID,
    *,
    status: Literal["authorized", "revoked"],
    proof_ref: str | None = None,
    ttl_hours: int = 24,
) -> dict:
    now = datetime.now(UTC)
    with app._scope(workspace, {"owner"}) as repo:
        repo.site(site)
        auth = repo.db.scalar(
            select(Authority).filter_by(workspace_id=workspace, website_id=site).with_for_update()
        )
        if not auth:
            raise Failure(404, "authority_not_found")
        if status == "revoked":
            auth.status = "revoked"
            repo.log("authority.revoked", site)
        else:
            ref = (proof_ref or "").strip()
            if not ref or len(ref) > 200:
                raise Failure(422, "proof_ref_required")
            if not 1 <= ttl_hours <= 72:
                raise Failure(422, "invalid_ttl_hours")
            auth.status = "authorized"
            auth.proof_ref = ref
            auth.verified_at = now
            auth.expires_at = now + timedelta(hours=ttl_hours)
            auth.granted_by = app.actor
            repo.log("authority.authorized", site)
        repo.db.flush()
        _, valid, _ = _authority_valid(repo, workspace, site, now)
        return {
            "status": auth.status,
            "proof_ref": auth.proof_ref,
            "verified_at": utc(auth.verified_at) if auth.verified_at else None,
            "expires_at": utc(auth.expires_at) if auth.expires_at else None,
            "granted_by": auth.granted_by,
            "can_execute": valid,
            "adapter": IsolatedTestAdapter.name,
        }


def save_plan(app: Application, workspace: UUID, site: UUID, audit_id: UUID, plan, report: dict) -> dict:
    with app._scope(workspace, ANALYZE) as repo:
        website = repo.site(site)
        analysis = repo.db.scalar(select(Analysis).filter_by(
            workspace_id=workspace, website_id=site, environment="test", id=audit_id
        ))
        if not analysis:
            raise Failure(404, "audit_not_found")
        issues = {
            (row.code, row.page): row
            for row in repo.db.scalars(select(Issue).filter_by(
                workspace_id=workspace, website_id=site, analysis_id=audit_id
            ))
        }
        report_issues = {(i["issue_id"], i["affected_url"]): i for i in report["on_page_seo"]["issues"]}

        # Expire prior unreviewed proposals so old plans cannot linger as actionable.
        for prior in repo.db.scalars(select(Recommendation).filter_by(
            workspace_id=workspace, website_id=site, status="proposed"
        ).with_for_update()):
            prior.status = "expired"

        items = []
        for action in plan.actions:
            key = (action.finding.id, action.finding.page)
            issue_row = issues.get(key)
            issue_dict = report_issues.get(key)
            if not issue_row or not issue_dict:
                raise Failure(409, "issue_lineage_mismatch")
            change = build_change_preview(report, issue_dict, action.advice)
            c_hash = canonical_change_hash(
                workspace, site, website.domain, audit_id, plan.digest,
                action.finding.id, action.finding.page, change,
            )
            proposal = {
                "action_id": str(action.action_id),
                "plan_id": str(plan.plan_id),
                "analysis_id": str(audit_id),
                "audit_digest": plan.digest,
                "version": plan.version,
                "model": plan.model,
                "history": plan.history,
                "issue_id": action.finding.id,
                "issue_title": issue_dict["title"],
                "affected_url": action.finding.page,
                "priority": action.priority,
                "advice": action.advice,
                "rationale": action.rationale,
                "experiments": [e.model_dump(mode="json") for e in action.experiments],
                "change": change,
            }
            rec = Recommendation(
                workspace_id=workspace,
                website_id=site,
                issue_id=issue_row.id,
                analysis_id=audit_id,
                plan_id=plan.plan_id,
                change_hash=c_hash,
                proposal=proposal,
                status="proposed",
            )
            repo.db.add(rec)
            items.append(rec)
        repo.db.flush()
        repo.log("plan.created", plan.plan_id)
        return {
            "plan_id": plan.plan_id,
            "audit_id": audit_id,
            "digest": plan.digest,
            "model": plan.model,
            "version": plan.version,
            "history": plan.history,
            "actions": [_serialize_recommendation(rec, None, None) for rec in items],
        }


def list_plans(app: Application, workspace: UUID, site: UUID) -> list[dict]:
    with app._scope(workspace, READ) as repo:
        repo.site(site)
        recs = list(repo.db.scalars(
            select(Recommendation).filter_by(workspace_id=workspace, website_id=site)
            .order_by(Recommendation.created_at.desc(), Recommendation.id.desc()).limit(50)
        ))
        if not recs:
            return []
        rec_ids = [r.id for r in recs]
        approvals = {}
        for apr in repo.db.scalars(
            select(Approval).where(
                Approval.workspace_id == workspace, Approval.website_id == site,
                Approval.recommendation_id.in_(rec_ids),
            ).order_by(Approval.created_at.desc())
        ):
            approvals.setdefault(apr.recommendation_id, apr)
        executions = {}
        for exe in repo.db.scalars(
            select(Execution).where(
                Execution.workspace_id == workspace, Execution.website_id == site,
                Execution.recommendation_id.in_(rec_ids),
            ).order_by(Execution.created_at.desc())
        ):
            executions.setdefault(exe.recommendation_id, exe)
        return [
            _serialize_recommendation(rec, approvals.get(rec.id), executions.get(rec.id))
            for rec in recs
        ]


def decide_recommendation(
    app: Application,
    workspace: UUID,
    site: UUID,
    rec_id: UUID,
    *,
    decision: Literal["approved", "rejected"],
    change_hash: str,
    reason: str = "",
) -> dict:
    now = datetime.now(UTC)
    with app._scope(workspace, MANAGE) as repo:
        website = repo.site(site)
        rec = repo.db.scalar(
            select(Recommendation).filter_by(workspace_id=workspace, website_id=site, id=rec_id)
            .with_for_update()
        )
        if not rec:
            raise Failure(404, "recommendation_not_found")
        if rec.status == "expired":
            raise Failure(409, "recommendation_expired")
        if rec.status != "proposed":
            raise Failure(409, "decision_already_recorded")
        proposal = rec.proposal or {}
        if not rec.analysis_id or not rec.change_hash or "change" not in proposal:
            raise Failure(409, "recommendation_not_actionable")
        expected = canonical_change_hash(
            workspace, site, website.domain, rec.analysis_id, proposal["audit_digest"],
            proposal["issue_id"], proposal["affected_url"], proposal["change"],
        )
        if rec.change_hash != expected or change_hash != expected:
            raise Failure(409, "change_hash_mismatch")

        rec.status = decision
        approval = Approval(
            workspace_id=workspace,
            website_id=site,
            recommendation_id=rec.id,
            actor_id=app.actor,
            decision=decision,
            change_hash=expected,
            reason=reason.strip()[:500],
            expires_at=(now + timedelta(hours=24)) if decision == "approved" else None,
        )
        repo.db.add(approval)
        repo.db.flush()
        repo.log(f"recommendation.{decision}", approval.id)
        return _serialize_approval(approval)


def execute_approval(
    app: Application,
    workspace: UUID,
    site: UUID,
    approval_id: UUID,
    *,
    idempotency_key: str,
) -> dict:
    now = datetime.now(UTC)
    adapter = IsolatedTestAdapter()
    with app._scope(workspace, MANAGE) as repo:
        website = repo.site(site)
        existing = repo.db.scalar(select(Execution).filter_by(
            workspace_id=workspace, website_id=site, idempotency_key=idempotency_key
        ))
        if existing:
            if existing.approval_id != approval_id:
                raise Failure(409, "idempotency_conflict")
            return _serialize_execution(existing, replayed=True)

        _require_authority(repo, workspace, site, now)
        approval = repo.db.scalar(
            select(Approval).filter_by(workspace_id=workspace, website_id=site, id=approval_id)
            .with_for_update()
        )
        if not approval:
            raise Failure(404, "approval_not_found")
        if approval.decision != "approved":
            raise Failure(409, "approval_rejected")
        if not approval.expires_at or utc(approval.expires_at) <= now:
            raise Failure(409, "approval_expired")
        if repo.db.scalar(select(Execution.id).filter_by(
            workspace_id=workspace, website_id=site, approval_id=approval.id
        )):
            raise Failure(409, "approval_already_consumed")

        rec = repo.db.scalar(
            select(Recommendation).filter_by(
                workspace_id=workspace, website_id=site, id=approval.recommendation_id
            ).with_for_update()
        )
        if not rec or rec.status != "approved" or not rec.analysis_id:
            raise Failure(409, "recommendation_not_approved")
        proposal = rec.proposal or {}
        expected = canonical_change_hash(
            workspace, site, website.domain, rec.analysis_id, proposal["audit_digest"],
            proposal["issue_id"], proposal["affected_url"], proposal["change"],
        )
        if approval.change_hash != expected or rec.change_hash != expected:
            raise Failure(409, "change_hash_mismatch")

        before_state, after_state, receipt = adapter.apply(website.domain, proposal["change"])
        experiment = Experiment(workspace_id=workspace, website_id=site, recommendation_id=rec.id, status="applied")
        repo.db.add(experiment)
        repo.db.flush()
        execution = Execution(
            workspace_id=workspace,
            website_id=site,
            recommendation_id=rec.id,
            approval_id=approval.id,
            experiment_id=experiment.id,
            actor_id=app.actor,
            idempotency_key=idempotency_key,
            connector=adapter.name,
            environment=adapter.environment,
            change_hash=expected,
            status="applied",
            before_state=before_state,
            after_state=after_state,
            receipt=receipt,
        )
        repo.db.add(execution)
        repo.db.flush()
        repo.log("execution.applied", execution.id)
        return _serialize_execution(execution, replayed=False)


def rollback_execution(app: Application, workspace: UUID, site: UUID, execution_id: UUID, *, reason: str = "") -> dict:
    now = datetime.now(UTC)
    adapter = IsolatedTestAdapter()
    with app._scope(workspace, MANAGE) as repo:
        website = repo.site(site)
        _require_authority(repo, workspace, site, now)
        execution = repo.db.scalar(
            select(Execution).filter_by(workspace_id=workspace, website_id=site, id=execution_id)
            .with_for_update()
        )
        if not execution:
            raise Failure(404, "execution_not_found")
        if execution.status != "applied":
            raise Failure(409, "execution_not_rollbackable")
        rec = repo.db.scalar(
            select(Recommendation).filter_by(
                workspace_id=workspace, website_id=site, id=execution.recommendation_id
            ).with_for_update()
        )
        experiment = repo.db.scalar(
            select(Experiment).filter_by(
                workspace_id=workspace, website_id=site, id=execution.experiment_id
            ).with_for_update()
        )
        if not rec or not experiment:
            raise Failure(409, "execution_lineage_invalid")

        rb_receipt = adapter.rollback(
            website.domain, execution.before_state, execution.after_state, rec.proposal["change"]
        )
        rb_receipt["reason"] = reason.strip()[:300]
        execution.status = "rolled_back"
        execution.rolled_back_by = app.actor
        execution.rolled_back_at = now
        execution.rollback_receipt = rb_receipt
        experiment.status = "rolled_back"
        repo.db.flush()
        repo.log("execution.rolled_back", execution.id)
        return _serialize_execution(execution)


def execution_history(app: Application, workspace: UUID, site: UUID) -> dict:
    with app._scope(workspace, READ) as repo:
        repo.site(site)
        executions = [
            _serialize_execution(row)
            for row in repo.db.scalars(
                select(Execution).filter_by(workspace_id=workspace, website_id=site)
                .order_by(Execution.created_at.desc(), Execution.id.desc()).limit(50)
            )
        ]
        approvals = [
            _serialize_approval(row)
            for row in repo.db.scalars(
                select(Approval).filter_by(workspace_id=workspace, website_id=site)
                .order_by(Approval.created_at.desc(), Approval.id.desc()).limit(50)
            )
        ]
        resource_ids = {site}
        for model in (Analysis, Recommendation, Approval, Execution):
            resource_ids.update(
                repo.db.scalars(select(model.id).filter_by(workspace_id=workspace, website_id=site))
            )
        resource_ids.update(
            repo.db.scalars(
                select(Recommendation.plan_id).filter_by(workspace_id=workspace, website_id=site)
                .where(Recommendation.plan_id.is_not(None))
            )
        )
        trail = [
            {
                "id": row.id,
                "event": row.event,
                "actor_id": row.actor_id,
                "resource_id": row.resource_id,
                "created_at": utc(row.created_at),
            }
            for row in repo.db.scalars(
                select(Activity).where(
                    Activity.workspace_id == workspace,
                    Activity.resource_id.in_(resource_ids),
                ).order_by(Activity.created_at.desc(), Activity.id.desc()).limit(50)
            )
        ]
        return {"executions": executions, "approvals": approvals, "audit_trail": trail}
