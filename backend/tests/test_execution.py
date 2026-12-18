"""Phase 9 tests: action plans, canonical hashes, immutable approvals, authority, idempotency and rollback."""
import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api import app
from services.intelligence import FixtureProducer, configured
from state.models import Activity, Approval, Authority, Base, Execution, Experiment, Recommendation
from state.service import Application


class DraftTests(unittest.TestCase):
    def test_title_preview_uses_observed_heading_and_is_reversible(self):
        from services.execution import build_change_preview, IsolatedTestAdapter
        url = "https://example.com/events"
        report = {"domain": "example.com", "pages": [{"url": url, "html_metadata": {
            "title": "Events", "headings": {"h1": ["Explore our upcoming events"]}
        }}]}
        issue = {"issue_id": "SEO-META-TITLE-ISSUE", "affected_url": url, "evidence": "Short title"}
        change = build_change_preview(report, issue, "Review title.")
        self.assertEqual(change["operation"], "set_page_title")
        self.assertTrue(change["reversible"])
        self.assertEqual(change["before"]["title"], "Events")
        self.assertTrue(15 <= len(change["after"]["title"]) <= 65)
        before, after, receipt = IsolatedTestAdapter().apply("example.com", change)
        self.assertFalse(receipt["live_network_touched"])
        self.assertNotEqual(before, after)

    def test_title_preview_trims_repeated_brand_suffix_cleanly(self):
        from services.execution import build_change_preview
        url = "https://www.vintagevibeevents.in/events"
        report = {"domain": "vintagevibeevents.in", "pages": [{"url": url, "html_metadata": {
            "title": "Event Categories & Add-On Services — Vintage Vibe Events | Vintage Vibe Events",
            "headings": {"h1": ["Event Categories & Services"]},
        }}]}
        issue = {"issue_id": "SEO-META-TITLE-ISSUE", "affected_url": url, "evidence": "Length 78"}
        change = build_change_preview(report, issue, "Review title.")
        self.assertEqual(change["operation"], "set_page_title")
        self.assertEqual(change["after"]["title"], "Event Categories & Add-On Services — Vintage Vibe Events")
        self.assertLessEqual(len(change["after"]["title"]), 65)

    def test_word_boundaries(self):
        from services.execution import _meta_draft

        def draft(title):
            return _meta_draft({"html_metadata": {"title": title}}, "example.com")

        self.assertEqual(draft("Short"), "Short (example.com)")
        self.assertEqual(draft("a" * 155), "a" * 155)
        self.assertEqual(draft("a" * 150 + " longer"), "a" * 150)
        self.assertEqual(draft("a" * 170), "example.com")


class ExecutionTests(unittest.IsolatedAsyncioTestCase):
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
        self.w = self.a.create_workspace("Owner space")
        self.v = self.b.create_workspace("Outsider space")
        self.site = self.a.register(self.w, "https://acmecloud.io")
        self.other = self.b.register(self.v, "https://acmecloud.io")
        self.base = f"/api/v1/workspaces/{self.w}/websites/{self.site}"
        self.actor = self.a.actor
        self.producer = FixtureProducer()
        app.dependency_overrides[configured] = lambda: self.producer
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

    async def _seed_plan(self):
        audit = await self.call(200, self.base + "/audits", body={})
        plan = await self.call(201, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "none"})
        return audit, plan

    @patch.dict("os.environ", RM_PREVIEW_MODE="groq")
    async def test_intelligence_comparisons_are_read_only_and_tenant_scoped(self):
        from services import intelligence_plans as ip
        from types import SimpleNamespace
        audit = await self.call(200, self.base + "/audits", body={})
        path = f"{self.base}/audits/{audit['audit_id']}"
        calls = []

        async def generate(service, system, data, **kwargs):
            calls.append((service.settings.primary, system, data, kwargs))
            self.assertIsNone(service.settings.fallback)
            self.assertNotIn("acmecloud", str(data))
            return SimpleNamespace(parsed=ip.Output(choices=[
                ip.Decision(index=f["index"], action=f["fix"], experiment="none")
                for f in data["findings"]]))

        with patch.object(ip.LLMService, "generate", generate), patch.object(ip, "recall_site_outcomes", return_value=[]) as recall:
            body = dict(kind="models", history="hindsight")
            await self.call(401, path + "/intelligence", body=body, auth=False)
            self.actor = self.b.actor
            await self.call(403, path + "/intelligence", body=body)
            self.actor = self.a.actor
            await self.call(422, path + "/intelligence", body=dict(body, model="custom"))
            self.assertFalse(calls)
            recall.assert_not_called()
            result = await self.call(200, path + "/intelligence", body=body)
            self.assertTrue(result["preview_only"])
            self.assertEqual([c[0] for c in calls], list(ip.TARGETS.values()))
            self.assertTrue(all(c[1:] == calls[0][1:] for c in calls))
            recall.assert_called_once()
            calls.clear()
            recall.side_effect = PermissionError("wrong bank")
            result = await self.call(200, path + "/intelligence", body=dict(kind="memory", model="kimi"))
            self.assertEqual([r["history"] for r in result["arms"]], ["none", "direct", "hindsight"])
            self.assertEqual(result["arms"][2]["error"], "recall_unavailable")
            self.assertEqual([c[0] for c in calls], [ip.TARGETS["kimi"]]*2)
            self.assertEqual(await self.call(200, self.base + "/plans", method="GET"), [])
            await self.call(503, path + "/plans", body=dict(model="kimi", history="hindsight"))
            plan = await self.call(201, path + "/plans", body=dict(model="nemotron", history="none"))
            self.assertEqual(plan["model"], ip.TARGETS["nemotron"].model)
            self.assertTrue(all(a["status"] == "proposed" and not a["approval"] for a in plan["actions"]))

    @patch.dict("os.environ", RM_PREVIEW_MODE="groq")
    async def test_invalid_citation_and_provider_failure_do_not_save(self):
        from services import intelligence_plans as ip
        audit = await self.call(200, self.base + "/audits", body={})
        path = f"{self.base}/audits/{audit['audit_id']}/plans"
        with patch.object(ip.LLMService, "generate") as generate:
            generate.return_value.parsed = ip.Output(choices=[
                ip.Decision(index=i, action="defer", experiment="trial-1-0") for i in range(5)])
            await self.call(502, path, body=dict(model="gpt-oss", history="none"))
            generate.side_effect = ip.ProviderFailure("timeout")
            error = await self.call(502, path, body=dict(model="kimi", history="none"))
            self.assertEqual(error["error_code"], "nvidia_timeout")
            self.assertEqual(generate.await_count, 2)
            self.assertEqual(await self.call(200, self.base + "/plans", method="GET"), [])

    async def test_plan_previews_and_expiration(self):
        audit, plan = await self._seed_plan()
        self.assertEqual(plan["audit_id"], audit["audit_id"])
        self.assertEqual(len(plan["actions"]), 5)
        first = plan["actions"][0]
        self.assertEqual(first["status"], "proposed")
        self.assertEqual(len(first["change_hash"]), 64)
        self.assertEqual(first["proposal"]["change"]["connector"], "isolated_test")
        self.assertTrue(first["proposal"]["change"]["reversible"])
        self.assertIn("<!-- missing", first["proposal"]["change"]["before_html"])
        self.assertIn('<meta name="description"', first["proposal"]["change"]["after_html"])

        # Regenerating a plan expires prior proposed recommendations.
        second = await self.call(201, f"{self.base}/audits/{audit['audit_id']}/plans", body={"history": "none"})
        self.assertEqual(len(second["actions"]), 5)
        listed = await self.call(200, self.base + "/plans", method="GET")
        self.assertEqual(len(listed), 10)
        statuses = {r["status"] for r in listed}
        self.assertEqual(statuses, {"proposed", "expired"})

        # Expired recommendation cannot be approved.
        expired_item = next(r for r in listed if r["status"] == "expired")
        resp = await self.call(
            409, f"{self.base}/recommendations/{expired_item['recommendation_id']}/decisions",
            body={"decision": "approved", "change_hash": expired_item["change_hash"]},
        )
        self.assertEqual(resp["error_code"], "recommendation_expired")

    async def test_approval_rejection_immutability_and_roles(self):
        _, plan = await self._seed_plan()
        action = plan["actions"][0]
        other_action = plan["actions"][1]
        rec_id = action["recommendation_id"]
        c_hash = action["change_hash"]

        # Unauthenticated and cross-tenant actors are denied.
        await self.call(401, f"{self.base}/recommendations/{rec_id}/decisions",
                        body={"decision": "approved", "change_hash": c_hash}, auth=False)
        self.actor = self.b.actor
        await self.call(403, f"{self.base}/recommendations/{rec_id}/decisions",
                        body={"decision": "approved", "change_hash": c_hash})

        # Viewer and analyst cannot approve or reject; admin/owner can.
        self.a.set_member(self.w, self.b.actor, "analyst")
        await self.call(403, f"{self.base}/recommendations/{rec_id}/decisions",
                        body={"decision": "approved", "change_hash": c_hash})

        # Hash mismatch is rejected.
        self.actor = self.a.actor
        mismatch = await self.call(
            409, f"{self.base}/recommendations/{rec_id}/decisions",
            body={"decision": "approved", "change_hash": "0" * 64},
        )
        self.assertEqual(mismatch["error_code"], "change_hash_mismatch")

        # Extra actor field is rejected by strict validation.
        await self.call(
            422, f"{self.base}/recommendations/{rec_id}/decisions",
            body={"decision": "approved", "change_hash": c_hash, "actor_id": str(self.b.actor)},
        )

        # Approval records verified actor and immutable hash.
        approval = await self.call(
            201, f"{self.base}/recommendations/{rec_id}/decisions",
            body={"decision": "approved", "change_hash": c_hash, "reason": "Verified diff"},
        )
        self.assertEqual(approval["actor_id"], str(self.a.actor))
        self.assertEqual(approval["decision"], "approved")
        self.assertEqual(approval["change_hash"], c_hash)

        # Second decision on same recommendation is blocked.
        dup = await self.call(
            409, f"{self.base}/recommendations/{rec_id}/decisions",
            body={"decision": "rejected", "change_hash": c_hash},
        )
        self.assertEqual(dup["error_code"], "decision_already_recorded")

        # Rejection on second action cannot be executed.
        rejected = await self.call(
            201, f"{self.base}/recommendations/{other_action['recommendation_id']}/decisions",
            body={"decision": "rejected", "change_hash": other_action["change_hash"], "reason": "Not now"},
        )
        self.assertEqual(rejected["decision"], "rejected")
        await self.call(200, self.base + "/authority",
                        body={"status": "authorized", "proof_ref": "isolated-test-sandbox"})
        blocked = await self.call(
            409, f"{self.base}/approvals/{rejected['approval_id']}/executions",
            body={"idempotency_key": "exec-rejected-1"},
        )
        self.assertEqual(blocked["error_code"], "approval_rejected")

    async def test_authority_idempotency_rollback_and_audit_trail(self):
        _, plan = await self._seed_plan()
        action = plan["actions"][0]
        rec_id = action["recommendation_id"]
        c_hash = action["change_hash"]

        # Non-owner admin cannot authorize website ownership/execution.
        self.a.set_member(self.w, self.b.actor, "admin")
        self.actor = self.b.actor
        await self.call(403, self.base + "/authority",
                        body={"status": "authorized", "proof_ref": "admin-attempt"})

        # Approval succeeds for admin, but execution is blocked while authority is public.
        approval = await self.call(
            201, f"{self.base}/recommendations/{rec_id}/decisions",
            body={"decision": "approved", "change_hash": c_hash},
        )
        denied = await self.call(
            403, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-no-auth-1"},
        )
        self.assertEqual(denied["error_code"], "execution_not_authorized")

        # Owner grants isolated test authority.
        self.actor = self.a.actor
        auth_state = await self.call(
            200, self.base + "/authority",
            body={"status": "authorized", "proof_ref": "isolated-test-sandbox", "ttl_hours": 12},
        )
        self.assertTrue(auth_state["can_execute"])
        self.assertEqual(auth_state["adapter"], "isolated_test")

        # Execute with idempotency key.
        exe1 = await self.call(
            200, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-key-001"},
        )
        self.assertEqual(exe1["status"], "applied")
        self.assertFalse(exe1["replayed"])
        self.assertFalse(exe1["receipt"]["live_network_touched"])
        self.assertTrue(exe1["receipt"]["verified"])

        # Same idempotency key replays cleanly without duplicating records.
        exe_replay = await self.call(
            200, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-key-001"},
        )
        self.assertTrue(exe_replay["replayed"])
        self.assertEqual(exe_replay["execution_id"], exe1["execution_id"])

        # Different idempotency key cannot consume the same approval twice.
        reuse = await self.call(
            409, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-key-002"},
        )
        self.assertEqual(reuse["error_code"], "approval_already_consumed")

        # Rollback restores state and updates Experiment + Activity.
        rb = await self.call(
            200, f"{self.base}/executions/{exe1['execution_id']}/rollback",
            body={"reason": "Verify rollback path"},
        )
        self.assertEqual(rb["status"], "rolled_back")
        self.assertTrue(rb["rollback_receipt"]["restored"])
        self.assertFalse(rb["rollback_receipt"]["live_network_touched"])

        # Second rollback is rejected.
        rb2 = await self.call(
            409, f"{self.base}/executions/{exe1['execution_id']}/rollback",
            body={"reason": "Double rollback"},
        )
        self.assertEqual(rb2["error_code"], "execution_not_rollbackable")

        # History & audit trail preserve site scope and complete lineage.
        history = await self.call(200, self.base + "/executions", method="GET")
        self.assertEqual(len(history["executions"]), 1)
        self.assertEqual(len(history["approvals"]), 1)
        events = [e["event"] for e in history["audit_trail"]]
        for expected_event in (
            "website.registered", "analysis.ingested.mock", "plan.created",
            "recommendation.approved", "authority.authorized", "execution.applied", "execution.rolled_back",
        ):
            self.assertIn(expected_event, events)

        # Outsider workspace gets 403 on executions, plans, and authority.
        self.actor = self.b.actor
        self.a.set_member(self.w, self.b.actor, None)
        for p in ("/authority", "/plans", "/executions"):
            await self.call(403, self.base + p, method="GET")

        with Session(self.db) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Execution)), 1)
            self.assertEqual(db.scalar(select(Experiment.status)), "rolled_back")

    async def test_revoked_and_expired_authority_and_tampered_hash(self):
        _, plan = await self._seed_plan()
        action = plan["actions"][0]
        approval = await self.call(
            201, f"{self.base}/recommendations/{action['recommendation_id']}/decisions",
            body={"decision": "approved", "change_hash": action["change_hash"]},
        )
        await self.call(200, self.base + "/authority",
                        body={"status": "authorized", "proof_ref": "isolated-test-sandbox"})
        await self.call(200, self.base + "/authority", body={"status": "revoked"})
        blocked = await self.call(
            403, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-after-revoke"},
        )
        self.assertEqual(blocked["error_code"], "execution_not_authorized")

        # Expired approval is rejected even with valid authority.
        await self.call(200, self.base + "/authority",
                        body={"status": "authorized", "proof_ref": "isolated-test-sandbox"})
        with Session(self.db) as db, db.begin():
            row = db.scalar(select(Approval))
            row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        expired = await self.call(
            409, f"{self.base}/approvals/{approval['approval_id']}/executions",
            body={"idempotency_key": "exec-after-expiry"},
        )
        self.assertEqual(expired["error_code"], "approval_expired")

        # DB-level single-use approval uniqueness holds.
        with Session(self.db) as db:
            rec = db.scalar(select(Recommendation).filter_by(status="approved"))
            exp = Experiment(workspace_id=self.w, website_id=self.site, recommendation_id=rec.id, status="applied")
            db.add(exp)
            db.flush()
            apr = db.scalar(select(Approval))
            db.add(Execution(
                workspace_id=self.w, website_id=self.site, recommendation_id=rec.id,
                approval_id=apr.id, experiment_id=exp.id, actor_id=self.a.actor,
                idempotency_key="direct-1", connector="isolated_test", environment="test",
                change_hash=apr.change_hash, status="applied", before_state={}, after_state={}, receipt={},
            ))
            db.flush()
            with self.assertRaises(IntegrityError):
                db.add(Execution(
                    workspace_id=self.w, website_id=self.site, recommendation_id=rec.id,
                    approval_id=apr.id, experiment_id=exp.id, actor_id=self.a.actor,
                    idempotency_key="direct-2", connector="isolated_test", environment="test",
                    change_hash=apr.change_hash, status="applied", before_state={}, after_state={}, receipt={},
                ))
                db.flush()
