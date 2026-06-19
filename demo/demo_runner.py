#!/usr/bin/env python3
"""
HireSense AI Sandbox Demo Runner.
Provides a programmatic and CLI entrypoint to run the ranking pipeline on a small candidate set (up to 100).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, Generator, List, Union

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import JSONLStreamStats, load_candidates_generator, load_job_description
from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE, parse_job_description
from src.ranker import CandidateRanker
from src.scorer import Scorer
from src.trust_checks import TrustChecker
from src.utils import setup_logger

logger = setup_logger("demo_runner")


def load_candidates_from_file(file_path: Union[str, Path]) -> List[Dict[str, Any]]:
    """
    Load candidates from a JSON or JSONL file. Validate that the record count is <= 100.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Candidate file not found: {path}")

    # Read the file
    suffix = path.suffix.lower()
    records: List[Dict[str, Any]] = []

    if suffix == ".json":
        try:
            with path.open("r", encoding="utf-8") as f:
                content = json.load(f)
            if isinstance(content, list):
                records = content
            elif isinstance(content, dict):
                records = [content]
            else:
                raise ValueError("JSON file must contain a candidate object or a list of candidate objects.")
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON file: {exc}")
    elif suffix in (".jsonl", ".txt"):
        try:
            stats = JSONLStreamStats()
            records = list(load_candidates_generator(str(path), stats=stats))
        except Exception as exc:
            raise ValueError(f"Error parsing JSONL file: {exc}")
    else:
        raise ValueError(f"Unsupported file type '{suffix}'. File must be a JSON or JSONL file.")

    if len(records) > 100:
        raise ValueError(f"Sandbox limit exceeded: File contains {len(records)} candidates, maximum allowed is 100.")

    return records


def run_pipeline(
    candidates: List[Dict[str, Any]],
    jd_path: Union[str, Path],
) -> Dict[str, Any]:
    """
    Execute the existing production HireSense AI pipeline on the candidates list.
    """
    jd_text = load_job_description(str(jd_path))
    jd_profile = parse_job_description(jd_text)

    extractor = FeatureExtractor(jd_profile=jd_profile, evaluation_date=DEFAULT_EVALUATION_DATE)
    trust_checker = TrustChecker(evaluation_date=DEFAULT_EVALUATION_DATE, extractor=extractor)
    scorer = Scorer(
        evaluation_date=DEFAULT_EVALUATION_DATE,
        feature_extractor=extractor,
        trust_checker=trust_checker,
    )
    ranker = CandidateRanker(scorer=scorer, shortlist_size=len(candidates))

    # Process candidates stream
    start_time = time.time()
    ranking_result = ranker.process_stream(candidates)
    elapsed = time.time() - start_time

    ranking_result["runtime_seconds"] = elapsed
    return ranking_result


def main() -> int:
    parser = argparse.ArgumentParser(description="HireSense AI Phase 14 Demo Runner")
    parser.add_argument("--jd", default="data/job_description.docx", help="Path to the job description DOCX.")
    parser.add_argument(
        "--candidates",
        default="demo/sample_candidates.json",
        help="Path to the candidates JSON or JSONL file.",
    )
    parser.add_argument(
        "--out",
        default="outputs/demo_submission.csv",
        help="Path to the submission CSV output.",
    )
    parser.add_argument(
        "--audit-out",
        default="outputs/demo_audit.csv",
        help="Path to the audit CSV output.",
    )
    args = parser.parse_args()

    try:
        logger.info("Loading candidates from %s", args.candidates)
        candidates = load_candidates_from_file(args.candidates)
        logger.info("Loaded %d candidates. Running pipeline...", len(candidates))

        result = run_pipeline(candidates, args.jd)
        logger.info("Pipeline completed in %.4f seconds.", result["runtime_seconds"])

        # Write results
        out_path = Path(args.out)
        audit_path = Path(args.audit_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        # Write CSVs
        scorer = Scorer()
        ranker = CandidateRanker(scorer=scorer)
        ranker.write_submission_csv(result["submission_rows"], str(out_path))
        ranker.write_audit_csv(result["audit_rows"], str(audit_path))

        logger.info("Wrote submission to %s", out_path)
        logger.info("Wrote audit to %s", audit_path)

        stats = result["stats"]
        print(f"Processed={stats.total_candidates}")
        print(f"Excluded={stats.hard_exclusions}")
        print(f"Shortlisted={stats.submitted_rows}")
        print(f"Runtime={result['runtime_seconds']:.4f}s")
        return 0
    except Exception as exc:
        logger.error("Error executing demo runner: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
