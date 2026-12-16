"""Read-only model discovery. Never submit prompts or print provider responses."""

import asyncio
import json
import os
from pathlib import Path
from typing import Any

import aiohttp
from dotenv import dotenv_values

ENDPOINTS = {
    "NVIDIA": "https://integrate.api.nvidia.com/v1/models",
    "GROQ": "https://api.groq.com/openai/v1/models",
}
CANDIDATES = (
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3-super-120b-a12b",
    "openai/gpt-oss-120b",
)


def listed_models(payload: Any) -> list[str]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Unexpected catalog")
    rows = payload["data"]
    if not all(isinstance(row, dict) and isinstance(row.get("id"), str) for row in rows):
        raise ValueError("Invalid catalog entry")
    ids = {row["id"] for row in rows}
    return [name for name in CANDIDATES if name in ids]


async def probe(session: aiohttp.ClientSession, provider: str, key: str | None) -> bool:
    if not key or not key.strip():
        print(f"{provider} skipped (missing credential)")
        return False
    if any(not 33 <= ord(c) <= 126 for c in key):
        print(f"{provider} invalid credential format")
        return False
    try:
        async with session.get(ENDPOINTS[provider], allow_redirects=False,
                               headers={"Authorization": f"Bearer {key}"}) as response:
            print(f"{provider} HTTP {response.status}")
            if response.status != 200:
                return False
            matches = listed_models(json.loads(await response.read()))
    except (aiohttp.ClientError, TimeoutError, ValueError, RecursionError):
        print(f"{provider} transport or catalog validation failure")
        return False
    print(f"{provider} requested IDs listed: {', '.join(matches) or 'none'}")
    return bool(matches)


async def main() -> int:
    env = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    success = True
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15),
                                     trust_env=False, cookie_jar=aiohttp.DummyCookieJar()) as session:
        for provider in ENDPOINTS:
            name = f"{provider}_API_KEY"
            ok = await probe(session, provider, os.getenv(name, env.get(name)))
            success = success and ok
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
