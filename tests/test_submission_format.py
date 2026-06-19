import csv
from pathlib import Path
from typing import Any, Dict, List

from src.ranker import AUDIT_COLUMNS, REVIEW_COLUMNS, SUBMISSION_COLUMNS, CandidateRanker
from src.scorer import ScoreResult


class StubScorer:
    def __init__(self, payloads: Dict[str, Dict[str, Any]]):
        self.payloads = payloads

    def score_candidate(self, candidate: Dict[str, Any]) -> ScoreResult:
        payload = self.payloads[candidate["candidate_id"]]
        return ScoreResult(
            candidate_id=candidate["candidate_id"],
            technical_core=payload.get("technical_core", 10.0),
            experience_quality=payload.get("experience_quality", 10.0),
            role_trajectory=payload.get("role_trajectory", 10.0),
            location_logistics=payload.get("location_logistics", 10.0),
            behavioral_fit=payload.get("behavioral_fit", 10.0),
            base_score=payload.get("base_score", payload["final_score"]),
            availability_multiplier=payload.get("availability_multiplier", 1.0),
            trust_multiplier=payload.get("trust_multiplier", 1.0),
            soft_penalty_points=payload.get("soft_penalty_points", 0.0),
            final_score=payload["final_score"],
            hard_excluded=payload.get("hard_excluded", False),
            hard_flags=payload.get("hard_flags", []),
            soft_flags=payload.get("soft_flags", []),
            evidence_summary={
                "direct_evidence": {
                    "retrieval": payload.get("direct_evidence", 0),
                    "ranking": 0,
                    "vector_db": 0,
                    "evaluation": 0,
                    "python": 0,
                    "production": 0,
                },
                "logistics": {
                    "notice_period_days": payload.get("notice_period_days", 30),
                    "days_since_active": payload.get("days_since_active", 15),
                },
            },
            top10_eligible=payload.get("top10_eligible", False),
        )


def _candidate(
    candidate_id: str,
    *,
    company: str = "Acme",
    description: str = "Built retrieval systems in production.",
    notice: int = 30,
    interview_completion: float = 0.8,
    open_to_work: bool = True,
) -> Dict[str, Any]:
    return {
        "candidate_id": candidate_id,
        "profile": {
            "current_title": "ML Engineer",
            "current_company": company,
            "location": "Pune",
            "country": "India",
        },
        "career_history": [
            {
                "company": company,
                "title": "ML Engineer",
                "description": description,
            }
        ],
        "redrob_signals": {
            "notice_period_days": notice,
            "interview_completion_rate": interview_completion,
            "open_to_work_flag": open_to_work,
        },
    }


def test_ranker_submission_output_meets_required_constraints(tmp_path):
    payloads: Dict[str, Dict[str, Any]] = {}
    candidates: List[Dict[str, Any]] = []

    for index in range(100):
        candidate_id = f"CAND_{1000000 + index:07d}"
        payloads[candidate_id] = {
            "final_score": 90.0 - index,
            "direct_evidence": 3,
            "notice_period_days": 30,
            "interview_completion": 0.9,
            "top10_eligible": index < 10,
        }
        candidates.append(_candidate(candidate_id))

    ranker = CandidateRanker(scorer=StubScorer(payloads))
    result = ranker.process_stream(candidates)

    submission_path = tmp_path / "submission.csv"
    audit_path = tmp_path / "audit.csv"
    ranker.write_submission_csv(result["submission_rows"], str(submission_path))
    ranker.write_audit_csv(result["audit_rows"], str(audit_path))

    with submission_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert rows
    assert len(rows) == 100
    assert list(rows[0].keys()) == SUBMISSION_COLUMNS
    assert [int(row["rank"]) for row in rows] == list(range(1, 101))
    assert len({row["candidate_id"] for row in rows}) == 100
    assert all(row["reasoning"].strip() for row in rows)
    assert len({row["reasoning"] for row in rows}) == 100
    assert all(len(row["reasoning"]) >= CandidateRanker.MIN_REASONING_LENGTH for row in rows)

    scores = [float(row["score"]) for row in rows]
    assert all(scores[index] >= scores[index + 1] for index in range(len(scores) - 1))
    assert max(scores) < 200.0

    with audit_path.open("r", encoding="utf-8", newline="") as handle:
        audit_rows = list(csv.DictReader(handle))

    assert len(audit_rows) == 100
    assert list(audit_rows[0].keys()) == AUDIT_COLUMNS
    assert result["duplicate_reasoning_count"] == 0

    review_path = Path(audit_path).with_name("top-100-review.csv")
    with review_path.open("r", encoding="utf-8", newline="") as handle:
        review_rows = list(csv.DictReader(handle))

    assert len(review_rows) == 100
    assert list(review_rows[0].keys()) == REVIEW_COLUMNS
    assert all(row["review_status"] == "pending" for row in review_rows)
    assert all(row["reviewer_notes"] == "" for row in review_rows)
    assert all(row["strongest_evidence"].strip() for row in review_rows[:10])


def test_ranker_is_deterministic_and_prioritizes_top10_eligibility():
    payloads = {
        "CAND_2000001": {"final_score": 60.0, "direct_evidence": 4, "notice_period_days": 30, "interview_completion": 0.9, "top10_eligible": True},
        "CAND_2000002": {"final_score": 99.0, "direct_evidence": 2, "notice_period_days": 45, "interview_completion": 0.7, "top10_eligible": False},
        "CAND_2000003": {"final_score": 59.0, "direct_evidence": 3, "notice_period_days": 20, "interview_completion": 0.8, "top10_eligible": True},
        "CAND_2000004": {"final_score": 58.0, "direct_evidence": 2, "notice_period_days": 25, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000005": {"final_score": 57.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000006": {"final_score": 56.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000007": {"final_score": 55.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000008": {"final_score": 54.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000009": {"final_score": 53.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000010": {"final_score": 52.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000011": {"final_score": 51.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000012": {"final_score": 50.0, "direct_evidence": 2, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": True},
        "CAND_2000013": {"final_score": 49.0, "direct_evidence": 1, "notice_period_days": 30, "interview_completion": 0.85, "top10_eligible": False},
    }
    candidates = [
        _candidate(
            candidate_id,
            notice=payloads[candidate_id]["notice_period_days"],
            interview_completion=payloads[candidate_id]["interview_completion"],
        )
        for candidate_id in payloads
    ]
    ranker = CandidateRanker(scorer=StubScorer(payloads))

    first_run = ranker.process_stream(candidates)["submission_rows"]
    second_run = ranker.process_stream(list(reversed(candidates)))["submission_rows"]

    first_ids = [row["candidate_id"] for row in first_run]
    second_ids = [row["candidate_id"] for row in second_run]

    assert first_ids == second_ids
    assert all(candidate_id != "CAND_2000002" for candidate_id in first_ids[:10])
    assert "CAND_2000002" == first_ids[10]
    assert all(row["reasoning"].strip() for row in first_run[:10])


def test_ranker_excludes_hard_excluded_candidates_and_breaks_ties_deterministically():
    payloads = {
        "CAND_3000001": {"final_score": 88.0, "direct_evidence": 3, "notice_period_days": 45, "interview_completion": 0.8, "top10_eligible": False},
        "CAND_3000002": {"final_score": 88.0, "direct_evidence": 4, "notice_period_days": 60, "interview_completion": 0.7, "top10_eligible": False},
        "CAND_3000003": {"final_score": 88.0, "direct_evidence": 4, "notice_period_days": 30, "interview_completion": 0.6, "top10_eligible": False},
        "CAND_3000004": {"final_score": 88.0, "direct_evidence": 4, "notice_period_days": 30, "interview_completion": 0.9, "top10_eligible": False},
        "CAND_3000005": {"final_score": 91.0, "direct_evidence": 5, "notice_period_days": 30, "interview_completion": 0.9, "hard_excluded": True},
    }
    candidates = [
        _candidate(
            candidate_id,
            notice=payloads[candidate_id]["notice_period_days"],
            interview_completion=payloads[candidate_id]["interview_completion"],
        )
        for candidate_id in payloads
    ]
    ranker = CandidateRanker(scorer=StubScorer(payloads))

    rows = ranker.process_stream(candidates)["submission_rows"]
    candidate_ids = [row["candidate_id"] for row in rows]

    assert "CAND_3000005" not in candidate_ids
    assert candidate_ids[:4] == [
        "CAND_3000004",
        "CAND_3000003",
        "CAND_3000002",
        "CAND_3000001",
    ]


def test_ranker_flags_manual_review_candidates_from_soft_signals():
    payloads = {
        "CAND_4000001": {
            "final_score": 88.0,
            "direct_evidence": 4,
            "notice_period_days": 120,
            "interview_completion": 0.8,
            "soft_flags": ["LONG_NOTICE_PERIOD: Notice period is 120 days"],
            "top10_eligible": False,
        },
        "CAND_4000002": {
            "final_score": 87.0,
            "direct_evidence": 4,
            "notice_period_days": 30,
            "interview_completion": 0.8,
            "top10_eligible": True,
        },
    }
    candidates = [
        _candidate(
            candidate_id,
            notice=payloads[candidate_id]["notice_period_days"],
            interview_completion=payloads[candidate_id]["interview_completion"],
        )
        for candidate_id in payloads
    ]
    ranker = CandidateRanker(scorer=StubScorer(payloads), shortlist_size=2, audit_size=2)

    result = ranker.process_stream(candidates)

    assert result["duplicate_reasoning_count"] == 0
    assert "CAND_4000001" in result["manual_review_candidates"]
