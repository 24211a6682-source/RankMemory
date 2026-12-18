"""Phase 11 deployment tests: health checks, restricted CORS, CA PEM prep and MCP HTTPS origins."""
import asyncio
import json
import os
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI

from api import app, configure_cors, parse_cors_origins
from band_mcp import origin as mcp_origin
from start import _prepare_ca_file, _stop_analyzer
import subprocess


class DeploymentTests(unittest.IsolatedAsyncioTestCase):
    def test_render_model_settings_load(self):
        from llm.config import Settings
        root = Path(__file__).resolve().parents[2]
        lines = (root / "render.yaml").read_text().splitlines()
        env = {line.split()[-1]: lines[i + 1].split()[-1].strip('"')
               for i, line in enumerate(lines) if line.strip().startswith("- key: LLM_")}
        with patch.dict(os.environ, env, clear=True):
            config = Settings.load(root / "unused.env")
        self.assertEqual(config.primary.provider, "groq")
        self.assertIsNone(config.fallback)

    def test_analyzer_shutdown_reaps_stuck_process(self):
        proc = MagicMock()
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired("uvicorn", 10), 0]
        _stop_analyzer(proc)
        proc.terminate.assert_called_once()
        proc.kill.assert_called_once()
        self.assertEqual(proc.wait.call_count, 2)

    def test_image_includes_dashboard_assets(self):
        root = Path(__file__).resolve().parents[2]
        dockerfile = (root / "Dockerfile").read_text()
        for name in ("preview.html", "preview.js", "learning.json", "learning-initial.json"):
            self.assertIn("frontend/" + name, dockerfile)
            self.assertTrue((root / "frontend" / name).is_file())

    async def call(self, path, method="GET", headers=None):
        msgs = []
        raw_headers = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]

        async def send(msg):
            msgs.append(msg)

        await app(
            dict(type="http", method=method, path=path, query_string=b"",
                 headers=raw_headers, scheme="https", http_version="1.1"),
            AsyncMock(return_value=dict(type="http.request", body=b"")),
            send,
        )
        return msgs[0]["status"], dict(msgs[0].get("headers", [])), json.loads(msgs[-1]["body"])

    def test_cors_origin_validation(self):
        self.assertEqual(parse_cors_origins("https://rankmemory.vercel.app/"), ["https://rankmemory.vercel.app"])
        for bad in ("*", "http://rankmemory.vercel.app", "https://user:pass@site.test",
                    "https://site.test/path", "https://site.test?x=1", "http://localhost:5173"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_cors_origins(bad)
        with patch.dict(os.environ, RM_DEV_CORS="1"):
            self.assertEqual(parse_cors_origins("http://localhost:5173"), ["http://localhost:5173"])

    async def test_cors_middleware_allows_only_configured_origin(self):
        test_app = FastAPI()
        configure_cors(test_app, "https://rankmemory.vercel.app")

        @test_app.get("/health")
        def ok():
            return {"status": "ok"}

        async def call_cors(origin_hdr):
            msgs = []
            async def send(m):
                msgs.append(m)
            await test_app(
                dict(type="http", method="OPTIONS", path="/health", query_string=b"",
                     headers=[(b"origin", origin_hdr.encode()),
                              (b"access-control-request-method", b"GET"),
                              (b"access-control-request-headers", b"authorization")],
                     scheme="https", http_version="1.1"),
                AsyncMock(return_value=dict(type="http.request", body=b"")),
                send,
            )
            return msgs[0]["status"], {k.decode(): v.decode() for k, v in msgs[0].get("headers", [])}

        status, hdrs = await call_cors("https://rankmemory.vercel.app")
        self.assertEqual(status, 200)
        self.assertEqual(hdrs.get("access-control-allow-origin"), "https://rankmemory.vercel.app")
        self.assertNotIn("access-control-allow-credentials", hdrs)
        status_bad, hdrs_bad = await call_cors("https://evil.example")
        self.assertEqual(status_bad, 400)
        self.assertNotIn("access-control-allow-origin", hdrs_bad)

    async def test_health_and_readiness(self):
        status, _, body = await self.call("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["service"], "rankmemory-api")

        # Readiness fails closed without leaking internal errors.
        with patch("api.runtime_engine", side_effect=RuntimeError("secret-db-dsn")):
            status, _, body = await self.call("/health/ready")
            self.assertEqual(status, 503)
            self.assertEqual(body, {"status": "unavailable", "error_code": "service_unready"})
            self.assertNotIn("secret-db-dsn", str(body))

        fake_engine = MagicMock()
        with patch("api.runtime_engine", return_value=fake_engine), \
             patch("api.setting", return_value="https://api.hindsight.ai"), \
             patch.dict(os.environ, RM_AUDIT_MODE="mock"):
            status, _, body = await self.call("/health/ready")
            self.assertEqual(status, 200)
            self.assertEqual(body["status"], "ready")

    def test_ca_pem_preparation_and_mcp_https_origin(self):
        with patch.dict(os.environ, {"DATABASE_CA_PEM": "line1\\nline2"}, clear=False):
            os.environ.pop("DATABASE_CA_FILE", None)
            _prepare_ca_file()
            created = Path(os.environ["DATABASE_CA_FILE"])
            self.addCleanup(lambda: created.unlink(missing_ok=True))
            self.assertEqual(created.read_text(encoding="utf-8"), "line1\nline2")
        self.assertEqual(mcp_origin("https://rankmemory-api.onrender.com/"), "https://rankmemory-api.onrender.com")
        for bad in ("http://rankmemory-api.onrender.com", "https://rankmemory-api.onrender.com/api"):
            with self.assertRaises(ValueError):
                mcp_origin(bad)
