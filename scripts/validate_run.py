#!/usr/bin/env python3
"""
Run the local submission validator against a generated CSV.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import setup_logger

logger = setup_logger("validate_run")


def _load_validator():
    validator_path = Path(__file__).parent.parent / "data" / "validate_submission.py"
    namespace: dict[str, object] = {}
    with validator_path.open("r", encoding="utf-8") as handle:
        exec(compile(handle.read(), str(validator_path), "exec"), namespace)
    return validator_path, namespace["validate_submission"]


def main() -> int:
    target_csv = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("outputs/submission.csv")
    validator_path, validate_submission = _load_validator()

    if not target_csv.exists():
        logger.error("Target CSV file does not exist: %s", target_csv)
        return 1

    logger.info("Validating %s with %s", target_csv, validator_path)
    errors = validate_submission(str(target_csv))

    if errors:
        print(f"Validation failed ({len(errors)} issue(s)):")
        for error in errors:
            print(f"- {error}")
        return 1

    print("Submission is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
