#!/usr/bin/env python3
"""
HireSense AI - Main CLI Entrypoint
India Runs Intelligent Candidate Discovery & Ranking Challenge
"""

import argparse
import sys
import os
import time
from pathlib import Path
from dotenv import load_dotenv

# Ensure the root of the project is in python path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils import setup_logger
from src.data_loader import load_candidates_generator, load_job_description
from src.jd_profile import parse_job_description
from src.feature_extractor import FeatureExtractor
from src.scorer import Scorer
from src.trust_checks import TrustChecker
from src.reasoning import ReasoningGenerator
from src.ranker import CandidateRanker

def parse_args():
    parser = argparse.ArgumentParser(
        description="HireSense AI: Candidate Discovery and Ranking Engine"
    )
    parser.add_argument(
        "--jd",
        type=str,
        default="data/job_description.docx",
        help="Path to the official Job Description docx file."
    )
    parser.add_argument(
        "--candidates",
        type=str,
        default="data/candidates.jsonl",
        help="Path to the official candidates.jsonl dataset."
    )
    parser.add_argument(
        "--output",
        type=str,
        default="outputs/submission.csv",
        help="Path to save the final top-100 ranked candidates CSV."
    )
    return parser.parse_args()

def main():
    # Load configuration
    load_dotenv()
    
    args = parse_args()
    logger = setup_logger("rank_pipeline")
    
    logger.info("Initializing HireSense AI candidate ranking system...")
    logger.info(f"Target Job Description: {args.jd}")
    logger.info(f"Candidate Profiles Dataset: {args.candidates}")
    logger.info(f"Target Output Path: {args.output}")

    start_time = time.time()

    # Phase 1 Placeholder Logic
    # Verify inputs exist
    jd_path = Path(args.jd)
    candidates_path = Path(args.candidates)
    
    if not jd_path.exists():
        logger.warning(f"Job Description file not found at {jd_path}. Running with simulated mock JD.")
    if not candidates_path.exists():
        logger.warning(f"Candidates file not found at {candidates_path}. Running with simulated mock candidates.")

    # 1. Load Job Description
    logger.info("[PLANNED] Loading and profiling job description...")
    raw_jd = load_job_description(str(jd_path))
    jd_profile = parse_job_description(raw_jd)
    
    # 2. Initialize modules
    logger.info("[PLANNED] Initializing processing pipelines...")
    feature_extractor = FeatureExtractor(jd_profile)
    scorer = Scorer()
    trust_checker = TrustChecker()
    reasoning_gen = ReasoningGenerator()
    ranker = CandidateRanker()

    # 3. Process candidates (Stream/Batch generator to fit within 16GB RAM)
    logger.info("[PLANNED] Streaming and evaluating candidates...")
    candidates_processed = 0
    scored_candidates = []

    # Get candidate stream
    candidate_stream = load_candidates_generator(str(candidates_path))
    
    # Process stream (in future phases, this will run on all 100,000 records)
    for raw_candidate in candidate_stream:
        # Check constraints (e.g. time limit)
        if time.time() - start_time > 290: # Keep 10s safety buffer for the 5-minute limit
            logger.warning("Approaching 5-minute constraint. Stopping search.")
            break
            
        # Perform trust verification
        passed_trust, flags = trust_checker.verify(raw_candidate)
        if not passed_trust:
            continue
            
        # Extract features
        features = feature_extractor.extract_scoring_features(raw_candidate)
        
        # Calculate scoring metrics
        score = scorer.compute_score(features)
        
        # Generate human-readable logic justification
        reasoning = reasoning_gen.generate(raw_candidate, features, score)
        
        scored_candidates.append({
            "candidate_id": raw_candidate.get("candidate_id", "CAND_0000000"),
            "score": score,
            "reasoning": reasoning
        })
        
        candidates_processed += 1
        if candidates_processed >= 100: # Limit processing for mock run
            break

    # 4. Rank candidates and resolve tie-breakers
    logger.info("[PLANNED] Ranking candidates and selecting top 100...")
    top_candidates = ranker.select_top_k(scored_candidates, k=100)

    # 5. Output results
    logger.info(f"[PLANNED] Saving final shortlist to {args.output}...")
    output_dir = Path(args.output).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Write placeholder output to demonstrate pipeline validity
    ranker.write_submission_csv(top_candidates, args.output)
    
    elapsed = time.time() - start_time
    logger.info(f"Pipeline executed successfully. Processed {candidates_processed} records. Output written to {args.output}.")
    logger.info(f"Total time elapsed: {elapsed:.2f} seconds.")

if __name__ == "__main__":
    main()
