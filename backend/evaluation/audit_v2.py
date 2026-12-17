"""Offline reconciliation. Retain all first attempts. Never select the best of multiple answers."""
import json
import sys
from pathlib import Path

from evaluation.recover_v2 import TARGETS, rejected
from evaluation.report import summarize
from evaluation.v2 import Decision, checks, scenarios


def reconcile(folder: Path) -> dict:
    report = json.loads((folder / "results.json").read_text(encoding="utf8"))
    if report["arm"] != "direct":
        raise ValueError("Recovery reconciliation is limited to the frozen direct arm")
    cases = scenarios()
    summary = {"version": 2, "run": folder.name, "input_sha256": report["input_sha256"],
               "arm": report["arm"], "options": report["options"], "timeout": report["timeout"], "models": []}
    for i, (entry, target) in enumerate(zip(report["runs"], TARGETS, strict=True)):
        allowed = {case.name for case in rejected(report, target, cases)}
        recovered = {}
        path = folder / f"recovery-{i}.jsonl"
        if path.exists():
            for line in path.read_text(encoding="utf8").splitlines():
                row = json.loads(line)
                name = row["scenario"]
                if name not in allowed or name in recovered:
                    raise ValueError("Unexpected replay")
                recovered[name] = row
        final, details = [], []
        for case, original in zip(cases, entry["rows"], strict=True):
            row = recovered.get(case.name, original)
            if any(a["target"] != target.model_dump() for a in row["attempts"]):
                raise ValueError("Unexpected provider")
            if row["status"] == "valid":
                decision = Decision.model_validate(row["decision"])
                if checks(case, decision) != row["checks"]:
                    raise ValueError("Scoring drift")
            details.append(dict(scenario=case.name, first=original["status"], final=row["status"],
                                ms=row["latency_ms"], within_60s=row["valid_within_60s"],
                                failed=[k for k,v in row.get("checks", {}).items() if not v],
                                action=row.get("decision", {}).get("action")))
            final.append(row)
        summary["models"].append(dict(target=target.model_dump(), probes=entry["capabilities"],
                                      first=summarize(entry["rows"]), recovered_calls=len(recovered),
                                      final=summarize(final), details=details))
    return summary


if __name__ == "__main__":
    print(json.dumps(reconcile(Path(sys.argv[1])), indent=2))
