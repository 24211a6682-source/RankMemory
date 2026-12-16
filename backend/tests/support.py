import json
from pathlib import Path

from schemas.outcome import OptimizationOutcome
from test_outcomes import experiments


def sample() -> dict:
    path = Path(__file__).resolve().parents[1] / "fixtures" / "sample_analysis.json"
    return json.loads(path.read_text(encoding="utf-8"))


def outcome(index: int = 0, **overrides) -> OptimizationOutcome:
    values = dict(experiments[index], domain="acmecloud.io", affected_url="https://acmecloud.io/",
                  source="Synthetic historical experiment", data_mode="synthetic")
    return OptimizationOutcome.model_validate(values | overrides)
