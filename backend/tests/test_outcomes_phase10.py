"""Phase 10 tests: outcome measurement, classification, durable outbox, and Hindsight feedback loop."""
from datetime import UTC, datetime, timedelta
import hashlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, create_autospec, patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from hindsight_client import Hindsight, RecallResponse, RecallResult, RetainResponse
from hindsight_client_api.exceptions import NotFoundException, ServiceException
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api import app
from memory.memory_service import MemoryService
from schemas.outcome import Metrics
from services.intelligence import FixtureProducer, configured
from services.outcomes import classify_outcome
from state import outcome_store
from state.models import Measurement, Outcome, OutcomeOutbox
from state.service import Application


class Phase10Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        db = self.db = create_engine("sqlite://", poolclass=StaticPool,
                                     connect_args={"check_same_thread": False})
        event.listen(db, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with db.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        self.addCleanup(db.dispose)
        self.a, self.b = (Application(db, uuid4()) for _ in range(2))
        self.a.resolve()
        self.b.resolve()
        self.w = self.a.create_workspace("Owner")
        self.v = self.b.create_workspace("Other")
        self.site = self.a.register(self.w, "https://acmecloud.io")
        self.other = self.b.register(self.v, "https://acmecloud.io")
        self.base = f"/api/v1/workspaces/{self.w}/websites/{self.site}"
        self.actor = self.a.actor
        app.dependency_overrides[configured] = lambda: FixtureProducer()
        self.addCleanup(app.dependency_overrides.clear)
        for name, result in (("state.dependencies.runtime_engine", db), ("state.auth.verifier", MagicMock())):
            p = patch(name, return_value=result)
            p.start()
            self.addCleanup(p.stop)
        result.subject.side_effect = lambda token: self.actor

    async def call(self, expected, path, method="POST", body=None, auth=True):
        messages = []
        raw = b"" if body is None else json.dumps(body).encode()
        headers = [(b"content-type", b"application/json")]
        if auth:
            headers.append((b"authorization", b"Bearer fake"))

        async def send(message):
            messages.append(message)

        await app(
            dict(type="http", method=method, path=path, query_string=b"",
                 headers=headers, scheme="https", http_version="1.1"),
            AsyncMock(return_value=dict(type="http.request", body=raw)),
            send,
        )
        self.assertEqual(messages[0]["status"], expected, messages)
        return json.loads(messages[-1]["body"])

    async def _execute_action(self, index=0):
        audit = await self.call(200, self.base + "/audits", body={})
        plan = await self.call(201, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "none"})
        action = plan["actions"][index]
        apr = await self.call(
            201, f"{self.base}/recommendations/{action['recommendation_id']}/decisions",
            body={"decision": "approved", "change_hash": action["change_hash"]},
        )
        await self.call(200, self.base + "/authority",
                        body={"status": "authorized", "proof_ref": "isolated-test-sandbox"})
        exe = await self.call(
            200, f"{self.base}/approvals/{apr['approval_id']}/executions",
            body={"idempotency_key": f"exec-{index}-{uuid4().hex[:8]}"},
        )
        return audit, action, exe

    def test_outcome_classification_matrix(self):
        self.assertEqual(
            classify_outcome(Metrics(seo_score=67, average_search_position=28),
                             Metrics(seo_score=77, average_search_position=18)),
            ("improved", "positive"),
        )
        self.assertEqual(
            classify_outcome(Metrics(average_search_position=18),
                             Metrics(average_search_position=25)),
            ("degraded", "negative"),
        )
        self.assertEqual(
            classify_outcome(Metrics(average_search_position=25, citation_rate=0.25),
                             Metrics(average_search_position=25, citation_rate=0.25)),
            ("unchanged", "neutral"),
        )
        # Mixed signals and no comparable metrics must both yield inconclusive.
        self.assertEqual(
            classify_outcome(Metrics(average_search_position=19, citation_rate=0.5),
                             Metrics(average_search_position=17, citation_rate=0.25)),
            ("inconclusive", "inconclusive"),
        )
        self.assertEqual(
            classify_outcome(Metrics(seo_score=70), Metrics(organic_clicks=12)),
            ("inconclusive", "inconclusive"),
        )

    async def test_record_outcome_validation_and_outbox_retries(self):
        _, _, exe = await self._execute_action(0)
        past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        await self.call(
            422, f"{self.base}/executions/{exe['execution_id']}/outcomes",
            body={
                "metrics_before": {"seo_score": 67},
                "metrics_after": {"seo_score": 77},
                "evidence": "Invalid past timestamp",
                "source": "isolated-test",
                "evaluated_at": past,
            },
        )
        recorded = await self.call(
            201, f"{self.base}/executions/{exe['execution_id']}/outcomes",
            body={
                "metrics_before": {"seo_score": 67, "average_search_position": 28},
                "metrics_after": {"seo_score": 77, "average_search_position": 18},
                "evidence": "Isolated test improved synthetic title score.",
                "source": "isolated-test-measurement",
            },
        )
        self.assertEqual(recorded["classification"], "improved")
        self.assertEqual(recorded["hindsight_outcome"], "positive")
        self.assertFalse(recorded["measurement_verified"])
        self.assertFalse(recorded["causality_verified"])
        self.assertEqual(recorded["outbox"]["status"], "pending")

        # Duplicate outcome for same experiment is rejected.
        await self.call(
            409, f"{self.base}/executions/{exe['execution_id']}/outcomes",
            body={
                "metrics_before": {"seo_score": 67},
                "metrics_after": {"seo_score": 77},
                "evidence": "Duplicate",
                "source": "isolated-test",
            },
        )

        # Unavailable metrics stored as null Measurement with origin='unavailable'.
        with Session(self.db) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Measurement)), 6)
            unavail = db.scalar(select(func.count()).select_from(Measurement).filter_by(origin="unavailable"))
            self.assertEqual(unavail, 4)

        # Simulate transient provider failures then recovery via durable outbox.
        failing_sdk = create_autospec(Hindsight, instance=True)
        failing_sdk.create_bank.side_effect = OSError("temporary network outage")
        now = datetime.now(UTC)
        res1 = outcome_store.sync_outcome_outbox(
            self.a, self.w, self.site, now=now,
            memory_factory=lambda scope: MemoryService(scope, client=failing_sdk),
        )
        self.assertEqual(res1["outcome"]["outbox"]["status"], "retry")
        self.assertEqual(res1["outcome"]["outbox"]["attempts"], 1)
        self.assertEqual(res1["outcome"]["outbox"]["error_code"], "network")

        # Before backoff window expires, nothing is claimed.
        idle = outcome_store.sync_outcome_outbox(self.a, self.w, self.site, now=now)
        self.assertEqual(idle["status"], "idle")

        # After backoff window, succeed and verify receipt.
        ok_sdk = create_autospec(Hindsight, instance=True)
        ok_sdk.create_bank.side_effect = lambda **args: SimpleNamespace(**args)
        ok_sdk.retain.side_effect = lambda **args: RetainResponse(
            success=True, bank_id=args["bank_id"], items_count=1, var_async=False
        )
        res2 = outcome_store.sync_outcome_outbox(
            self.a, self.w, self.site, now=now + timedelta(seconds=10),
            memory_factory=lambda scope: MemoryService(scope, client=ok_sdk),
        )
        self.assertEqual(res2["outcome"]["outbox"]["status"], "sent")
        self.assertEqual(res2["outcome"]["outbox"]["attempts"], 2)
        self.assertEqual(res2["outcome"]["outbox"]["receipt"]["document_id"], recorded["document_id"])

        # After 5 failures, outbox transitions to dead.
        _, _, exe2 = await self._execute_action(1)
        await self.call(
            201, f"{self.base}/executions/{exe2['execution_id']}/outcomes",
            body={
                "metrics_before": {"seo_score": 67},
                "metrics_after": {"seo_score": 60},
                "evidence": "Isolated test degraded.",
                "source": "isolated-test",
            },
        )
        for attempt in range(5):
            now += timedelta(minutes=10)
            dead_res = outcome_store.sync_outcome_outbox(
                self.a, self.w, self.site, now=now,
                memory_factory=lambda scope: MemoryService(scope, client=failing_sdk),
            )
        self.assertEqual(dead_res["outcome"]["outbox"]["status"], "dead")
        self.assertEqual(dead_res["outcome"]["outbox"]["attempts"], 5)

    async def test_execution_retention_recall_feedback_loop_and_isolation(self):
        audit, action, exe = await self._execute_action(0)
        rec_out = await self.call(
            201, f"{self.base}/executions/{exe['execution_id']}/outcomes",
            body={
                "metrics_before": {"seo_score": 67, "average_search_position": 18},
                "metrics_after": {"seo_score": 60, "average_search_position": 25},
                "evidence": "Isolated test degraded SEO score and rank.",
                "source": "isolated-test-measurement",
            },
        )

        # In-memory Hindsight bank store verifying retain + recall round-trip.
        stored_docs = {}
        sdk = create_autospec(Hindsight, instance=True)
        sdk.create_bank.side_effect = lambda **args: SimpleNamespace(**args)

        def fake_retain(**kwargs):
            stored_docs.setdefault(kwargs["bank_id"], []).append(kwargs)
            return RetainResponse(success=True, bank_id=kwargs["bank_id"], items_count=1, var_async=False)

        def fake_recall(**kwargs):
            items = [
                RecallResult(
                    id=f"fact-{i}",
                    text=doc["content"],
                    document_id=doc["document_id"],
                    metadata=doc["metadata"],
                    tags=doc["tags"],
                )
                for i, doc in enumerate(stored_docs.get(kwargs["bank_id"], []))
            ]
            return RecallResponse(results=items, source_facts={})

        sdk.retain.side_effect = fake_retain
        sdk.recall.side_effect = fake_recall

        with patch("state.outcome_store.setting", return_value="https://memory.example"), \
             patch("state.outcome_store.MemoryService", lambda scope: MemoryService(scope, client=sdk)), \
             patch("services.outcomes.setting", return_value="https://memory.example"), \
             patch("services.outcomes.MemoryService", lambda scope: MemoryService(scope, client=sdk)):
            sync_resp = await self.call(200, self.base + "/outcomes/sync", body={})
            self.assertEqual(sync_resp["processed"], 1)
            self.assertEqual(sync_resp["outcomes"][0]["outbox"]["status"], "sent")

            # Subsequent plan with history='hindsight' recalls retained degraded outcome and adapts advice.
            adapted = await self.call(
                201, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "hindsight"}
            )
            matching = adapted["actions"][0]
            self.assertEqual(matching["proposal"]["advice"], "Pause this tactic and collect independent evidence.")
            self.assertFalse(matching["proposal"]["change"]["reversible"])
            self.assertEqual(matching["proposal"]["experiments"][0]["id"], rec_out["experiment_id"])
            self.assertEqual(matching["proposal"]["experiments"][0]["origin"], "synthetic")

            from services import intelligence_plans as ip
            with patch.dict("os.environ", RM_PREVIEW_MODE="groq"), patch.object(ip.LLMService, "generate") as generate:
                generate.return_value.parsed = ip.Output(choices=[
                    ip.Decision(index=i, action="description" if i == 0 else "defer",
                                experiment="trial-0-0" if i == 0 else "none") for i in range(5)])
                plan = await self.call(201, f"{self.base}/audits/{audit['audit_id']}/plans",
                                       body=dict(history="hindsight", model="kimi"))
                data = generate.call_args.args[1]
                self.assertNotIn(rec_out["experiment_id"], str(data))
                self.assertEqual(data["findings"][0]["synthetic_history"], [dict(ref="trial-0-0", outcome="negative")])
                proposal = plan["actions"][0]["proposal"]
                self.assertEqual(proposal["change"]["operation"], "advisory_only")
                self.assertIn("Safety policy", proposal["rationale"])
                self.assertEqual(proposal["experiments"][0]["id"], rec_out["experiment_id"])

        # Cross-tenant isolation across all Phase 10 endpoints.
        self.actor = self.b.actor
        await self.call(403, self.base + "/outcomes", method="GET")
        await self.call(403, self.base + "/outcomes/sync", body={})
        await self.call(403, f"{self.base}/executions/{exe['execution_id']}/outcomes",
                        body={"metrics_before": {"seo_score": 67}, "metrics_after": {"seo_score": 70},
                              "evidence": "x", "source": "y"})

        # Missing Hindsight bank on recall gracefully produces an unadapted plan; real error returns 503.
        self.actor = self.a.actor
        sdk_missing = create_autospec(Hindsight, instance=True)
        bank = self.a.memory_scope(self.w, self.site, test=True).bank_id
        sdk_missing.recall.side_effect = NotFoundException(status=404, body=json.dumps({"detail": f"Bank '{bank}' not found"}))
        with patch("services.outcomes.setting", return_value="https://memory.example"), \
             patch("services.outcomes.MemoryService", lambda scope: MemoryService(scope, client=sdk_missing)):
            fallback_plan = await self.call(
                201, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "hindsight"}
            )
            self.assertEqual(fallback_plan["actions"][0]["proposal"]["experiments"], [])

        sdk_err = create_autospec(Hindsight, instance=True)
        sdk_err.recall.side_effect = ServiceException(status=500, reason="down")
        with patch("services.outcomes.setting", return_value="https://memory.example"), \
             patch("services.outcomes.MemoryService", lambda scope: MemoryService(scope, client=sdk_err)):
            err_resp = await self.call(
                503, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "hindsight"}
            )
            self.assertEqual(err_resp["error_code"], "recall_unavailable")
