"""Explicit read-only recall and Groq check against the existing isolated Phase 5 bank."""
import asyncio
import hashlib
import json
import logging
from pathlib import Path
from uuid import UUID, uuid4

from services import grounded as g, preview
from services.memory_router import MemoryScope
from services.intelligence import Failure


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
    recalled = g.recall_history(scope, records)
    print("Verified recall", [r.experiment_id for r in recalled], flush=True)
    if not recalled:
        raise RuntimeError("No linked history")
    out = folder / uuid4().hex
    out.mkdir()
    print("Capture", out.name, flush=True)
    plans = []
    for arm, rows in [("none", []), ("direct", records), ("hindsight", recalled)]:
        try:
            plan = asyncio.run(g.infer(snapshot, key, arm, rows, capture=out))
            plans.append(plan)
            print(arm, plan.elapsed_ms, "ms", len(plan.actions), "actions", flush=True)
        except Failure as exc:
            print(arm, exc.code, flush=True)
    if len(plans) != 3:
        raise SystemExit(1)
    result = preview.differences(*plans)
    (out / "comparison.json").write_text(result.model_dump_json(), encoding="utf8")
    print("Changed", len(result.changed_actions), "evidence only", len(result.evidence_only))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Stopped", type(exc).__name__)
        raise SystemExit(1) from None
