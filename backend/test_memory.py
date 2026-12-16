import json
from pathlib import Path

from memory.memory_service import MemoryService


def main() -> None:
    BASE_DIR = Path(__file__).resolve().parent

    analysis = json.loads(
        (BASE_DIR / "fixtures" / "sample_analysis.json")
        .read_text(encoding="utf-8")
    )

    memory = MemoryService()

    try:
        print("[1] Creating bank and retaining audit...")

        bank_id = memory.retain_audit(
            analysis,
            test_mode=True
        )

        print(f"[SUCCESS] Bank: {bank_id}")

        print("\n[2] Recalling SEO findings...")

        results = memory.recall(
            bank_id,
            "What SEO issues were detected on the website?"
        )

        for index, result in enumerate(results, 1):
            print(f"\nMemory {index}:")
            print(result)

        print("\n[3] Reflecting on audit findings...")

        reflection = memory.reflect(
            bank_id,
            """
            Summarize the observed SEO issues.

            Identify potential optimization strategies.

            Distinguish observed findings from hypothetical
            improvements. Do not claim that any strategy
            has already been implemented or verified.
            """
        )

        print(reflection)

        print("\n[SUCCESS] Memory service test completed")

    finally:
        memory.close()

if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--write-test-bank"]:
        raise SystemExit("Remote test writes require --write-test-bank")
    main()
