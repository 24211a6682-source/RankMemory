"""Explicit read-only recall and Groq check against the existing isolated Phase 5 bank."""
import asyncio
import hashlib
import json
import logging
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from uuid import UUID, uuid4

from services import grounded as g, preview
from services.execution import DEFER_ADVICE
from services.memory_router import MemoryScope
from services.intelligence import Failure


def compare(left, right):
    if "error" in left or "error" in right:
        return None
    counts = dict(changed=0, evidence_only=0, tied=0)
    for a, b in zip(left["actions"], right["actions"], strict=True):
        if a["advice"] != b["advice"]:
            counts["changed"] += 1
        elif a["references"] != b["references"]:
            counts["evidence_only"] += 1
        else:
            counts["tied"] += 1
    return counts


async def study(snapshot, key, records, recalled, out, recall_error=None):
    arms = {}
    plans = []
    summary = dict(recorded=datetime.now(UTC).isoformat(), fixture="AcmeCloud synthetic test",
                   digest=snapshot["digest"], model=g.TARGET.model, options=g.OPTIONS.model_dump(),
                   system_sha256=hashlib.sha256(g.SYSTEM.encode()).hexdigest(),
                   findings=[i["issue_id"] for i in snapshot["report"]["on_page_seo"]["issues"]],
                   arms=arms)
    for arm, rows in [("none", []), ("direct", records), ("hindsight", recalled)]:
        item = arms[arm] = dict(history=[r.experiment_id for r in rows])
        if arm == "hindsight" and not rows:
            item["error"] = recall_error or "no_linked_history"
            continue
        # The deterministic policy is a separate diagnostic. Never feed it to Groq.
        policy = preview.generate(snapshot, key, arm, rows)
        item["local_policy_pauses"] = [i for i, a in enumerate(policy.actions) if a.advice in DEFER_ADVICE]
        try:
            plan = await g.infer(snapshot, key, arm, rows, capture=out)
        except Failure as exc:
            item["error"] = exc.code
            continue
        plans.append(plan)
        item.update(elapsed_ms=plan.elapsed_ms,
                    actions=[dict(advice=a.advice, references=[r.id for r in a.experiments])
                             for a in plan.actions])
    if out is not None and len(plans) == 3:
        (out / "comparison.json").write_text(preview.differences(*plans).model_dump_json(), encoding="utf8")
    summary["pairs"] = {f"{a}_vs_{b}": compare(arms[a], arms[b]) for a, b in combinations(arms, 2)}
    return summary


def main():
    logging.disable(logging.CRITICAL)
    folder = Path("benchmark-runs/preview-6398f21530904224ad193fcb1107c1a0")
    data = json.loads((folder / "scope.json").read_bytes())
    scope = MemoryScope("acmecloud.io", test_mode=True, workspace_id=UUID(data["workspace"]),
                        website_id=UUID(data["site"]))
    if scope.bank_id != data["bank"]:
        raise PermissionError()
    key = UUID(data["key"])
    report = json.loads(preview.FIXTURE.read_bytes())
    digest = hashlib.sha256(json.dumps(report, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != json.loads((folder / "none.json").read_bytes())["digest"]:
        raise ValueError("Fixture changed")
    snapshot = dict(report=report, digest=digest)
    records = preview.history_for(report)
    g.check_scope(scope)
    try:
        recalled, error = g.recall_history(scope, records), None
    except Failure as exc:
        recalled, error = [], exc.code
    out = folder / uuid4().hex
    out.mkdir()
    summary = asyncio.run(study(snapshot, key, records, recalled, out, error))
    (out / "study.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    print("Capture", out.name)
    for arm, item in summary["arms"].items():
        print(arm, item.get("error", "validated"), item["history"], item.get("elapsed_ms"))
    print(summary["pairs"])
    if any("error" in item for item in summary["arms"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Stopped", type(exc).__name__)
        raise SystemExit(1) from None
