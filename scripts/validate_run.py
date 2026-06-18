#!/usr/bin/env python3
"""
Validate Run Script
Executes the official validation script on the generated candidate ranking output.
"""

import sys
import os
import subprocess
from pathlib import Path

# Add project root to python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import setup_logger

logger = setup_logger("validate_run")

def main():
    target_csv = "outputs/submission.csv"
    if len(sys.argv) > 1:
        target_csv = sys.argv[1]

    logger.info(f"Target file for validation: {target_csv}")
    
    # Path to the official validator script
    official_validator = Path("../India_runs_data_and_ai_challenge/validate_submission.py")
    
    if not official_validator.exists():
        logger.warning(
            f"Official validator script not found at {official_validator}. "
            "Please copy the dataset bundle contents or ensure it is accessible."
        )
        return

    if not os.path.exists(target_csv):
        logger.error(f"Target CSV file {target_csv} does not exist. Run rank.py first.")
        sys.exit(1)

    logger.info("Executing official format validation check...")
    try:
        # Run the official validator script as a subprocess
        result = subprocess.run(
            [sys.executable, str(official_validator), target_csv],
            capture_output=True,
            text=True
        )
        
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
            
        sys.exit(result.returncode)
    except Exception as e:
        logger.error(f"Failed to run official validator: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
