"""Explicit remote regression. No bank selector and no historical writes."""

import argparse
import asyncio
import hashlib
import json
import logging
import time
from uuid import uuid4

from memory.client import get_hindsight_client
from memory.memory_service import MemoryService
from schemas.outcome import OptimizationOutcome
from services.memory_router import MemoryScope
from test_outcomes import experiments


async def absent(bank: str) -> bool:
    client = get_hindsight_client()
    try:
        result = await client.banks.list_banks(q=bank, _request_timeout=20.0)
        return not result.banks
    finally:
        await client.aclose()


def verify(status: dict, runner: asyncio.Runner) -> None:
    scope = MemoryScope(f"regression-{uuid4().hex}.invalid")
    bank = scope.bank_id
    status.update(bank=bank, stage="preflight")
    if not runner.run(absent(bank)):
        raise RuntimeError("Name collision")
    client = get_hindsight_client()
    service = MemoryService(scope, client=client)
    record = OptimizationOutcome(**experiments[0], domain=scope.domain,
                                 affected_url=f"https://{scope.domain}/",
                                 source="Synthetic Phase 2 regression", data_mode="synthetic")
    doc = hashlib.sha256(f"{scope.domain}|{record.experiment_id}".encode()).hexdigest()
    created = False
    try:
        status["stage"] = "create"
        service.create_bank(scope.domain, synthetic=True)
        created = True
        status["stage"] = "retain"
        service.retain_outcome(record)
        status["stage"] = "documents"
        docs = client.list_documents(bank_id=bank)
        status["document"] = len(docs.items) == 1 and docs.items[0].id == doc
        status["stage"] = "recall"
        for delay in (0, 2, 5):
            time.sleep(delay)
            recalled = service.recall_structured(bank, "Synthetic historical title optimization experiment")
            linked = [f for f in (*recalled.results, *recalled.source_facts.values()) if f.document_id == doc]
            if linked:
                break
        expected = {"domain": scope.domain, "data_mode": "synthetic", "environment": "test",
                    "memory_type": "optimization_outcome", "experiment_id": record.experiment_id}
        status.update(results=len(recalled.results), references=len(linked),
                      source_facts=len(recalled.source_facts),
                      metadata=bool(linked) and all(expected.items() <= (f.metadata or {}).items() for f in linked),
                      tags=bool(linked) and all({"synthetic", "optimization_outcome"} <= set(f.tags or []) for f in linked))
        status["passed"] = all(status[k] for k in ("document", "results", "references", "metadata", "tags"))
    finally:
        try:
            if created:
                client.delete_bank(bank_id=bank)
                status["removed"] = runner.run(absent(bank))
        finally:
            service.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--disposable", action="store_true", required=True)
    parser.parse_args()
    logging.disable(logging.CRITICAL)
    status = {}
    try:
        # The synchronous SDK reuses the thread's current event loop.
        with asyncio.Runner() as runner:
            verify(status, runner)
    except Exception as exc:
        status.update(error=type(exc).__name__, http=getattr(exc, "status", None), passed=False)
    print(json.dumps(status))
    raise SystemExit(0 if status.get("passed") and status.get("removed") else 1)
