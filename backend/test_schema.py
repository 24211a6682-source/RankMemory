"""Offline contract and semantic validation of the unchanged shared sample."""

import json
from pathlib import Path

from services.analysis_validator import validate_analysis


def main() -> None:
    path = Path(__file__).resolve().parent / "fixtures" / "sample_analysis.json"
    sample = json.loads(path.read_text(encoding="utf-8"))
    result = validate_analysis(sample)
    print("[SUCCESS] JSON schema validation passed")
    print(f"Schema version: {sample['schema_version']}")
    print(f"Website: {result.domain}")
    print(f"Pages analyzed: {len(sample['pages'])}")
    print(f"SEO issues: {len(sample['on_page_seo']['issues'])}")
    print(f"Data mode: {sample['data_mode']}")
    for warning in result.warnings:
        print(f"[WARNING] {warning}")


if __name__ == "__main__":
    main()
