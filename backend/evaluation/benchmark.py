"""Opt-in authenticated probes and controlled trials. No tool is ever invoked."""
import argparse
import asyncio
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from evaluation.report import save, summarize
from evaluation.scenarios import SYSTEM, Case, Decision, checks, scenarios
from llm.capabilities import probe
from llm.config import DEFAULTS, Settings, Target
from llm.service import LLMService, elapsed
from llm.types import Failure, Options

TRIAL = Options(format="prompt", temperature=0, max_tokens=2048)
ROOT = Path(__file__).resolve().parents[1]


def redact(text: str, settings: Settings) -> str:
    for provider in ("nvidia", "groq"):
        key = settings.credential(provider)
        if key:
            text = text.replace(key, "[redacted]")
    return re.sub(r"(?i)(?:bearer\s+|nvapi-|gsk_|sk-)[a-z0-9._-]+", "[redacted]", text)


async def trial(service: LLMService, target: Target, case: Case, repeat: int) -> dict:
    start = perf_counter()
    row = {"repeat": repeat, "scenario": case.name}
    try:
        result = await service.generate(SYSTEM, case.data, target=target, options=TRIAL,
                                        schema=Decision, allow_fallback=False)
        attempts, measured = result.attempts, result.usage
        row["status"] = "valid"
        row["checks"] = checks(case, result.parsed)
        row["decision"] = json.loads(redact(result.parsed.model_dump_json(), service.settings))
    except Failure as error:
        row.update(status=error.code, http=error.status)
        attempts, measured = error.attempts, error.usage
    row.update(latency_ms=elapsed(start), attempts=[a.model_dump() for a in attempts],
               usage=measured.model_dump() if measured else None)
    return row


async def benchmark(settings: Settings, targets: list[Target], repeats: int, folder: Path) -> dict:
    cases = scenarios()
    digest = hashlib.sha256(json.dumps([SYSTEM, Decision.model_json_schema(), *[c.data for c in cases]],
                                       sort_keys=True).encode()).hexdigest()
    report = dict(timestamp=datetime.now(UTC).isoformat(), contract="1.1.0", input_sha256=digest,
                  options=TRIAL.model_dump(), timeout=settings.timeout, retries=settings.retries,
                  fallback=False, repeats=repeats, scenarios=[c.name for c in cases], runs=[])
    async with LLMService(settings) as service:
        for target in targets:
            run = dict(target=target.model_dump(), status="pending", capabilities=[], rows=[],
                       summary=summarize([]), catalog_matches=[])
            report["runs"].append(run)
            if not settings.credential(target.provider):
                run["status"] = "missing_credential"
                continue
            try:
                ids = await service.catalog(target.provider)
            except Failure as error:
                run.update(status="catalog_" + error.code, http=error.status)
                continue
            run["catalog_matches"] = [m for m in ids if re.search("nemotron|gpt-oss|kimi|qwen|deepseek|llama", m, re.I)
                                      and not re.search("embed|guard|rerank|safety", m, re.I)]
            run["status"] = "ready" if target.model in ids else "model_not_listed"
        save(report, folder)
        for index in range(1, repeats + 1):
            for case in [None, *cases]:
                for run, target in zip(report["runs"], targets, strict=True):
                    if run["status"] != "ready":
                        continue
                    if case is None:
                        probes = ["schema", "stream", "tool"] if index == 1 else ["tool"]
                        for name in probes:
                            result = (await probe(service, target, name)).model_dump(mode="json")
                            result["repeat"] = index
                            run["capabilities"].append(result)
                            if result["status"] in ("authentication", "forbidden", "rate_limit", "model_mismatch"):
                                run["status"] = result["status"]
                                break
                    else:
                        result = await trial(service, target, case, index)
                        run["rows"].append(result)
                        run["summary"] = summarize(run["rows"])
                        if result["status"] in ("authentication", "forbidden", "rate_limit", "model_mismatch"):
                            run["status"] = result["status"]
                    save(report, folder)
    for run in report["runs"]:
        if run["status"] == "ready":
            run["status"] = "completed" if not run["summary"]["errors"] else "completed_with_errors"
    save(report, folder)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=2)
    parser.add_argument("--target", action="append", metavar="PROVIDER:MODEL")
    args = parser.parse_args()
    targets = [Target.model_validate({"provider": p, "model": m}) for p, m in DEFAULTS.items()]
    if args.target:
        targets = [Target.model_validate({"provider": item.partition(":")[0], "model": item.partition(":")[2]})
                   for item in args.target]
    folder = ROOT / "benchmark-runs" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    result = asyncio.run(benchmark(Settings.load(), targets, args.repeat, folder))
    print(folder.name)
    for run in result["runs"]:
        print(run["target"]["provider"], run["status"], run["summary"]["requests"])
    return 0 if all(r["status"] == "completed" for r in result["runs"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
