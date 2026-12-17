import hashlib
import json
import unittest

from api import learning_replay
from scripts.learning_demo import Response, check, g, preview, Failure


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(preview.FIXTURE.read_bytes())
        self.rows = preview.history_for(self.report)

    def test_recordings_match_frozen_audit_and_references(self):
        digest = hashlib.sha256(json.dumps(self.report, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        for run in learning_replay():
            self.assertEqual(run["audit_sha256"], digest)
            self.assertEqual(run["model"], g.TARGET.model)
            self.assertEqual(run["options"], g.OPTIONS.model_dump())
            self.assertEqual([a["arm"] for a in run["arms"]], ["none", "direct", "hindsight"])
            self.assertEqual(run["arms"][0]["selected"], [])
            for arm in run["arms"]:
                rows = [r for r in self.rows if r.experiment_id in arm["selected"]]
                self.assertEqual(len(rows), len(arm["selected"]))
                if "error" in arm:
                    self.assertNotIn("decisions", arm)
                else:
                    check(Response(decisions=arm["decisions"]), rows, run["audit"]["page"])

    def test_missing_history_cannot_claim_an_outcome(self):
        from scripts.learning_demo import CASES
        choices = [dict(issue=code, action="test", experiment="none", direction="none",
                        reason="positive") for code, _ in CASES]
        with self.assertRaises(Failure):
            check(Response(decisions=choices), [], "https://acmecloud.io/")

    def test_cross_page_history_is_rejected(self):
        from scripts.learning_demo import CASES
        choices = [dict(issue=code, action="avoid", experiment=r.experiment_id, direction=r.outcome,
                        reason="quality") for (code, _), r in zip(CASES, self.rows, strict=True)]
        with self.assertRaises(Failure):
            check(Response(decisions=choices), self.rows, "https://acmecloud.io/pricing")
