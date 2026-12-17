"""One isolated, synthetic Phase 5 comparison. Run explicitly from backend."""
import asyncio
import json
import logging
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from fastapi.encoders import jsonable_encoder
from sqlalchemy import create_engine

from api import scorecard
from services import grounded, preview
from services.intelligence import FixtureProducer, Options
from state.models import Base
from state.service import Application


def main():
    logging.disable(logging.CRITICAL)
    db = create_engine("sqlite://")
    Base.metadata.create_all(db)
    client = Application(db, uuid4())
    client.resolve()
    workspace = client.create_workspace("Phase 5 synthetic")
    site = client.register(workspace, "https://acmecloud.io")
    report = asyncio.run(FixtureProducer().audit("acmecloud.io", Options()))
    key = client.ingest(workspace, site, report, adapter="mock")
    snapshot = preview.load(client, workspace, site, key)
    records = preview.history_for(report)
    scope = client.memory_scope(workspace, site, test=True)
    folder = Path("benchmark-runs") / ("preview-" + workspace.hex)
    folder.mkdir(parents=True)
    print("Local run", folder.name, flush=True)
    (folder / "scope.json").write_text(json.dumps(dict(workspace=str(workspace), site=str(site),
        key=str(key), bank=scope.bank_id)), encoding="utf8")
    with closing(grounded.memory(scope)) as service:
        for row in records:
            if service.retain_outcome(row, test_mode=True) != scope.bank_id:
                raise RuntimeError()
            print("Retained", row.experiment_id, flush=True)
    selected = grounded.recall_history(scope, records)
    print("Verified recall", [r.experiment_id for r in selected], flush=True)
    result = asyncio.run(grounded.comparison(snapshot, key, records, selected))
    (folder / "comparison.json").write_text(result.model_dump_json(), encoding="utf8")
    (folder / "score.json").write_text(json.dumps(jsonable_encoder(
        scorecard(client, workspace, site, key))), encoding="utf8")
    failed = not selected
    for plan in (result.without_history, result.direct, result.hindsight):
        if isinstance(plan, preview.Rejected):
            print(plan.history, plan.error)
            failed = True
        else:
            print(plan.history, plan.elapsed_ms, "ms", len(plan.actions), "actions")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Stopped", type(error).__name__, getattr(error, "status", None))
        raise SystemExit(1) from None
