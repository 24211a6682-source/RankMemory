"""Tests for restricted auto demo session, workspace CRUD, website CRUD and Hindsight bank cleanup."""
import json
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import jwt
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from api import app
from band_mcp import Session as McpSession
from memory.memory_service import MemoryService
from services.memory_router import MemoryScope
from state.auth import DemoSessionManager, Verifier
from state.models import Outbox, Profile
from state.service import Application
from tests.support import sample


class ManagementTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        event.listen(self.db, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with self.db.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        self.addCleanup(self.db.dispose)
        self.demo = DemoSessionManager()

    async def call(self, path, method="GET", body=None, token=None):
        msgs = []
        raw = json.dumps(body).encode() if body is not None else b""
        headers = [(b"content-type", b"application/json")]
        if token:
            headers.append((b"authorization", ("Bearer " + token).encode()))

        async def send(msg):
            msgs.append(msg)

        await app(
            dict(type="http", method=method, path=path, query_string=b"",
                 headers=headers, scheme="https", http_version="1.1"),
            AsyncMock(return_value=dict(type="http.request", body=raw)),
            send,
        )
        return msgs[0]["status"], json.loads(msgs[-1]["body"])

    async def test_demo_session_is_restricted_and_isolated(self):
        verifier_mock = MagicMock()
        verifier_mock.subject.side_effect = PermissionError("Invalid access token")
        with patch("api.runtime_engine", return_value=self.db), \
             patch("api.demo_sessions", return_value=self.demo), \
             patch("state.dependencies.runtime_engine", return_value=self.db), \
             patch("state.auth.verifier", return_value=verifier_mock), \
             patch("state.auth.demo_sessions", return_value=self.demo):
            status, payload = await self.call("/api/v1/demo-session", "POST")
            self.assertEqual(status, 200)
            self.assertTrue(payload["restricted"])
            self.assertEqual(payload["environment"], "test")
            token = payload["access_token"]

            # Band MCP / Supabase Verifier strictly rejects demo tokens.
            verifier = Verifier("https://fixture.supabase.co")
            with self.assertRaises(PermissionError):
                verifier.subject(token)

            # Demo session opens with auto-created starter workspace and tenant isolation.
            st, spaces = await self.call("/api/v1/workspaces", "GET", token=token)
            self.assertEqual(st, 200)
            self.assertEqual(len(spaces), 1)

            # Forged HS256 demo token is rejected.
            bad = jwt.encode({"sub": str(uuid4()), "role": "demo", "scope": "restricted_demo",
                              "iss": DemoSessionManager.ISSUER, "aud": DemoSessionManager.AUDIENCE,
                              "iat": int(time.time()), "exp": int(time.time()) + 60},
                             "x" * 32, algorithm="HS256", headers={"kid": "rm-demo-es256"})
            st_bad, _ = await self.call("/api/v1/workspaces", "GET", token=bad)
            self.assertEqual(st_bad, 401)

            # Real tenant workspace cannot be read by demo actor.
            other = Application(self.db, uuid4())
            other.resolve()
            other_ws = other.create_workspace("Private Real Tenant")
            st_denied, _ = await self.call(f"/api/v1/workspaces/{other_ws}/websites", "GET", token=token)
            self.assertEqual(st_denied, 403)

            # Demo actor cannot elevate or assign memberships.
            demo_app = Application(self.db, self.demo.verify(token))
            with self.assertRaises(PermissionError):
                demo_app.set_member(uuid4(), uuid4(), "admin")

    async def test_workspace_and_website_crud_with_hindsight_cleanup(self):
        verifier_mock = MagicMock()
        verifier_mock.subject.side_effect = PermissionError("Invalid access token")
        with patch("api.runtime_engine", return_value=self.db), \
             patch("api.demo_sessions", return_value=self.demo), \
             patch("state.dependencies.runtime_engine", return_value=self.db), \
             patch("state.auth.verifier", return_value=verifier_mock), \
             patch("state.auth.demo_sessions", return_value=self.demo), \
             patch("state.service.setting", return_value="https://api.hindsight.vectorize.io"), \
             patch("state.service.MemoryService") as mem_cls:
            mem_cls.return_value.delete_test_bank.return_value = True
            _, demo = await self.call("/api/v1/demo-session", "POST")
            tok = demo["access_token"]

            st, ws = await self.call("/api/v1/workspaces", "POST", {"name": "Growth Lab"}, tok)
            self.assertEqual(st, 201)
            wid = ws["id"]

            st, renamed = await self.call(f"/api/v1/workspaces/{wid}", "PATCH", {"name": "Growth Studio"}, tok)
            self.assertEqual(st, 200)
            self.assertEqual(renamed["name"], "Growth Studio")

            # Add site with optional display name; prevent duplicate active registration.
            st, site = await self.call(
                f"/api/v1/workspaces/{wid}/websites",
                "POST",
                {"url": "https://vintagevibeevents.in", "name": "Vintage Vibe Prod"},
                tok,
            )
            self.assertEqual(st, 201)
            sid = site["id"]

            st_dup, _ = await self.call(
                f"/api/v1/workspaces/{wid}/websites",
                "POST",
                {"url": "https://vintagevibeevents.in/"},
                tok,
            )
            self.assertEqual(st_dup, 409)

            # Edit domain + name before any audits exist.
            st, updated = await self.call(
                f"/api/v1/workspaces/{wid}/websites/{sid}",
                "PATCH",
                {"name": "Example Staging", "url": "https://example.com"},
                tok,
            )
            self.assertEqual(st, 200)
            self.assertEqual(updated["domain"], "example.com")
            self.assertEqual(updated["name"], "Example Staging")

            # Record an audit; domain changes must now be blocked while name edits succeed.
            actor_id = self.demo.verify(tok)
            report = json.loads(json.dumps(sample()).replace("acmecloud.io", "example.com"))
            Application(self.db, actor_id).ingest(UUID(wid), UUID(sid), report)
            st_block, _ = await self.call(
                f"/api/v1/workspaces/{wid}/websites/{sid}",
                "PATCH",
                {"url": "https://example.org"},
                tok,
            )
            self.assertEqual(st_block, 409)
            st_label, label_res = await self.call(
                f"/api/v1/workspaces/{wid}/websites/{sid}",
                "PATCH",
                {"name": "Example Locked Domain"},
                tok,
            )
            self.assertEqual(st_label, 200)
            self.assertEqual(label_res["name"], "Example Locked Domain")

            # Summary counts reflect audits before deletion.
            st_sum, summary = await self.call(f"/api/v1/workspaces/{wid}/summary", "GET", token=tok)
            self.assertEqual(st_sum, 200)
            self.assertEqual(summary["websites_count"], 1)
            self.assertEqual(summary["audits_count"], 1)

            # Remove website cleans test bank & allows re-registering domain cleanly.
            st_rm, rm = await self.call(f"/api/v1/workspaces/{wid}/websites/{sid}", "DELETE", token=tok)
            self.assertEqual(st_rm, 200)
            self.assertTrue(rm["removed"])
            self.assertTrue(rm["hindsight_cleaned"])
            mem_cls.return_value.delete_test_bank.assert_called_once()

            st_readd, readded = await self.call(
                f"/api/v1/workspaces/{wid}/websites",
                "POST",
                {"url": "https://example.com"},
                tok,
            )
            self.assertEqual(st_readd, 201)
            self.assertNotEqual(readded["id"], sid)

            # Delete workspace deactivates workspace and websites & cleans remaining test bank.
            st_del, deleted = await self.call(f"/api/v1/workspaces/{wid}", "DELETE", token=tok)
            self.assertEqual(st_del, 200)
            self.assertTrue(deleted["deleted"])
            self.assertEqual(deleted["websites_removed"], 1)
            self.assertEqual(deleted["hindsight_banks_cleaned"], 1)

            st_gone, _ = await self.call(f"/api/v1/workspaces/{wid}/websites", "GET", token=tok)
            self.assertEqual(st_gone, 403)

    def test_memory_service_refuses_deleting_live_bank(self):
        live_scope = MemoryScope("example.com", test_mode=False, workspace_id=uuid4(), website_id=uuid4())
        svc = MemoryService(live_scope, client=MagicMock(), allow_live_writes=False)
        with self.assertRaises(PermissionError):
            svc.delete_test_bank()
