"""Opt-in remote smoke test using only the example.com test bank."""

from memory.memory_service import MemoryService
from services.memory_router import MemoryScope


def main() -> None:
    scope = MemoryScope("example.com")
    service = MemoryService(scope)
    try:
        bank_id = service.create_bank(scope.domain, synthetic=True)
        service.retain(
            bank_id=bank_id,
            content=(
                "Synthetic SEO experiment for example.com: "
                "After optimizing product page titles, "
                "the average search ranking improved "
                "from position 28 to position 18 over 30 days."
            ),
            document_id="seo-test-001",
        )
        memories = service.recall(bank_id, "Which SEO optimization improved rankings?")
        reflection = service.reflect(
            bank_id, "Which optimization should we prioritize? Explain synthetic evidence limitations."
        )
        if not memories or not reflection.strip():
            raise RuntimeError("Expected both recalled memories and a reflection")
        print("[SUCCESS] Retention, recall and reflection returned results")
    finally:
        service.close()


if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--write-test-bank"]:
        raise SystemExit("Remote test writes require --write-test-bank")
    main()
