"""Shared async OpenAI-compatible client with opt-in transient fallback."""
import asyncio
import random
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Self

from llm.config import DEFAULTS, MODEL_ID, Provider, Settings, Target
from llm.protocol import Schema, parse, payload, usage
from llm.transport import Transport
from llm.types import Attempt, Chunk, Failure, Options, Result


def elapsed(start: float) -> float:
    return round((perf_counter() - start) * 1000, 2)


class LLMService:
    def __init__(self, settings: Settings, transport: Transport | None = None) -> None:
        self.settings = settings
        self.transport = transport or Transport(settings)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args) -> None:
        await self.transport.close()

    async def _send(self, target: Target, body: dict | None, attempts: list[Attempt]) -> dict:
        for index in range(self.settings.retries + 1):
            start = perf_counter()
            try:
                response = await self.transport.send(target.provider, body)
            except Failure as error:
                attempts.append(Attempt(target=target, elapsed_ms=elapsed(start),
                                        error=error.code, status=error.status))
                delay = max(error.delay or 0, min(self.settings.max_delay, random.uniform(0.5, 1) * 2**index))
                if not error.transient or index == self.settings.retries or delay > self.settings.max_delay:
                    error.attempts = tuple(attempts)
                    raise
                await asyncio.sleep(delay)
            else:
                attempts.append(Attempt(target=target, elapsed_ms=elapsed(start), status=200))
                return response
        raise AssertionError("Invalid retry configuration")

    async def catalog(self, provider: Provider) -> list[str]:
        # The catalog is provider-wide. A target here labels retry diagnostics only.
        result = await self._send(Target(provider=provider, model=DEFAULTS[provider]), None, [])
        rows = result.get("data")
        if not isinstance(rows, list):
            raise Failure("malformed_catalog")
        ids = set()
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                raise Failure("malformed_catalog")
            if MODEL_ID.fullmatch(row["id"]) and row.get("active") is not False:
                ids.add(row["id"])
        return sorted(ids)

    async def generate(self, system: str, data: dict, *, target: Target | None = None,
                       schema: Schema | None = None, options: Options = Options(),
                       tool: str | None = None, allow_fallback: bool = False) -> Result:
        start = perf_counter()
        primary = target or self.settings.primary
        targets = [primary]
        fallback = self.settings.fallback
        if allow_fallback and fallback and primary != fallback:
            targets.append(fallback)
        attempts: list[Attempt] = []
        for selected in targets:
            measured = None
            try:
                body = payload(selected, system, data, options, schema, tool)
                response = await self._send(selected, body, attempts)
                measured = usage(response)
                text, parsed = parse(response, selected, schema, tool)
            except Failure as error:
                error.usage = measured
                error.attempts = tuple(attempts)
                if selected == targets[-1] or not error.transient:
                    raise
                continue
            return Result(target=selected, requested=primary, content=text, parsed=parsed,
                          usage=measured, attempts=tuple(attempts), latency_ms=elapsed(start),
                          fallback_used=primary != selected, tool_name=tool)
        raise AssertionError("Missing primary target")

    async def stream(self, system: str, data: dict, *, target: Target | None = None,
                     options: Options = Options()) -> AsyncIterator[Chunk]:
        """Plain text only. Never replay partial text or change models midstream."""
        selected = target or self.settings.primary
        body = payload(selected, system, data, options, None, stream=True)
        start = perf_counter()
        measured = None
        stopped = emitted = False
        async for frame in self.transport.stream(selected.provider, body):
            if frame.get("model") != selected.model:
                raise Failure("model_mismatch")
            measured = usage(frame) or measured
            choices = frame.get("choices")
            if choices == [] and measured:
                continue
            try:
                choice, = choices
                delta = choice["delta"]
                if stopped or delta.get("tool_calls") or choice.get("finish_reason") not in (None, "stop"):
                    raise Failure("incomplete_stream")
                stopped = choice.get("finish_reason") == "stop"
                text = delta.get("content") or ""
                if not isinstance(text, str):
                    raise Failure("malformed_stream")
                if text:
                    emitted = True
                    yield Chunk(target=selected, text=text, latency_ms=elapsed(start))
            except (ValueError, TypeError, AttributeError, KeyError):
                raise Failure("malformed_stream") from None
        if not stopped or not emitted:
            raise Failure("incomplete_stream")
        yield Chunk(target=selected, usage=measured, latency_ms=elapsed(start), final=True)
