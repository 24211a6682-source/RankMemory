"""Private Website Intelligence v1.1.0 boundary. No redirects, retries or fallback."""
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import aiohttp
from pydantic import BaseModel, ConfigDict, Field

from services.analysis_validator import validate_analysis
from services.identity import url_domain

LIMIT = 2 * 1024 * 1024
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/sample_analysis.json"


class Options(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    max_pages: int = Field(default=2, ge=1, le=3)
    include_citations: bool = False
    include_performance: bool = False


class Failure(Exception):
    def __init__(self, status=502, code="invalid_producer_response"):
        self.status, self.code = status, code
        super().__init__(code)


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def decode(raw):
    if len(raw) > LIMIT:
        raise Failure()
    result = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    if not isinstance(result, dict):
        raise Failure()
    # Reject non-finite numbers, unpaired surrogates and PostgreSQL-invalid NULs.
    encoded = json.dumps(result, ensure_ascii=False, allow_nan=False).encode()
    if b"\\u0000" in encoded:
        raise Failure()
    return result


class Producer:
    mode: str

    async def _request(self, path, body):
        raise NotImplementedError

    async def request(self, path, body=None, seconds=3):
        try:
            async with asyncio.timeout(seconds):
                raw = await self._request(path, body)
            return decode(raw)
        except TimeoutError:
            raise Failure(504, "audit_timeout") from None
        except (aiohttp.ClientError, OSError):
            raise Failure(503, "producer_unavailable") from None
        except (ValueError, RecursionError, OverflowError):
            raise Failure() from None

    async def health(self):
        info = await self.request("/health")
        if info.get("status") != "ok" or info.get("schema_version") != "1.1.0":
            raise Failure(503, "incompatible_producer")
        return info

    async def audit(self, domain: str, options: Options):
        target = "https://" + domain
        seconds = 45 if options.include_citations or options.include_performance else 15
        body = dict(target_url=target, competitor_urls=[], use_playwright_fallback=False,
                    **options.model_dump())
        try:
            async with asyncio.timeout(seconds):
                await self.health()
                report = await self.request("/api/v1/audit", body, seconds)
        except TimeoutError:
            raise Failure(504, "audit_timeout") from None
        try:
            check = await asyncio.to_thread(validate_analysis, report)
            if (check.domain != domain or report["target_url"] not in (target, target + "/")
                    or report["crawl_summary"]["pages_crawled"] > options.max_pages
                    or not any(200 <= p["status_code"] < 300 for p in report["pages"])
                    or not any(s["status"] == "success" for s in report["data_sources"])
                    or any(urlsplit(p["url"]).port not in (None, 443)
                           or urlsplit(p["url"]).scheme != "https" for p in report["pages"])):
                raise Failure()
        except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
            raise Failure() from None
        return report


class FixtureProducer(Producer):
    mode = "mock"

    async def _request(self, path, body):
        if path == "/health":
            return b'{"status":"ok","schema_version":"1.1.0"}'
        if body["target_url"] != "https://acmecloud.io" or body["max_pages"] < 2:
            raise Failure(422, "fixture_not_available")
        return await asyncio.to_thread(FIXTURE.read_bytes)


class HttpProducer(Producer):
    mode = "real"

    def __init__(self, origin: str, token: str):
        try:
            if origin != "https://" + url_domain(origin) or not token or not token.isprintable():
                raise ValueError
        except ValueError:
            raise Failure(503, "producer_configuration") from None
        self.origin, self._token = origin, token

    async def _request(self, path, body):
        headers = {"Authorization": "Bearer " + self._token, "Accept-Encoding": "identity",
                   "X-Request-ID": str(uuid4())}
        async with aiohttp.ClientSession(trust_env=False, auto_decompress=False) as session:
            async with session.request("GET" if body is None else "POST", self.origin + path,
                                       headers=headers, json=body, allow_redirects=False) as response:
                if response.status != 200:
                    errors = {400: "blocked_target", 422: "no_usable_sources",
                              409: "producer_conflict", 429: "producer_rate_limited",
                              503: "producer_unavailable", 504: "audit_timeout"}
                    if body is not None and response.status in errors:
                        raise Failure(response.status, errors[response.status])
                    raise Failure(502, "producer_error")
                if (response.content_type != "application/json"
                        or response.headers.get("Content-Encoding", "identity") != "identity"
                        or (response.content_length or 0) > LIMIT):
                    raise Failure()
                data = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    if len(data) + len(chunk) > LIMIT:
                        raise Failure()
                    data.extend(chunk)
                return data


def configured() -> Producer:
    mode = os.getenv("RM_AUDIT_MODE", "mock")
    if mode == "mock":
        return FixtureProducer()
    if mode == "real":
        return HttpProducer(os.getenv("RM_AUDIT_ORIGIN", ""), os.getenv("RM_AUDIT_TOKEN", ""))
    raise Failure(503, "producer_configuration")
