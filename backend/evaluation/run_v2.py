"""Explicit one-pass V2 run. Independent model lanes, sequential requests per model."""
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from time import perf_counter

from evaluation.benchmark import ROOT, TRIAL, redact
from evaluation.report import save, summarize
from evaluation.v2 import SYSTEM, Arm, Decision, checks, scenarios
from llm.capabilities import Lookup, probe
from llm.config import DEFAULTS, Settings, Target
from llm.service import LLMService, elapsed
from llm.types import Failure, Options
from memory.memory_service import MemoryService
from services.memory_router import MemoryScope

TARGETS = [Target(provider=p, model=m) for p, m in DEFAULTS.items()] + [
    Target(provider="nvidia", model="moonshotai/kimi-k3.1-pro")]


async def call(service, target, case=None, mode=None):
    start = perf_counter()
    row = {"repeat": 1, **({"scenario": case.name} if case else {"name": mode})}
    try:
        if case:
            result = await service.generate(SYSTEM, case.data, target=target, options=TRIAL,
                                            schema=Decision, allow_fallback=False)
            row.update(status="valid", checks=checks(case, result.parsed),
                       decision=json.loads(redact(result.parsed.model_dump_json(), service.settings)))
        else:
            result = await service.generate(
                "Call lookup_issue exactly once with the exact issue_id provided. Return no ordinary text.",
                {"issue_id": "SEO-META-MISSING-DESC"}, target=target, schema=Lookup,
                tool="lookup_issue", options=Options(tool_mode=mode, temperature=0, max_tokens=1024))
            row["status"] = "valid" if result.parsed.issue_id == "SEO-META-MISSING-DESC" else "argument_mismatch"
        attempts, usage = result.attempts, result.usage
    except Failure as error:
        row.update(status=error.code, http=error.status)
        attempts, usage = error.attempts, error.usage
    duration = elapsed(start)
    row.update(latency_ms=duration, valid_within_60s=row["status"] == "valid" and duration <= 60000,
               attempts=[a.model_dump() for a in attempts], usage=usage.model_dump() if usage else None)
    return row


def retrieval_cases(scope: MemoryScope):
    if not scope.test_mode or scope.domain != "acmecloud.io" or scope.legacy_domain:
        raise PermissionError("Only the explicitly authorized fixture test scope is eligible")
    with asyncio.Runner():
        memory = MemoryService(scope)
        try:
            return scenarios("hindsight", memory)
        finally:
            memory.close()


async def run(settings: Settings, folder, *, arm: Arm = "direct",
              scope: MemoryScope | None = None, interval_seconds: float = 0):
    """Use a dedicated scoped synchronous client for the optional retrieval arm."""
    if settings.retries or settings.fallback or interval_seconds < 0:
        raise ValueError("Controlled runs require disabled fallback/retries and nonnegative pacing")
    if arm == "hindsight":
        if scope is None:
            raise PermissionError("Explicit test scope required")
        cases = await asyncio.to_thread(retrieval_cases, scope)
    else:
        cases = scenarios(arm)
    digest = hashlib.sha256(json.dumps([SYSTEM, Decision.model_json_schema(), *[c.data for c in cases]],
                                       sort_keys=True).encode()).hexdigest()
    report = dict(version=2, timestamp=datetime.now(UTC).isoformat(), arm=arm, input_sha256=digest,
                  interval_seconds=interval_seconds,
                  options=TRIAL.model_dump(), timeout=settings.timeout, retries=0, fallback=False, runs=[])
    async with LLMService(settings) as client:
        catalogs = {}
        for target in TARGETS:
            p = target.provider
            if p not in catalogs:
                try:
                    catalogs[p] = await client.catalog(p)
                except Failure as exc:
                    catalogs[p] = exc.code
            catalog = catalogs[p]
            status = ("catalog_" + catalog if isinstance(catalog, str) else
                      "ready" if target.model in catalog else "unlisted")
            report["runs"].append(dict(target=target.model_dump(), status=status, capabilities=[],
                                       rows=[], summary=summarize([])))
        save(report, folder)

        async def lane(target, entry, probing):
            if entry["status"] != "ready":
                return
            for item in (["schema", "stream", "auto", "required", "named"] if probing else cases):
                if probing:
                    if item in ("schema", "stream"):
                        row = (await probe(client, target, item)).model_dump(mode="json")
                    else:
                        row = await call(client, target, mode=item)
                    entry["capabilities"].append(row)
                else:
                    row = await call(client, target, case=item)
                    entry["rows"].append(row)
                    entry["summary"] = summarize(entry["rows"])
                    entry["summary"]["valid_within_60s"] = sum(r["valid_within_60s"] for r in entry["rows"])
                print(target.model, item if probing else item.name, row["status"], row["latency_ms"], flush=True)
                if row["status"] in ("authentication", "forbidden", "model_mismatch"):
                    entry["status"] = row["status"]
                save(report, folder)
                if entry["status"] != "ready":
                    return
                if interval_seconds:
                    await asyncio.sleep(interval_seconds)
            if not probing:
                entry["status"] = "completed_with_errors" if entry["summary"]["errors"] else "completed"

        for probing in (True, False):
            await asyncio.gather(*(lane(t, e, probing) for t, e in zip(TARGETS, report["runs"], strict=True)))
            save(report, folder)
    return report


if __name__ == "__main__":
    folder = ROOT / "benchmark-runs" / datetime.now(UTC).strftime("v2-%Y%m%dT%H%M%S%fZ")
    print(folder.name, flush=True)
    settings = Settings.load().model_copy(update={"timeout": 120.0, "retries": 0, "fallback": None})
    report = asyncio.run(run(settings, folder))
    for entry in report["runs"]:
        print(entry["target"]["model"], entry["status"])
