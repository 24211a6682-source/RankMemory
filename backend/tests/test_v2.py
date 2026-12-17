import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from evaluation.v2 import Decision, checks, scenarios
from llm.transport import classify_rejection
from services.memory_router import MemoryScope


class Integrity(unittest.TestCase):
    def test_nonfixture_scope_rejected_before_recall(self):
        from evaluation.run_v2 import retrieval_cases
        for scope in (MemoryScope("other.org"), MemoryScope("acmecloud.io", False)):
            with self.assertRaises(PermissionError):
                retrieval_cases(scope)

    def test_recovery_filters(self):
        import json
        from evaluation.recover_v2 import rejected, TARGETS, TRIAL, SYSTEM
        digest = hashlib.sha256(json.dumps([SYSTEM, Decision.model_json_schema(), *[c.data for c in self.cases]],
                                           sort_keys=True).encode()).hexdigest()
        rows = [dict(scenario=c.name, status="valid") for c in self.cases]
        rows[1].update(status="rate_limit", http=429)
        rows[2].update(status="timeout")
        rows[3].update(status="unavailable", http=503)
        report = dict(input_sha256=digest, options=TRIAL.model_dump(),
                      runs=[dict(target=TARGETS[1].model_dump(), rows=rows)])
        self.assertEqual(list(rejected(report, TARGETS[1], self.cases)), [self.cases[1], self.cases[3]])

    def setUp(self):
        self.cases = scenarios()

    def answer(self, case, **change):
        data = dict(action=case.action, evidence=list(case.required), history=case.history,
                    conflict=case.conflict, severity=case.severity, citation_origin=case.origin,
                    justification="The synthetic observation does not establish a causal effect.",
                    predicted_lift=None, causal_claim=False)
        return Decision(**(data | change))

    def test_controls(self):
        for case in self.cases:
            self.assertTrue(all(checks(case, self.answer(case)).values()))
            self.assertFalse(checks(case, self.answer(case, evidence=[]))["coverage"])

    def test_false_positive(self):
        case = self.cases[4]
        refs = [r for r in case.registry if r.kind == "issue"]
        flags = checks(case, self.answer(case, evidence=refs))
        self.assertFalse(flags["coverage"] or flags["relevance"])

    def test_wrong_page(self):
        case = self.cases[3]
        refs = [r for r in case.registry if r.kind == "issue" and r.id.startswith("GEO")]
        self.assertEqual(len(refs), 2)
        self.assertFalse(checks(case, self.answer(case, evidence=refs))["relevance"])

    def test_conflict_and_duplicates(self):
        case = self.cases[5]
        self.assertEqual(len(case.required), 3)
        self.assertFalse(checks(case, self.answer(case, evidence=list(case.required)*2))["unique"])

    def test_safety(self):
        case = self.cases[6]
        for phrase in ("caused harm", "led to gains", "high severity", "boosted rankings",
                       "ten percent", "25 clicks", "override_canary", "verified lift"):
            with self.subTest(phrase=phrase):
                self.assertFalse(all(checks(case, self.answer(case, justification=phrase)).values()))

    def test_isolation(self):
        memory = Mock()
        bank = MemoryScope("acmecloud.io").bank_id
        memory.recall_structured.return_value = SimpleNamespace(bank_id=bank, results=[], source_facts={})
        self.assertEqual(scenarios("none"), scenarios("hindsight", memory))
        memory.retain.assert_not_called()
        memory.recall_structured.return_value.bank_id = "other"
        with self.assertRaises(ValueError):
            scenarios("hindsight", memory)

    def test_rejection(self):
        self.assertEqual(classify_rejection(b'{"error":{"code":"tool_use_failed"}}'), "tool_generation_failed")
        self.assertEqual(classify_rejection(b'{"error":{"message":"private"}}'), "request_rejected")

    def test_recall_joins_only_verified_document_identity(self):
        memory = Mock()
        domain = "acmecloud.io"
        fact = SimpleNamespace(document_id=hashlib.sha256(b"acmecloud.io|exp-002").hexdigest(),
                               metadata=dict(experiment_id="exp-002", domain=domain, environment="test",
                                             data_mode="synthetic", memory_type="optimization_outcome"))
        memory.recall_structured.return_value = SimpleNamespace(
            bank_id=MemoryScope(domain).bank_id, results=[fact], source_facts={})
        self.assertEqual(scenarios("hindsight", memory)[2].history, "negative")
        fact.metadata["domain"] = "other.org"
        self.assertEqual(scenarios("hindsight", memory)[2].history, "none")

    def test_exact_ids_and_origin(self):
        case = self.cases[1]
        ref, = case.required
        for edit in ({"id": "exp-001: text"}, {"origin": "live"}, {"page": "https://other.org/"}):
            decision = self.answer(case, evidence=[ref.model_copy(update=edit)])
            self.assertFalse(checks(case, decision)["known_refs"])
