"""Disposable live Phase 10 loop verification: execution -> outcome -> outbox -> Hindsight -> recall."""
import asyncio
import json
import logging
import time
from uuid import uuid4

from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from memory.client import get_hindsight_client
from schemas.outcome import Metrics
from services import preview
from services.intelligence import FixtureProducer, Options
from services.outcomes import recall_site_outcomes
from state import execution_store, outcome_store
from state.models import Base
from state.service import Application


async def absent(bank_id: str) -> bool:
    client = get_hindsight_client()
    try:
        result = await client.banks.list_banks(q=bank_id, _request_timeout=20.0)
        return not result.banks
    finally:
        await client.aclose()


def _run(runner: asyncio.Runner):
    db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(db, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(db)

    app = Application(db, uuid4())
    app.resolve()
    domain = f"phase10-{uuid4().hex[:12]}.invalid"
    workspace = app.create_workspace("Phase 10 disposable loop")
    site = app.register(workspace, f"https://{domain}")
    scope = app.memory_scope(workspace, site, test=True)
    hindsight_client = get_hindsight_client()

    created_bank = None
    status = {"bank_id": scope.bank_id, "domain": domain, "passed": False}
    try:
        if not runner.run(absent(scope.bank_id)):
            raise RuntimeError("Disposable bank already exists")

        raw_report = runner.run(FixtureProducer().audit("acmecloud.io", Options()))
        report = json.loads(json.dumps(raw_report).replace("acmecloud.io", domain))
        audit_id = app.ingest(workspace, site, report, adapter="mock")
        snapshot = app.audit_snapshot(workspace, site, audit_id, for_preview=True)
        base_plan = preview.generate(snapshot, audit_id, "none")
        saved = execution_store.save_plan(app, workspace, site, audit_id, base_plan, snapshot["report"])
        first = saved["actions"][0]

        approval = execution_store.decide_recommendation(
            app, workspace, site, first["recommendation_id"],
            decision="approved", change_hash=first["change_hash"], reason="Phase 10 loop check",
        )
        execution_store.set_authority(app, workspace, site, status="authorized", proof_ref="isolated-test-sandbox")
        exe = execution_store.execute_approval(
            app, workspace, site, approval["approval_id"], idempotency_key=f"p10-{uuid4().hex[:10]}"
        )
        status["execution_status"] = exe["status"]

        rec = outcome_store.record_outcome(
            app, workspace, site, exe["execution_id"],
            metrics_before=Metrics(seo_score=67, average_search_position=18),
            metrics_after=Metrics(seo_score=60, average_search_position=25),
            evidence="Disposable Phase 10 isolated test degraded metrics.",
            source="isolated-test-verification",
        )
        status["classification"] = rec["classification"]

        synced = outcome_store.sync_outcome_outbox(app, workspace, site)
        outbox = synced["outcome"]["outbox"]
        status["outbox_status"] = outbox["status"]
        if outbox["status"] == "sent":
            created_bank = outbox["receipt"]["bank_id"]

        candidates = outcome_store.stored_optimization_outcomes(app, workspace, site)
        recalled = []
        for delay in (0, 2, 5):
            if delay:
                time.sleep(delay)
            recalled = recall_site_outcomes(scope, candidates)
            if recalled:
                break
        status["recalled_count"] = len(recalled)
        if recalled:
            adapted_plan = preview.generate(snapshot, audit_id, "hindsight", recalled)
            status["adapted_advice"] = adapted_plan.actions[0].advice
            status["passed"] = (
                status["execution_status"] == "applied"
                and status["classification"] == "degraded"
                and status["outbox_status"] == "sent"
                and created_bank == scope.bank_id
                and status["recalled_count"] == 1
                and status["adapted_advice"] == "Pause this tactic and collect independent evidence."
            )
    finally:
        if created_bank:
            hindsight_client.delete_bank(bank_id=created_bank)
            status["removed"] = runner.run(absent(created_bank))
        hindsight_client.close()
        db.dispose()
    print(json.dumps(status))
    raise SystemExit(0 if status.get("passed") and status.get("removed") else 1)


def main():
    logging.disable(logging.CRITICAL)
    with asyncio.Runner() as runner:
        _run(runner)


if __name__ == "__main__":
    main()
