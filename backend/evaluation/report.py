"""Summaries avoid assigning zero scores to skipped runs or unreported usage."""
from collections import Counter
from pathlib import Path
import json
from statistics import median


def summarize(rows: list[dict]) -> dict:
    valid = [row for row in rows if row["status"] == "valid"]
    served = [row for row in rows if row.get("attempts") and row["attempts"][-1]["status"] == 200]
    tokens = [r["usage"]["total_tokens"] for r in rows if r.get("usage") and r["usage"]["total_tokens"] is not None]
    return dict(requests=len(rows), responses=len(served), schema_valid=len(valid),
                all_checks_passed=sum(all(r["checks"].values()) for r in valid),
                errors=dict(Counter(r["status"] for r in rows if r["status"] != "valid")),
                median_valid_ms=median(r["latency_ms"] for r in valid) if valid else None,
                reported_tokens=sum(tokens) if tokens else None, usage_samples=len(tokens),
                manual_quality=None)


def render(report: dict) -> str:
    lines = ["# RankMemory provider comparison", "", report["timestamp"], "",
             "Only schema-valid decisions enter the deterministic checks. HTTP responses include malformed completions.",
             "Token totals cover only reported samples. Quality review is separate and pending.", "",
             "| Target | Status | HTTP 200 / calls | Schema valid | All checks | Median valid ms | Tokens |",
             "|---|---|---|---|---|---|---|"]
    def display(value):
        return "—" if value is None else str(value)
    for run in report["runs"]:
        s = run["summary"]
        values = [run["target"]["model"], run["status"]]
        values.extend([f'{s["responses"]}/{s["requests"]}', s["schema_valid"], s["all_checks_passed"],
                       s["median_valid_ms"], s["reported_tokens"]] if s["requests"] else [None]*5)
        lines.append("| " + " | ".join(map(display, values)) + " |")
    for run in report["runs"]:
        lines += ["", "## " + run["target"]["provider"], ""]
        if not run["rows"]:
            lines.append("No scenario inference results. No model ranking is possible for this target.")
        for probe in run["capabilities"]:
            lines.append(f'- {probe["name"]} — {probe["status"]}')
        for row in run["rows"]:
            failed = [name for name, ok in row.get("checks", {}).items() if not ok]
            lines.append(f'- {row["scenario"]} run {row["repeat"]} — {row["status"]} ' + ", ".join(failed))
    return "\n".join(lines) + "\n"


def save(report: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in (("results.json", json.dumps(report, indent=2, allow_nan=False) + "\n"),
                       ("comparison.md", render(report))):
        temp = folder / (name + ".tmp")
        temp.write_text(data, encoding="utf8")
        temp.replace(folder / name)
