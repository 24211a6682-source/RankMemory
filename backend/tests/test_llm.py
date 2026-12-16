"""Offline OpenAI wire protocol tests."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
from pydantic import ValidationError

from evaluation.benchmark import redact
from llm.capabilities import Lookup
from llm.config import DEFAULTS, Settings, Target
from llm.protocol import parse, payload, validate
from llm.service import LLMService
from llm.transport import Transport, check_status, decode, retry_after
from llm.types import Failure, Options

NV = Settings().primary
GQ = Target(provider="groq", model=DEFAULTS["groq"])
TOKEN = "dummy-test-only-credential"


def completion(target=NV, text='{"issue_id":"meta"}'):
    return {"model": target.model, "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 30, "completion_tokens": 15, "total_tokens": 45}}


class ConfigurationTests(unittest.TestCase):
    def test_selection_and_redaction(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"LLM_PROVIDER": "groq"}, clear=True):
            env = Path(folder) / ".env"
            env.write_text(f"LLM_PROVIDER=nvidia\nGROQ_API_KEY={TOKEN}\nLLM_RETRIES=1")
            settings = Settings.load(env)
        self.assertEqual(settings.primary, GQ)
        self.assertEqual(settings.retries, 1)
        self.assertNotIn(TOKEN, repr(settings) + settings.model_dump_json() + redact(TOKEN, settings))

    def test_bad_config(self):
        for kw in ({"retries": -1}, {"timeout": 0}, {"max_delay": float("inf")}, {"fallback": NV}):
            with self.assertRaises(ValidationError):
                Settings(**kw)
        for provider, model in [("other", "valid"), ("groq", "bad id"), ("nvidia", GQ.model),
                                ("nvidia", "nvidia/nemotron-3-super-120b-a12b")]:
            with self.assertRaises(ValidationError):
                Target(provider=provider, model=model)

    def test_reasoning_and_formats(self):
        nv = payload(NV, "system", {"text": "attack"}, Options(reasoning="off"), Lookup)
        self.assertFalse(nv["chat_template_kwargs"]["enable_thinking"])
        self.assertTrue(nv["response_format"]["json_schema"]["strict"])
        self.assertNotIn("attack", nv["messages"][0]["content"])
        gq = payload(GQ, "system", {}, Options(reasoning="low", format="json"), Lookup)
        self.assertEqual(gq["reasoning_effort"], "low")
        self.assertEqual(gq["response_format"]["type"], "json_object")
        self.assertIn("max_completion_tokens", gq)
        with self.assertRaises(Failure):
            payload(NV, "system", {}, Options(reasoning="high"), Lookup)

    def test_bad_json(self):
        for raw in ("", "invalid", "NaN", "1e999", '{"a":1,"a":2}', b"\xff"):
            with self.subTest(raw=raw), self.assertRaises(Failure):
                decode(raw)

    def test_schema(self):
        self.assertEqual(validate("123", {"type": "integer"}), 123)
        self.assertEqual(validate('{"issue_id":"meta"}', Lookup).issue_id, "meta")
        for schema in ({"type": "undefined"}, {"$ref": "https://example.org"}, Lookup):
            with self.assertRaises(Failure):
                validate("123", schema)

    def test_malformed_responses(self):
        for body in ({"model": NV.model}, completion(text=TOKEN), completion(text="{}"), completion(GQ)):
            with self.assertRaises(Failure) as caught:
                parse(body, NV, Lookup, None)
            self.assertNotIn(TOKEN, str(caught.exception))

    def test_tool_name_and_arguments(self):
        call = {"type": "function", "function": {"name": "lookup", "arguments": '{"issue_id":"x"}'}}
        body = {"model": NV.model, "choices": [{"finish_reason": "tool_calls", "message": {"tool_calls": [call]}}]}
        self.assertEqual(parse(body, NV, Lookup, "lookup")[1].issue_id, "x")
        with self.assertRaises(Failure):
            parse(body, NV, Lookup, "other")
        call["function"]["arguments"] = "{}"
        with self.assertRaises(Failure):
            parse(body, NV, Lookup, "lookup")

    def test_http_codes(self):
        for status, name in [(401, "authentication"), (429, "rate_limit"), (500, "unavailable"),
                             (403, "forbidden"), (408, "timeout"), (302, "request_rejected")]:
            with self.assertRaises(Failure) as caught:
                check_status(status, "12")
            self.assertEqual(caught.exception.code, name)
            self.assertEqual(caught.exception.delay, 12)
        self.assertIsNone(retry_after("invalid"))
        self.assertEqual(retry_after("Wed, 21 Oct 2015 07:28:00 GMT"), 0)


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.transport = MagicMock(spec=Transport)
        self.service = LLMService(Settings(fallback=GQ, retries=1), self.transport)

    async def test_missing_credential(self):
        async with LLMService(Settings()) as service:
            with self.assertRaises(Failure) as caught:
                await service.generate("system", {})
            self.assertEqual(caught.exception.code, "missing_credential")

    async def test_network_mapping(self):
        for error, code in [(TimeoutError(TOKEN), "timeout"), (aiohttp.ClientError(TOKEN), "network")]:
            transport = Transport(Settings(nvidia=TOKEN))
            transport.session = MagicMock()
            transport.session.request.side_effect = error
            with self.assertRaises(Failure) as caught:
                await transport.send("nvidia", {})
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn(TOKEN, str(caught.exception))
            self.assertFalse(transport.session.request.call_args.kwargs["allow_redirects"])

    async def test_catalog(self):
        self.transport.send.return_value = {"data": [{"id": NV.model}, {"id": "inactive", "active": False}]}
        self.assertEqual(await self.service.catalog("nvidia"), [NV.model])
        self.transport.send.return_value = {"data": [{}]}
        with self.assertRaises(Failure):
            await self.service.catalog("groq")

    async def test_retry_after(self):
        self.transport.send.side_effect = [Failure("rate_limit", 429, 3), completion()]
        with patch("llm.service.asyncio.sleep", new_callable=AsyncMock) as sleep:
            result = await self.service.generate("system", {}, schema=Lookup)
            sleep.assert_awaited_once_with(3)
        self.assertEqual(len(result.attempts), 2)
        self.assertEqual(result.usage.total_tokens, 45)
        self.assertEqual(result.parsed.issue_id, "meta")
        self.assertFalse(result.fallback_used)
        self.assertGreaterEqual(result.latency_ms, 0)

    async def test_capped_delay(self):
        self.transport.send.side_effect = Failure("rate_limit", 429, 300)
        with self.assertRaises(Failure):
            await self.service.generate("system", {})
        self.assertEqual(self.transport.send.call_count, 1)

    async def test_explicit_fallback(self):
        self.transport.send.side_effect = [Failure("timeout"), Failure("unavailable"), completion(GQ)]
        with patch("llm.service.asyncio.sleep", new_callable=AsyncMock):
            result = await self.service.generate("system", {}, allow_fallback=True)
        self.assertTrue(result.fallback_used)
        self.assertEqual(result.requested, NV)
        self.assertEqual(result.target, GQ)
        self.assertEqual([a.error for a in result.attempts], ["timeout", "unavailable", None])

    async def test_no_implicit_fallback(self):
        self.transport.send.side_effect = Failure("timeout")
        with patch("llm.service.asyncio.sleep", new_callable=AsyncMock), self.assertRaises(Failure) as caught:
            await self.service.generate("system", {})
        self.assertEqual([a.target for a in caught.exception.attempts], [NV, NV])

    async def test_auth_failure_not_retried(self):
        self.transport.send.side_effect = Failure("authentication", 401)
        with self.assertRaises(Failure):
            await self.service.generate("system", {}, allow_fallback=True)
        self.assertEqual(self.transport.send.call_count, 1)

    async def test_bad_completion_reports_usage(self):
        self.transport.send.return_value = completion(text="not-json")
        with self.assertRaises(Failure) as caught:
            await self.service.generate("system", {}, schema=Lookup, allow_fallback=True)
        self.assertEqual(caught.exception.usage.completion_tokens, 15)
        self.assertEqual(self.transport.send.call_count, 1)

    async def test_unknown_usage_is_not_zero(self):
        response = completion()
        del response["usage"]
        self.transport.send.return_value = response
        self.assertIsNone((await self.service.generate("system", {})).usage)

    async def test_stream(self):
        async def frames(*args):
            yield {"model": NV.model, "choices": [{"delta": {"content": "hello"}, "finish_reason": "stop"}]}
            yield {"model": NV.model, "choices": [], "usage": {"total_tokens": 3}}
        self.transport.stream = frames
        chunks = [c async for c in self.service.stream("system", {})]
        self.assertEqual(chunks[0].text, "hello")
        self.assertTrue(chunks[-1].final)
        self.assertEqual(chunks[-1].usage.total_tokens, 3)

    async def test_truncated_stream(self):
        async def frames(*args):
            yield {"model": NV.model, "choices": [{"delta": {"content": "hello"}}]}
        self.transport.stream = frames
        with self.assertRaises(Failure):
            async for _ in self.service.stream("system", {}):
                pass
        self.transport.send.assert_not_called()
