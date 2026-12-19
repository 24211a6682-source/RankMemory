import asyncio
import json
import os
import secrets

import aiohttp
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from services.identity import url_domain
from .crawl import Blocked, target
from .report import audit
from .quick import scan


def authenticate(request: Request):
    secret = os.environ.get("RM_AUDIT_TOKEN", "")
    if len(secret) < 32 or not secrets.compare_digest(
            request.headers.get("authorization", "").encode(), ("Bearer " + secret).encode()):
        raise HTTPException(401, "Authentication required")


app = FastAPI(openapi_url=None, dependencies=[Depends(authenticate)])
slots = asyncio.Semaphore(2)


class Job(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    target_url: str
    max_pages: int = Field(default=2, ge=1, le=3)
    competitor_urls: list[str] = Field(default_factory=list, max_length=0)
    include_citations: bool = False
    include_performance: bool = False
    use_playwright_fallback: bool = False


@app.get("/health")
async def health():
    return {"status": "ok", "schema_version": "1.1.1"}


class QuickJob(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    target_url: str = Field(max_length=300)


@app.post("/api/v1/quick/scan")
@app.post("/api/v1/quick/fix-pack")
async def quick(request: Request):
    try:
        raw = bytearray()
        async with asyncio.timeout(3):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 4096:
                    raise HTTPException(413)
                raw.extend(chunk)
        job = QuickJob.model_validate_json(raw)
        domain = url_domain(job.target_url)
        target(job.target_url, domain)
        if job.target_url != "https://" + domain:
            raise Blocked()
        if slots.locked():
            raise HTTPException(429, "BUSY")
        async with slots, asyncio.timeout(12):
            result = await scan(domain, request.url.path.endswith("/fix-pack"))
            if len(json.dumps(result).encode()) > 2 * 1024 * 1024:
                raise ValueError()
            return result
    except TimeoutError:
        raise HTTPException(504, "AUDIT_TIMEOUT") from None
    except (Blocked, ValidationError):
        raise HTTPException(400, "INVALID_OR_BLOCKED_URL") from None
    except (ValueError, KeyError, OSError, aiohttp.ClientError, RecursionError):
        raise HTTPException(422, "NO_USABLE_SOURCES") from None


@app.post("/api/v1/audit")
async def run(request: Request):
    try:
        raw = bytearray()
        async with asyncio.timeout(3):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 4096:
                    raise HTTPException(413)
                raw.extend(chunk)
        job = Job.model_validate_json(raw)
        domain = url_domain(job.target_url)
        target(job.target_url, domain)
        if job.target_url != "https://" + domain or job.use_playwright_fallback:
            raise Blocked()
    except (ValidationError, ValueError, TimeoutError):
        raise HTTPException(400, "INVALID_OR_BLOCKED_URL") from None
    if slots.locked():
        raise HTTPException(429, "BUSY")
    try:
        async with slots, asyncio.timeout(12):
            report = await audit(domain, job.max_pages)
            if len(json.dumps(report).encode()) > 2 * 1024 * 1024:
                raise ValueError()
            return report
    except TimeoutError:
        raise HTTPException(504, "AUDIT_TIMEOUT") from None
    except Blocked:
        raise HTTPException(400, "INVALID_OR_BLOCKED_URL") from None
    except (ValueError, KeyError, OSError, aiohttp.ClientError, RecursionError):
        raise HTTPException(422, "NO_USABLE_SOURCES") from None
