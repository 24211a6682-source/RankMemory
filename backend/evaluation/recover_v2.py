"""One paced recovery attempt for rejected 429/503 scenario requests only."""
import asyncio
import hashlib
import json
import sys
from pathlib import Path

from evaluation.run_v2 import TARGETS, SYSTEM, Decision, TRIAL, scenarios, call
from llm.config import Settings
from llm.service import LLMService


def rejected(report, target, cases):
    digest = hashlib.sha256(json.dumps([SYSTEM, Decision.model_json_schema(), *[c.data for c in cases]],
                                       sort_keys=True).encode()).hexdigest()
    if report["input_sha256"] != digest or report["options"] != TRIAL.model_dump():
        raise ValueError("Benchmark inputs changed")
    run, = [r for r in report["runs"] if r["target"] == target.model_dump()]
    if len(run["rows"]) != len(cases):
        raise ValueError("Wait for the model lane to finish")
    for case, row in zip(cases, run["rows"], strict=True):
        if case.name != row["scenario"]:
            raise ValueError("Unexpected ordering")
        if (row.get("http"), row["status"]) in ((429, "rate_limit"), (503, "unavailable")) and "decision" not in row:
            yield case


async def recover(folder, index):
    report = json.loads((folder / "results.json").read_text(encoding="utf8"))
    target = TARGETS[index]
    queue = list(rejected(report, target, scenarios()))
    output = folder / f"recovery-{index}.jsonl"
    settings = Settings.load().model_copy(update={"timeout": report["timeout"], "retries": 0, "fallback": None})
    async with LLMService(settings) as service:
        with output.open("x", encoding="utf8") as stream:
            for i, case in enumerate(queue):
                if i:
                    await asyncio.sleep(20)
                row = await call(service, target, case=case)
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                print(target.model, case.name, row["status"], flush=True)
                if row["status"] in ("rate_limit", "authentication", "forbidden"):
                    break


if __name__ == "__main__":
    asyncio.run(recover(Path(sys.argv[1]), int(sys.argv[2])))
