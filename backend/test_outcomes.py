import json
from pathlib import Path

from schemas.outcome import OptimizationOutcome
from memory.memory_service import MemoryService

_records = json.loads((Path(__file__).parent / "fixtures" / "synthetic_experiments.json").read_text(encoding="utf8"))
# Retain the original importable fixture shape for existing offline tests.
experiments = [{k: v for k, v in record.items() if k not in {
    "domain", "affected_url", "source", "data_mode", "measurement_verified", "causality_verified",
}} for record in _records]


def main() -> None:
    memory = MemoryService()

    try:
        for experiment in experiments:

            outcome = OptimizationOutcome(
                domain="acmecloud.io",
                affected_url="https://acmecloud.io/",
                source="Synthetic historical experiment",
                data_mode="synthetic",
                measurement_verified=False,
                causality_verified=False,
                **experiment
            )

            bank_id = memory.retain_outcome(outcome)

            print(
                f"[SUCCESS] Retained "
                f"{outcome.experiment_id}: "
                f"{outcome.outcome}"
            )

        print("\n[RECALLING HISTORICAL OUTCOMES]")

        results = memory.recall(
            bank_id,
            "Which historical SEO optimization strategies "
            "had positive, negative or neutral outcomes?"
        )

        for result in results:
            print(f"\n- {result}")

        print("\n[REFLECTING ON HISTORICAL OUTCOMES]")

        reflection = memory.reflect(
            bank_id,
            """
            Based on historical optimization experiments:

            1. Which strategies had positive outcomes?
            2. Which strategies had negative outcomes?
            3. Which strategies showed no improvement?
            4. What should the next SEO strategy prioritize?
            5. What strategies should be avoided?

            Distinguish historical experiments from current
            audit observations.

            All experiments are synthetic and unverified.
            Do not present them as real-world measurements
            or established causal relationships.
            """
        )

        print(reflection)

        print("\n[SUCCESS] Outcome memory test completed")

    finally:
        memory.close()

if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--write-test-bank"]:
        raise SystemExit("Remote test writes require --write-test-bank")
    main()
