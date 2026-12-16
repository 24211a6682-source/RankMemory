"""Bounded OpenAI-compatible HTTP transport. No redirects, cookies or ambient proxies."""
import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from llm.config import BASE, Provider, Settings
from llm.types import Failure

MAX_BYTES = 4 * 1024 * 1024


def retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        if value.replace(".", "", 1).isdecimal():
            return float(value)
        return max(0.0, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


def check_status(status: int, header: str | None) -> None:
    if status == 200:
        return
    code = {401: "authentication", 403: "forbidden", 404: "not_found", 408: "timeout",
            429: "rate_limit", 500: "unavailable", 502: "unavailable", 503: "unavailable",
            504: "unavailable"}.get(status, "request_rejected")
    raise Failure(code, status, retry_after(header))


def decode(raw: str | bytes) -> Any:
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError
        return obj
    try:
        obj = json.loads(raw, object_pairs_hook=unique)
        json.dumps(obj, allow_nan=False)
        return obj
    except (ValueError, RecursionError, OverflowError):
        pass
    raise Failure("invalid_json")


class Transport:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.session: aiohttp.ClientSession | None = None

    async def close(self) -> None:
        if self.session:
            await self.session.close()
            self.session = None

    @asynccontextmanager
    async def request(self, provider: Provider, payload: dict | None) -> AsyncIterator[aiohttp.ClientResponse]:
        key = self.settings.credential(provider)
        if key is None:
            raise Failure("missing_credential")
        if self.session is None:
            self.session = aiohttp.ClientSession(
                trust_env=False, cookie_jar=aiohttp.DummyCookieJar(),
                timeout=aiohttp.ClientTimeout(total=self.settings.timeout)
            )
        catalog = payload is None
        url = BASE[provider] + ("/models" if catalog else "/chat/completions")
        try:
            async with self.session.request(
                "GET" if catalog else "POST", url, json=payload, allow_redirects=False,
                headers={"Authorization": f"Bearer {key}"},
            ) as response:
                check_status(response.status, response.headers.get("Retry-After"))
                yield response
                return
        except (asyncio.TimeoutError, TimeoutError):
            error = Failure("timeout")
        except aiohttp.ClientSSLError:
            error = Failure("tls")
        except aiohttp.ClientError:
            error = Failure("network")
        raise error

    async def send(self, provider: Provider, payload: dict | None) -> dict:
        async with self.request(provider, payload) as response:
            data = bytearray()
            async for part in response.content.iter_chunked(65536):
                data.extend(part)
                if len(data) > MAX_BYTES:
                    raise Failure("response_too_large")
            result = decode(data)
            if not isinstance(result, dict):
                raise Failure("malformed_response")
            return result

    async def stream(self, provider: Provider, payload: dict) -> AsyncIterator[dict]:
        async with self.request(provider, payload) as response:
            size = 0
            async for line in response.content:
                size += len(line)
                if size > MAX_BYTES:
                    raise Failure("response_too_large")
                if not line.strip() or line.startswith(b":"):
                    continue
                if not line.startswith(b"data:"):
                    raise Failure("malformed_stream")
                body = line[5:].strip()
                if body == b"[DONE]":
                    return
                obj = decode(body)
                if not isinstance(obj, dict):
                    raise Failure("malformed_stream")
                yield obj
        raise Failure("incomplete_stream")
