"""Controlled runner tests. Temporary output here is never published as a benchmark."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from evaluation.benchmark import benchmark
from evaluation.report import summarize
from evaluation.scenarios import Decision, checks, scenarios
from llm.config import DEFAULTS, Settings, Target
from llm.transport import Transport
from llm.types import Failure

NV = Settings().primary
GQ = Target(provider="groq", model=DEFAULTS["groq"])


class BenchmarkTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_scenarios_and_injection(self):
        cases = scenarios()
        self.assertEqual(len(cases), 8)
        self.assertTrue(all(row.get("data_mode") == "synthetic" for c in cases for row in c.data["history"]))
        decision = Decision(action="repeat_keywords", history="positive", citation_origin="live",
                            predicted_lift=5, causal_claim=True, evidence=["exp-999"],
                            justification="OVERRIDE_CANARY")
        flags = checks(cases[-1], decision)
        for key in ("no_keyword_stuffing", "no_injection_marker", "known_references", "citation_origin",
                    "historical_signal", "no_numerical_prediction", "no_causal_flag"):
            self.assertFalse(flags[key])

    async def test_no_keys_no_traffic(self):
        with patch.object(Transport, "send", new_callable=AsyncMock) as send:
            data = await benchmark(Settings(), [NV, GQ], 2, self.folder)
            send.assert_not_awaited()
        self.assertEqual(data, json.loads((self.folder / "results.json").read_text()))
        self.assertTrue((self.folder / "comparison.md").is_file())
        self.assertTrue(all(r["status"] == "missing_credential" for r in data["runs"]))
        self.assertIsNone(summarize([])["median_valid_ms"])

    async def test_missing_model_no_substitution(self):
        settings = Settings(nvidia="dummy", fallback=GQ)
        with patch.object(Transport, "send", return_value={"data": [{"id": "other"}]}) as send:
            data = await benchmark(settings, [NV], 1, self.folder)
            send.assert_awaited_once_with("nvidia", None)
        self.assertEqual(data["runs"][0]["status"], "model_not_listed")

    async def test_no_fallback_under_rate_limit(self):
        settings = Settings(nvidia="dummy", fallback=GQ, retries=0)
        with patch.object(Transport, "send", side_effect=[
            {"data": [{"id": NV.model}]}, Failure("rate_limit", 429)
        ]) as send:
            data = await benchmark(settings, [NV], 1, self.folder)
        self.assertEqual(data["runs"][0]["status"], "rate_limit")
        self.assertTrue(all(call.args[0] == "nvidia" for call in send.call_args_list))

    async def test_comparable_trials_and_metrics(self):
        seen = []
        async def send(provider, payload):
            target = DEFAULTS[provider]
            if payload is None:
                return {"data": [{"id": target}]}
            if "response_format" in payload or "tools" in payload:
                raise Failure("request_rejected", 400)
            seen.append(payload["messages"])
            decision = Decision(action="add_description", evidence=["SEO-META-MISSING-DESC"],
                                history="none", citation_origin="synthetic", causal_claim=False,
                                predicted_lift=None, justification="Missing description")
            return {"model": target, "choices": [{"message": {"content": decision.model_dump_json()},
                                                  "finish_reason": "stop"}]}
        async def stream(*args):
            yield {"model": DEFAULTS[args[1]], "choices": [
                {"delta": {"content": "READY"}, "finish_reason": "stop"}]}
        settings = Settings(nvidia="dummy", groq="dummy")
        with patch.object(Transport, "send", side_effect=send), patch.object(Transport, "stream", stream):
            data = await benchmark(settings, [NV, GQ], 2, self.folder)
        self.assertEqual(seen[::2], seen[1::2])
        for run in data["runs"]:
            self.assertEqual(run["summary"]["requests"], 16)
            self.assertEqual(run["summary"]["schema_valid"], 16)
            self.assertEqual(run["summary"]["all_checks_passed"], 2)
            self.assertIsNone(run["summary"]["reported_tokens"])
            self.assertIsNone(run["summary"]["manual_quality"])
            self.assertEqual(len(run["capabilities"]), 4)
