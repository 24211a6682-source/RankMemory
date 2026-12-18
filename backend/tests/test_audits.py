import json
from datetime import UTC, datetime
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api import app
from services.intelligence import LIMIT, FixtureProducer, HttpProducer, configured
from state.models import Activity, Analysis, Base, Issue, Outbox, Profile, Website, Recommendation
from state.service import Application
from tests.support import sample


class Audits(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        db = self.db = create_engine("sqlite://", poolclass=StaticPool,
                                     connect_args={"check_same_thread": False})
        Base.metadata.create_all(db)
        self.addCleanup(db.dispose)
        self.a, self.b = (Application(db, uuid4()) for _ in range(2))
        self.a.resolve()
        self.b.resolve()
        self.w = self.a.create_workspace("one")
        self.v = self.b.create_workspace("two")
        self.site = self.a.register(self.w, "https://acmecloud.io")
        self.other = self.b.register(self.v, "https://acmecloud.io")
        self.root = f"/api/v1/workspaces/{self.w}/websites/{self.site}/audits"
        self.actor = self.a.actor
        self.producer = FixtureProducer()
        self.producer._request = AsyncMock(wraps=self.producer._request)
        app.dependency_overrides[configured] = lambda: self.producer
        self.addCleanup(app.dependency_overrides.clear)
        for name, result in (("state.dependencies.runtime_engine", db), ("state.auth.verifier", MagicMock())):
            p = patch(name, return_value=result)
            p.start()
            self.addCleanup(p.stop)
        self.verify = result.subject
        self.verify.side_effect = lambda token: self.actor

    async def call(self, expected, path=None, method="POST", body=None, auth=True):
        messages = []
        raw = json.dumps(body or {}).encode()
        headers = [(b"content-type", b"application/json")]
        if auth:
            headers.append((b"authorization", b"Bearer fake"))

        async def send(message):
            messages.append(message)

        await app(dict(type="http", method=method, path=path or self.root, query_string=b"",
                       headers=headers, scheme="https", http_version="1.1"),
                  AsyncMock(return_value=dict(type="http.request", body=raw)), send)
        self.assertEqual(messages[0]["status"], expected, messages)
        return json.loads(messages[-1]["body"])

    def count(self, model):
        with Session(self.db) as db:
            return db.scalar(select(func.count()).select_from(model))

    async def test_dashboard_discovery(self):
        base = "/api/v1/workspaces"
        await self.call(401, base, "GET", auth=False)
        spaces = await self.call(200, base, "GET")
        self.assertEqual(spaces, [{"id": str(self.w), "name": "one"}])
        created = await self.call(201, base, body={"name": "Studio"})
        path = base + "/" + created["id"] + "/websites"
        await self.call(422, path, body={"url": "https://example.com/private"})
        registered = await self.call(201, path, body={"url": "https://example.com"})
        result = await self.call(200, path, "GET")
        self.assertEqual(result["role"], "owner")
        self.assertEqual(result["sites"], [dict(id=registered["id"], domain="example.com")])
        self.actor = self.b.actor
        await self.call(403, path, "GET")
        await self.call(403, path, body={"url": "https://example.org"})

    async def test_scoped_history(self):
        score = await self.call(200)
        self.assertEqual(score["keywords"], sample()["keyword_analysis"]["primary_keywords"])
        self.assertTrue(score["issues"][0]["evidence"])
        history = await self.call(200, self.root, "GET")
        self.assertEqual(history[0]["id"], score["audit_id"])
        self.assertEqual(history[0]["sync_status"], "pending")
        self.actor = self.b.actor
        await self.call(403, self.root, "GET")
        self.a.set_member(self.w, self.actor, "viewer")
        self.assertEqual(await self.call(200, self.root, "GET"), history)
        self.a.set_member(self.w, self.actor, None)
        await self.call(403, self.root, "GET")

    @patch("services.dashboard.setting", return_value="https://memory.example")
    @patch("services.dashboard.MemoryService")
    async def test_memory_provenance(self, service, setting):
        from schemas.experience import MemoryFact, MemoryRecall
        path = self.root.removesuffix("audits") + "memories"
        scope = self.a.memory_scope(self.w, self.site, test=True)
        read = service.return_value.recall_structured
        good = MemoryFact(id="one", text="Synthetic outcome", document_id="doc",
                          metadata=dict(domain=scope.domain, environment="test", data_mode="synthetic",
                                        memory_type="optimization_outcome", experiment_id="exp-001"))
        read.return_value = MemoryRecall(bank_id=scope.bank_id, results=(
            good, good.model_copy(update={"id": "two", "metadata": {}})), source_facts={})
        items = await self.call(200, path, "GET")
        self.assertEqual([i["reference"] for i in items], ["exp-001"])
        service.assert_called_once_with(scope)
        read.return_value = read.return_value.model_copy(update={"bank_id": "other"})
        await self.call(403, path, "GET")
        read.side_effect = OSError("private")
        self.assertNotIn("private", str(await self.call(503, path, "GET")))
        self.actor = self.b.actor
        await self.call(403, path, "GET")
        self.assertEqual(read.call_count, 3)

    @patch("services.dashboard.setting", return_value="https://memory.example")
    @patch("services.dashboard.MemoryService")
    async def test_memory_missing_bank_and_provider_failures(self, service, setting):
        from hindsight_client_api.exceptions import (
            NotFoundException, ServiceException, UnauthorizedException,
        )
        path = self.root.removesuffix("audits") + "memories"
        read = service.return_value.recall_structured
        bank = self.a.memory_scope(self.w, self.site, test=True).bank_id
        read.side_effect = NotFoundException(status=404, body=json.dumps({"detail": f"Bank '{bank}' not found"}))
        self.assertEqual(await self.call(200, path, "GET"), [])
        service.return_value.close.assert_called_once()
        for exc in (
            NotFoundException(status=404, reason="Not Found"),
            NotFoundException(status=404, body=json.dumps({"detail": "Bank 'other' not found"})),
            ServiceException(status=500, reason="secret-provider-failure"),
            UnauthorizedException(status=401, reason="secret-auth-failure"),
            OSError("secret-network-failure"),
        ):
            read.side_effect = exc
            body = await self.call(503, path, "GET")
            self.assertEqual(body, {"error_code": "recall_unavailable"})
            self.assertNotIn("secret-", str(body))
        setting.return_value = "http://memory.example"
        self.assertEqual(await self.call(503, path, "GET"), {"error_code": "recall_unavailable"})
        self.actor = self.b.actor
        await self.call(403, path, "GET")
        self.assertEqual(read.call_count, 6)

    async def test_replay_and_read(self):
        result = await self.call(200)
        path = self.root + "/" + result["audit_id"]
        self.assertEqual(result, await self.call(200))
        self.assertEqual(result["adapter"], "mock")
        self.assertEqual(result["environment"], "test")
        self.assertEqual(result["seo_score"], 71)
        self.assertEqual(result["citations"]["citation_rate"], 0.5)
        self.assertEqual(len(result["warnings"]), 2)
        self.assertEqual(result["sync_status"], "pending")
        self.assertEqual(self.count(Analysis), 1)
        self.assertEqual(self.count(Issue), len(result["issues"]))
        self.assertEqual(self.count(Outbox), 1)
        self.assertEqual(self.count(Activity), 5)
        self.a.set_member(self.w, self.b.actor, "viewer")
        self.actor = self.b.actor
        self.assertEqual(result, await self.call(200, path, "GET"))
        await self.call(403, path.replace(str(self.w), str(self.v)).replace(
            str(self.site), str(self.other)), "GET")
        self.actor = self.a.actor
        self.producer._request.side_effect = self.responses(sample() | {"analysis_id": result["analysis_id"],
                                                                         "analyzed_at": "2026-10-01T00:00:00Z"})
        await self.call(409)
        self.assertEqual(self.count(Outbox), 1)

    async def test_denied_before_io(self):
        await self.call(401, auth=False)
        self.verify.side_effect = PermissionError()
        await self.call(401)
        self.verify.side_effect = lambda token: self.actor
        await self.call(422, body={"trusted_live": True})
        await self.call(422, body={"max_pages": 4})
        await self.call(403, self.root.replace(str(self.site), str(self.other)))
        self.actor = self.b.actor
        await self.call(403)
        self.a.set_member(self.w, self.actor, "viewer")
        await self.call(403)
        with Session(self.db) as db:
            db.get(Profile, self.actor).active = False
            db.get(Website, self.site).active = False
            db.commit()
        await self.call(403)
        self.actor = self.a.actor
        await self.call(403)
        self.producer._request.assert_not_called()

    async def test_revoked_while_waiting(self):
        self.actor = self.b.actor
        self.a.set_member(self.w, self.actor, "analyst")

        async def revoke(path, body):
            if body:
                self.a.set_member(self.w, self.actor, None)
            return await FixtureProducer()._request(path, body)

        self.producer._request.side_effect = revoke
        await self.call(403)
        self.assertEqual(self.count(Analysis), 0)

    def responses(self, data):
        return [b'{"status":"ok","schema_version":"1.1.0"}',
                data if isinstance(data, bytes) else json.dumps(data).encode()]

    async def test_invalid_and_timeout(self):
        for bad in (b"{", b"{}", b'{"x":NaN}', b"x" * (LIMIT + 1),
                    sample() | {"target_url": "https://acmecloud.io/other"},
                    sample() | {"domain": "other.example"},
                    sample() | {"schema_version": "1.1.1"},
                    sample() | {"pages": []}):
            self.producer._request.side_effect = self.responses(bad)
            await self.call(502)
        for failure, code in ((TimeoutError(), 504), (OSError("hidden"), 503), ([b"{}"], 503)):
            self.producer._request.side_effect = failure
            self.assertNotIn("hidden", str(await self.call(code)))
        self.assertEqual(self.count(Analysis), 0)
        self.assertEqual(self.count(Outbox), 0)

    @patch.dict("os.environ", RM_AUDIT_TARGET="https://acmecloud.io", RM_PREVIEW_MODE="groq")
    async def test_http_transport(self):
        self.producer = HttpProducer("https://producer.example", "test")
        with patch("services.intelligence.aiohttp.ClientSession") as factory:
            session = factory.return_value.__aenter__.return_value
            session.request = request = MagicMock()

            def response(status, raw):
                ctx = MagicMock()
                ctx.__aenter__.return_value = r = MagicMock()
                r.status, r.content_type = status, "application/json"
                r.content_length, r.headers = None, {}
                r.content.iter_chunked.return_value.__aiter__.return_value = [raw]
                return ctx

            health, audit = self.responses(sample())
            for status, expected in [(302, 502), (429, 429), (500, 502), (504, 504), (200, 502)]:
                request.side_effect = [response(200, health), response(status, b"x" * (LIMIT + 1))]
                await self.call(expected)
            self.assertEqual(self.count(Analysis), 0)
            request.side_effect = [response(200, health), response(200, audit)]
            with patch("services.intelligence.datetime") as clock:
                clock.now.return_value = datetime(2030, 1, 1, tzinfo=UTC)
                await self.call(502)
            fresh = sample() | {"analyzed_at": datetime.now(UTC).isoformat()}
            request.side_effect = [response(200, health), response(200, json.dumps(fresh).encode())]
            score = await self.call(200)
            self.assertEqual(score["adapter"], "real")
            self.assertFalse(request.call_args.kwargs["allow_redirects"])
            self.assertEqual(request.call_args.args, ("POST", "https://producer.example/api/v1/audit"))
        path = self.root + "/" + score["audit_id"] + "/recommendations"
        from services import grounded
        with patch("services.grounded.LLMService") as service:
            generate = service.return_value.__aenter__.return_value.generate
            generate.return_value.parsed = grounded.Choices(choices=[
                grounded.Choice(index=i, action="defer", experiment="none") for i in range(5)])
            await self.call(409, path, body={"history": "direct"})
            result = await self.call(200, path)
            self.assertEqual(result["digest"], score["digest"])
            self.assertEqual(result["selected"], [])
            self.assertNotIn("acmecloud.io", str(generate.call_args.args[1]))
            generate.assert_awaited_once()

    @patch.dict("os.environ", RM_AUDIT_TARGET="https://different.example")
    async def test_legacy_allowlist_does_not_block_registered_site(self):
        self.producer = HttpProducer("https://producer.example", "test")
        report = sample() | {"analyzed_at": datetime.now(UTC).isoformat()}
        with patch.object(self.producer, "_request", side_effect=[
            b'{"status":"ok","schema_version":"1.1.0"}', json.dumps(report).encode()
        ]) as request:
            score = await self.call(200)
            self.assertEqual(score["adapter"], "real")
            self.assertEqual(request.call_args.args[1]["target_url"], "https://acmecloud.io")

    async def test_atomic_failure(self):
        with patch("state.repository.Repository.log", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                await self.call(200)
        for model in (Analysis, Issue, Outbox):
            self.assertEqual(self.count(model), 0)

    async def test_preview_comparison(self):
        audit = await self.call(200)
        path = self.root + "/" + audit["audit_id"]
        with patch("services.preview.history_for", side_effect=AssertionError):
            off = await self.call(200, path + "/recommendations")
        self.assertEqual(off["selected"], [])
        result = await self.call(200, path + "/comparison")
        self.assertEqual(result["without_history"]["plan_id"], off["plan_id"])
        self.assertEqual(len(result["direct"]["selected"]), 3)
        retrieved = result["mock_retrieval"]
        self.assertEqual(retrieved["digest"], audit["digest"])
        self.assertEqual([r["id"] for r in retrieved["selected"]], ["exp-003"])
        self.assertEqual(result["changed_actions"], [])
        self.assertEqual([r["page"] for r in result["evidence_only"]], ["https://acmecloud.io/"])
        for action in retrieved["actions"]:
            if action["finding"]["page"].endswith("/pricing"):
                self.assertEqual(action["experiments"], [])
        self.assertEqual(self.count(Recommendation), 0)
        self.assertEqual(self.count(Outbox), 1)

    async def test_preview_authorization(self):
        path = self.root + "/" + (await self.call(200))["audit_id"]
        await self.call(401, path + "/comparison", auth=False)
        await self.call(422, path + "/recommendations", body={"history": "hindsight"})
        await self.call(422, path + "/recommendations", body={"bank_id": "external"})
        self.actor = self.b.actor
        await self.call(403, path + "/comparison")
        self.a.set_member(self.w, self.actor, "viewer")
        await self.call(403, path + "/recommendations")
        self.a.set_member(self.w, self.actor, "analyst")
        await self.call(200, path + "/recommendations", body={"history": "direct"})
        with Session(self.db) as db:
            db.query(Activity).filter_by(event="analysis.ingested.mock").update(
                {"event": "analysis.ingested.real"})
            db.commit()
        await self.call(409, path + "/comparison")
