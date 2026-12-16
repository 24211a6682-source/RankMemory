import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

from hindsight_client import Hindsight, RecallResponse, RecallResult, RetainResponse

from memory.client import get_hindsight_client
from memory.memory_service import MemoryService
from services.memory_router import MemoryScope
from tests.support import outcome, sample

TEST = "rankmemory-test-a60ab45331189582"
LIVE = "rankmemory-live-a60ab45331189582"


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.client = create_autospec(Hindsight, instance=True)
        self.client.create_bank.side_effect = lambda **args: SimpleNamespace(**args)
        self.client.retain.side_effect = lambda **args: RetainResponse(
            success=True, bank_id=args["bank_id"], items_count=1, var_async=False
        )
        self.service = MemoryService(client=self.client)
        self.scope = MemoryScope("acmecloud.io", test_mode=False)

    def test_legacy_ids(self):
        self.assertEqual(self.service.get_bank_id(" AcmeCloud.IO "), LIVE)
        self.assertEqual(self.service.get_bank_id("acmecloud.io.", True), TEST)
        self.assertNotEqual(self.service.get_bank_id("www.acmecloud.io"), LIVE)
        alias = MemoryScope("acmecloud.io", legacy_domain="acmecloud.io.")
        self.assertEqual(alias.bank_id, "rankmemory-test-" + hashlib.sha256(b"acmecloud.io.").hexdigest()[:16])
        with self.assertRaises(ValueError):
            MemoryScope("other.org", legacy_domain="acmecloud.io.")
        with self.assertRaises(PermissionError):
            MemoryService(alias, client=self.client).retain(alias.bank_id, "note", "id")

    def test_all_routes(self):
        for mode in ("synthetic", "hybrid", "live"):
            for test in (True, False):
                scope = MemoryScope.route("acmecloud.io", mode, test)
                self.assertEqual(scope.bank_id, LIVE if mode == "live" and not test else TEST)
        with self.assertRaises(ValueError):
            MemoryScope.route("acmecloud.io", "unknown")
        with self.assertRaises(ValueError):
            MemoryScope("acmecloud.io", 0)

    def test_invalid_report_cannot_create_bank(self):
        with self.assertRaises(ValueError):
            self.service.retain_audit(sample() | {"data_mode": "live"})
        self.assertFalse(self.client.mock_calls)

    def test_audit_identity_and_provenance(self):
        report = sample()
        report["on_page_seo"]["issues"][0]["private_extension"] = "not for remote retention"
        self.assertEqual(self.service.retain_audit(report, test_mode=False), TEST)
        self.assertEqual(self.client.retain.call_count, 5)
        call = self.client.retain.call_args_list[0].kwargs
        self.assertEqual(call["timestamp"].year, 2026)
        self.assertEqual(call["metadata"]["data_mode"], "hybrid")
        self.assertEqual(call["metadata"]["environment"], "test")
        record = json.loads(call["content"])
        self.assertNotIn("private_extension", record["issue"])
        self.assertTrue(record["test_mode"])
        self.assertFalse(record["outcome_verified"])
        self.assertEqual(len(record["sources"]), 4)
        key = "anl_20261216_8f4c2e19|SEO-META-MISSING-DESC|https://acmecloud.io/"
        self.assertEqual(call["document_id"], hashlib.sha256(key.encode()).hexdigest())

    def test_issue_free_summary(self):
        report = sample()
        report["on_page_seo"]["issues"] = []
        self.service.retain_audit(report)
        self.assertEqual(self.client.retain.call_args.kwargs["metadata"]["memory_type"], "audit_summary")

    def test_live_data_defaults_to_test_for_both_paths(self):
        report = sample()
        report["data_mode"] = "live"
        report["data_sources"] = report["data_sources"][:-1]
        report["ai_citation_analysis"] = None
        self.assertEqual(self.service.retain_audit(report), TEST)
        self.assertEqual(self.service.retain_outcome(outcome(data_mode="live")), TEST)

    def test_explicit_live_scope_and_permission(self):
        with self.assertRaises(ValueError):
            MemoryService(client=self.client, allow_live_writes=True)
        with self.assertRaises(PermissionError):
            self.service.retain_outcome(outcome(data_mode="live"), test_mode=False)
        scoped = MemoryService(self.scope, client=self.client)
        with self.assertRaises(PermissionError):
            scoped.retain_outcome(outcome(data_mode="live"))
        self.assertFalse(self.client.mock_calls)
        writer = MemoryService(self.scope, client=self.client, allow_live_writes=True)
        with self.assertRaises(PermissionError):
            writer.retain_audit(sample())
        with self.assertRaises(PermissionError):
            writer.retain_outcome(outcome())
        with self.assertRaises(PermissionError):
            writer.retain(LIVE, "free text", "id")
        self.assertFalse(self.client.mock_calls)
        self.assertEqual(writer.retain_outcome(outcome(data_mode="live")), LIVE)
        args = self.client.retain.call_args.kwargs
        self.assertEqual(args["document_id"], hashlib.sha256(b"acmecloud.io|exp-001").hexdigest())
        self.assertEqual(args["metadata"]["experiment_id"], "exp-001")

    def test_cross_site_denied(self):
        service = MemoryService(MemoryScope("other.org"), client=self.client)
        for operation in (
            lambda: service.retain_audit(sample()), lambda: service.retain_outcome(outcome()),
            lambda: service.recall(TEST, "query"), lambda: service.reflect(TEST, "query"),
            lambda: service.retain(TEST, "text", "id"), lambda: self.service.recall(TEST, "query"),
        ):
            with self.assertRaises(PermissionError):
                operation()
        self.assertFalse(self.client.mock_calls)

    def test_outcome_revalidated_on_write(self):
        forged = outcome().model_copy(update={"measurement_verified": True})
        with self.assertRaises(ValueError):
            self.service.retain_outcome(forged)
        self.assertFalse(self.client.mock_calls)

    def test_structured_and_legacy_retrieval(self):
        scoped = MemoryService(MemoryScope("acmecloud.io"), client=self.client)
        fact = RecallResult(id="a", text="Observation", document_id="doc", source_fact_ids=["b"])
        source = RecallResult(id="b", text="Source", tags=["synthetic"], metadata={"domain": "acmecloud.io"})
        self.client.recall.return_value = RecallResponse(results=[fact], source_facts={"b": source},
                                                         source_facts_truncated=True)
        result = scoped.recall_structured(TEST, "query")
        self.assertEqual(result.results[0].document_id, "doc")
        self.assertEqual(result.results[0].source_fact_ids, ["b"])
        self.assertTrue(result.source_facts_truncated)
        self.assertEqual(result.source_facts["b"].tags, ["synthetic"])
        self.assertEqual(scoped.recall(TEST, "query"), ["Observation"])
        self.client.reflect.return_value.text = "Reflection"
        self.assertEqual(scoped.reflect(TEST, "query"), "Reflection")
        scoped.close()
        self.client.close.assert_called_once()

    def test_meta_conflicts_fail_closed(self):
        service = MemoryService(self.scope, client=self.client)
        for meta in ({"domain": "other.org"}, {"data_mode": "synthetic"}, {"environment": "test"}):
            source = RecallResult(id="b", text="Source", metadata=meta)
            self.client.recall.return_value = RecallResponse(results=[], source_facts={"b": source})
            with self.assertRaises(PermissionError):
                service.recall_structured(LIVE, "query")

    def test_live_rejects_nonlive_tags(self):
        service = MemoryService(self.scope, client=self.client)
        self.client.recall.return_value = RecallResponse(
            results=[RecallResult(id="id", text="test", tags=["hybrid"])]
        )
        with self.assertRaises(PermissionError):
            service.recall(LIVE, "query")

    def test_missing_config(self):
        with patch.dict("os.environ", {}, clear=True), patch("memory.client.dotenv_values", return_value={}):
            with self.assertRaises(RuntimeError):
                get_hindsight_client()

    def test_unconfirmed_writes_fail_closed(self):
        self.client.create_bank.side_effect = None
        self.client.create_bank.return_value.bank_id = LIVE
        with self.assertRaises(RuntimeError):
            self.service.retain_outcome(outcome())
        self.client.retain.assert_not_called()
        self.client.create_bank.return_value.bank_id = TEST
        self.client.retain.side_effect = None
        for bank, ok, pending in ((TEST, False, False), (LIVE, True, False), (TEST, True, True)):
            self.client.retain.return_value = RetainResponse(
                success=ok, bank_id=bank, items_count=1, var_async=pending
            )
            with self.assertRaises(RuntimeError):
                self.service.retain_outcome(outcome())

    def test_test_note_compatibility(self):
        bank = self.service.create_bank("acmecloud.io", synthetic=True)
        receipt = self.service.retain(bank, "Unverified test note", "note-1")
        self.assertTrue(receipt.success)
        self.assertEqual(self.client.retain.call_args.kwargs["metadata"]["environment"], "test")
