"""Explicit local integration run from backend. Ephemeral ES256 issuer, SQLite and private service token."""
import asyncio
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from uuid import uuid4

import aiohttp
import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends
from fastapi.security import HTTPBearer
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
import uvicorn

from api import app
from state.auth import Verifier, authenticated_user
from state.dependencies import application
from state.models import Base
from state.service import Application

HOSTS = ("www.python.org", "example.com", "example.org")
LOCAL = "127.0.0.1"
ANALYZER = "http://127.0.0.1:8001"
BACKEND = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parents[2]


class LocalIssuer(Verifier):
    """Use the application's full verification logic with a per-run verification key."""
    def __init__(self):
        self.issuer = "urn:rankmemory:local-verification"
        self.private = ec.generate_private_key(ec.SECP256R1())
        self.keys = self

    def get_signing_key(self, kid):
        if kid != "local":
            raise ValueError()
        return jwt.PyJWK.from_json(jwt.algorithms.ECAlgorithm.to_jwk(self.private.public_key()))

    def issue(self, actor):
        now = int(time.time())
        return jwt.encode(dict(iss=self.issuer, sub=str(actor), aud="authenticated", role="authenticated",
                               iat=now, exp=now + 300), self.private, algorithm="ES256", headers={"kid": "local"})


async def check(session, path, method="GET", bearer=None, expected=200, body=None):
    headers = {"Authorization": "Bearer " + bearer} if bearer else {}
    async with session.request(method, path, headers=headers, json=body, allow_redirects=False) as response:
        result = await response.json()
        if response.status != expected:
            print("Unexpected HTTP", response.status, result.get("error_code", "unknown"), flush=True)
            raise RuntimeError()
        return result


async def verify(proc, token, sock):
    db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(db)
    client = Application(db, uuid4())
    client.resolve()
    workspace = client.create_workspace("Analyzer verification")
    issuer = LocalIssuer()
    bearer = issuer.issue(client.actor)

    def local_subject(credentials=Depends(HTTPBearer(auto_error=False))):
        if credentials:
            try:
                return issuer.subject(credentials.credentials)
            except PermissionError:
                pass
        from fastapi import HTTPException
        raise HTTPException(401)

    def isolated(subject=Depends(local_subject)):
        local = Application(db, subject)
        local.resolve()
        return local

    app.dependency_overrides[application] = isolated
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        async with aiohttp.ClientSession(trust_env=False) as session:
            async with asyncio.timeout(25):
                while True:
                    if proc.poll() is not None or task.done():
                        raise RuntimeError()
                    try:
                        if server.started:
                            await check(session, ANALYZER + "/health", expected=401)
                            await check(session, ANALYZER + "/health", bearer=token)
                            break
                    except aiohttp.ClientConnectorError:
                        pass
                    await asyncio.sleep(0.2)
            if proc.poll() is not None:
                raise RuntimeError()
            await check(session, ANALYZER + "/api/v1/audit", "POST", "invalid", 401, {})
            await check(session, ANALYZER + "/api/v1/audit", "POST", token, 400,
                        {"target_url": "https://127.0.0.1"})
            print("Analyzer auth and blocked target passed", flush=True)
            audits = []
            for domain in HOSTS:
                os.environ["RM_AUDIT_TARGET"] = "https://" + domain
                site = client.register(workspace, os.environ["RM_AUDIT_TARGET"])
                path = f"{BACKEND}/api/v1/workspaces/{workspace}/websites/{site}/audits"
                await check(session, path, "POST", "invalid", 401)
                score = await check(session, path, "POST", bearer, body={"max_pages": 2})
                path += "/" + score["audit_id"]
                if (score != await check(session, path, bearer=bearer) or score["adapter"] != "real"
                        or score["environment"] != "test" or score["schema_version"] != "1.1.1"
                        or score["domain"] != domain or score["citations"]["citation_rate"] is not None):
                    raise RuntimeError()
                print(domain, "pages", score["pages_crawled"], "score", score["seo_score"],
                      "issues", len(score["issues"]), "warnings", len(score["warnings"]), flush=True)
                audits.append((path, score))
            path, score = max(audits, key=lambda pair: len(pair[1]["issues"]))
            os.environ["RM_AUDIT_TARGET"] = "https://" + score["domain"]
            plan = await check(session, path + "/recommendations", "POST", bearer, body={"history": "none"})
            if (not plan["actions"] or plan["selected"] or plan["digest"] != score["digest"]
                    or plan["version"] != "groq-v1" or plan["audit_id"] != score["audit_id"]
                    or [(a["finding"]["id"], a["finding"]["page"]) for a in plan["actions"]]
                    != [(i["issue_id"], i["affected_url"]) for i in score["issues"]]):
                raise RuntimeError()
            print(score["domain"], plan["model"], len(plan["actions"]), "verified actions",
                  plan["elapsed_ms"], "ms", flush=True)
    finally:
        server.should_exit = True
        await task
        app.dependency_overrides.clear()
        db.dispose()


def main():
    os.environ.update(DATABASE_URL="", MIGRATION_DATABASE_URL="")
    token = secrets.token_urlsafe(48)
    os.environ.update(RM_DEV_LOOPBACK="1", RM_AUDIT_ORIGIN=ANALYZER, RM_AUDIT_TOKEN=token,
                      RM_AUDIT_MODE="real", RM_PREVIEW_MODE="groq")
    env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP") if k in os.environ}
    env.update(RM_AUDIT_TOKEN=token, RM_ANALYZER_HOSTS=",".join(HOSTS),
               PYTHONPATH=str(ROOT / "backend"))
    with socket.socket() as sock:
        sock.bind((LOCAL, 8000))
        proc = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "analyzer.api:app",
                                 "--host", LOCAL, "--port", "8001", "--no-access-log",
                                 "--log-level", "error"], cwd=ROOT, env=env)
        try:
            asyncio.run(verify(proc, token, sock))
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
