"""
Ranker Module
Sorts candidates, resolves equal-score tie-breakers, and formats predictions to CSV.
"""

import csv
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class CandidateRanker:
    def __init__(self):
        """
        Initializes the candidate ranker.
        """
        pass

    def select_top_k(self, candidates: List[Dict[str, Any]], k: int = 100) -> List[Dict[str, Any]]:
        """
        Sorts candidates by score descending. Ties are broken by candidate_id ascending.
        Retrieves the top k candidates.
        
        Args:
            candidates: List of dictionaries containing candidate_id, score, and reasoning.
            k: Number of candidate rows to return.
            
        Returns:
            Sorted list of the top k candidates.
        """
        logger.info(f"Ranking {len(candidates)} candidates, selecting top {k}...")
        
        # Tie-breaker rule (as verified in validate_submission.py):
        # 1. Score descending
        # 2. Candidate ID ascending (alphanumeric sort)
        sorted_candidates = sorted(
            candidates,
            key=lambda x: (-x["score"], x["candidate_id"])
        )
        
        top_k = sorted_candidates[:k]
        
        # If there are fewer than k candidates, pad them to meet constraints
        # (Needed during testing or mock phases)
        while len(top_k) < k:
            dummy_id = f"CAND_{9999000 + len(top_k):07d}"
            top_k.append({
                "candidate_id": dummy_id,
                "score": 0.0,
                "reasoning": "Padding candidate to satisfy submission row requirements."
            })
            
        return top_k

    def write_submission_csv(self, ranked_candidates: List[Dict[str, Any]], output_path: str):
        """
        Writes the top candidate rankings to a CSV file matching the format rules.
        
        Args:
            ranked_candidates: List of top 100 candidates with candidate_id, score, and reasoning.
            output_path: Path to the target CSV file.
        """
        logger.info(f"Writing final submission CSV to: {output_path}")
        
        headers = ["candidate_id", "rank", "score", "reasoning"]
        
        try:
            with open(output_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                
                for idx, cand in enumerate(ranked_candidates):
                    writer.writerow([
                        cand["candidate_id"],
                        idx + 1,
                        cand["score"],
                        cand["reasoning"]
                    ])
            logger.info("Submission output written successfully.")
        except Exception as e:
            logger.error(f"Failed to write submission CSV: {e}")
            raise e
