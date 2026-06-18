#!/usr/bin/env python3
"""
HireSense AI Phase 7 ranking entrypoint.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))

from src.data_loader import JSONLStreamStats, load_candidates_generator, load_job_description
from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE, parse_job_description
from src.ranker import CandidateRanker
from src.scorer import Scorer
from src.trust_checks import TrustChecker
from src.utils import setup_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HireSense AI Phase 7 ranking engine")
    parser.add_argument("--jd", default="data/job_description.docx", help="Path to the job description DOCX.")
    parser.add_argument(
        "--candidates",
        default="data/candidates.jsonl",
        help="Path to the candidates JSONL dataset.",
    )
    parser.add_argument(
        "--out",
        "--output",
        dest="output",
        default="outputs/submission.csv",
        help="Path to the submission CSV output.",
    )
    parser.add_argument(
        "--audit-out",
        default="outputs/top-200-audit.csv",
        help="Path to the top-200 audit CSV output.",
    )
    return parser.parse_args()


def _validator_path() -> Path:
    return Path("data/validate_submission.py")


def _run_validator(output_path: Path) -> tuple[bool, str]:
    validator_path = _validator_path()
    namespace: dict[str, object] = {}
    with validator_path.open("r", encoding="utf-8") as handle:
        exec(compile(handle.read(), str(validator_path), "exec"), namespace)
    errors = namespace["validate_submission"](str(output_path))
    if errors:
        return False, "; ".join(str(error) for error in errors)
    return True, "Submission is valid."


def main() -> int:
    load_dotenv()
    args = parse_args()
    logger = setup_logger("rank_pipeline")

    start_time = time.time()
    jd_path = Path(args.jd)
    candidates_path = Path(args.candidates)
    submission_path = Path(args.output)
    audit_path = Path(args.audit_out)

    if not jd_path.exists():
        raise FileNotFoundError(f"Job description file not found: {jd_path}")
    if not candidates_path.exists():
        raise FileNotFoundError(f"Candidates file not found: {candidates_path}")

    logger.info("Loading job description from %s", jd_path)
    jd_profile = parse_job_description(load_job_description(str(jd_path)))

    logger.info("Initializing feature extraction, trust, scorer, and ranker modules")
    extractor = FeatureExtractor(jd_profile=jd_profile, evaluation_date=DEFAULT_EVALUATION_DATE)
    trust_checker = TrustChecker(evaluation_date=DEFAULT_EVALUATION_DATE)
    scorer = Scorer(
        evaluation_date=DEFAULT_EVALUATION_DATE,
        feature_extractor=extractor,
        trust_checker=trust_checker,
    )
    ranker = CandidateRanker(scorer=scorer)

    stream_stats = JSONLStreamStats()
    candidate_stream = load_candidates_generator(str(candidates_path), stats=stream_stats)

    logger.info("Streaming candidates from %s", candidates_path)
    ranking_result = ranker.process_stream(candidate_stream)

    logger.info("Writing submission to %s", submission_path)
    ranker.write_submission_csv(ranking_result["submission_rows"], str(submission_path))

    logger.info("Writing audit CSV to %s", audit_path)
    ranker.write_audit_csv(ranking_result["audit_rows"], str(audit_path))

    validator_ok, validator_message = _run_validator(submission_path)
    elapsed = time.time() - start_time
    stats = ranking_result["stats"]

    logger.info("Processed %s records (%s malformed, %s blank)", stream_stats.yielded_records, stream_stats.skipped_malformed_lines, stream_stats.skipped_blank_lines)
    logger.info("Submission rows: %s | Audit rows: %s", stats.submitted_rows, stats.audit_rows)
    logger.info("Top-10 eligible candidates seen: %s", stats.top10_eligible_seen)
    logger.info("Hard exclusions skipped: %s", stats.hard_exclusions)
    logger.info(
        "Submission score range: %.4f -> %.4f | Final score range: %.4f -> %.4f",
        stats.submission_score_max,
        stats.submission_score_min,
        stats.final_score_max,
        stats.final_score_min,
    )
    logger.info("Validator result: %s", validator_message)
    logger.info("Total runtime: %.2f seconds", elapsed)

    print(f"submission_csv={submission_path}")
    print(f"audit_csv={audit_path}")
    print(f"rows={stats.submitted_rows}")
    print(f"top10_eligible_seen={stats.top10_eligible_seen}")
    print(f"hard_exclusions={stats.hard_exclusions}")
    print(f"submission_score_max={stats.submission_score_max:.4f}")
    print(f"submission_score_min={stats.submission_score_min:.4f}")
    print(f"final_score_max={stats.final_score_max:.4f}")
    print(f"final_score_min={stats.final_score_min:.4f}")
    print(f"validator={'PASS' if validator_ok else 'FAIL'}")
    print(f"runtime_seconds={elapsed:.2f}")

    return 0 if validator_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
