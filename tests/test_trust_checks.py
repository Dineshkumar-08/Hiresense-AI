"""
Unit tests for trust checks.
"""

from __future__ import annotations

from copy import deepcopy

from src.trust_checks import TrustChecker


def make_candidate(
    *,
    years_of_experience: float = 6.0,
    current_title: str = "Senior AI Engineer",
    country: str = "India",
    skills=None,
    career_history=None,
    profile_overrides=None,
    signal_overrides=None,
):
    candidate = {
        "candidate_id": "CAND_0000001",
        "profile": {
            "anonymized_name": "Candidate One",
            "headline": "Built retrieval and ranking systems",
            "summary": "Hands-on ML engineer with production retrieval experience.",
            "location": "Bangalore, Karnataka",
            "country": country,
            "years_of_experience": years_of_experience,
            "current_title": current_title,
            "current_company": "ProductCo",
            "current_company_size": "201-500",
            "current_industry": "Software",
        },
        "career_history": career_history
        or [
            {
                "company": "ProductCo",
                "title": "Senior AI Engineer",
                "start_date": "2020-01-01",
                "end_date": None,
                "duration_months": 72,
                "is_current": True,
                "industry": "Software",
                "company_size": "201-500",
                "description": (
                    "Built and deployed semantic retrieval, hybrid search, BM25 + vector ranking, "
                    "and NDCG evaluation pipelines in production using Python."
                ),
            }
        ],
        "education": [],
        "skills": skills
        or [
            {"name": "Python", "proficiency": "expert", "endorsements": 3, "duration_months": 72},
            {"name": "Retrieval", "proficiency": "advanced", "endorsements": 2, "duration_months": 48},
            {"name": "Ranking", "proficiency": "advanced", "endorsements": 2, "duration_months": 36},
            {"name": "FAISS", "proficiency": "advanced", "endorsements": 1, "duration_months": 24},
        ],
        "redrob_signals": {
            "profile_completeness_score": 85,
            "signup_date": "2020-01-01",
            "last_active_date": "2026-06-01",
            "open_to_work_flag": True,
            "profile_views_received_30d": 12,
            "applications_submitted_30d": 3,
            "recruiter_response_rate": 0.65,
            "avg_response_time_hours": 18,
            "skill_assessment_scores": {"Python": 88},
            "connection_count": 120,
            "endorsements_received": 10,
            "notice_period_days": 30,
            "expected_salary_range_inr_lpa": {"min": 20, "max": 30},
            "preferred_work_mode": "hybrid",
            "willing_to_relocate": True,
            "github_activity_score": 45,
            "search_appearance_30d": 25,
            "saved_by_recruiters_30d": 6,
            "interview_completion_rate": 0.9,
            "offer_acceptance_rate": 0.8,
            "verified_email": True,
            "verified_phone": True,
            "linkedin_connected": True,
        },
    }
    if profile_overrides:
        candidate["profile"].update(profile_overrides)
    if signal_overrides:
        candidate["redrob_signals"].update(signal_overrides)
    return candidate


def assert_has_flag(flags, code: str) -> None:
    assert any(flag.startswith(f"{code}:") for flag in flags), flags


def assert_lacks_flag(flags, code: str) -> None:
    assert all(not flag.startswith(f"{code}:") for flag in flags), flags


def test_expert_zero_duration_soft_penalty():
    candidate = make_candidate(
        skills=[
            {"name": "Python", "proficiency": "expert", "endorsements": 0, "duration_months": 0},
            {"name": "FAISS", "proficiency": "expert", "endorsements": 0, "duration_months": 0},
            {"name": "Ranking", "proficiency": "advanced", "endorsements": 1, "duration_months": 24},
        ]
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is False
    assert_has_flag(assessment.soft_flags, "EXPERT_ZERO_DURATION_SOFT")
    assert assessment.soft_penalty_points >= 12.0


def test_legitimate_expert_skill_stays_clean():
    candidate = make_candidate()
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is False
    assert_lacks_flag(assessment.hard_flags + assessment.soft_flags, "EXPERT_ZERO_DURATION_SOFT")
    assert assessment.trust_multiplier == 1.0


def test_keyword_stuffed_nontechnical_profile_is_hard_excluded():
    candidate = make_candidate(
        years_of_experience=8.0,
        current_title="Marketing Manager",
        career_history=[
            {
                "company": "BrandCo",
                "title": "Marketing Manager",
                "start_date": "2018-01-01",
                "end_date": None,
                "duration_months": 96,
                "is_current": True,
                "industry": "Manufacturing",
                "company_size": "501-1000",
                "description": "Led campaigns, agency planning, outreach, and brand partnerships.",
            }
        ],
        skills=[
            {"name": "Embeddings", "proficiency": "advanced", "endorsements": 0, "duration_months": 12},
            {"name": "FAISS", "proficiency": "advanced", "endorsements": 0, "duration_months": 12},
            {"name": "Python", "proficiency": "advanced", "endorsements": 0, "duration_months": 12},
        ],
        profile_overrides={"current_industry": "Manufacturing"},
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is True
    assert_has_flag(assessment.hard_flags, "KEYWORD_STUFFED_NONTECHNICAL_PROFILE")


def test_valid_technical_profile_not_hard_excluded():
    assessment = TrustChecker().assess(make_candidate())
    assert assessment.hard_excluded is False
    assert_lacks_flag(assessment.hard_flags, "KEYWORD_STUFFED_NONTECHNICAL_PROFILE")


def test_severe_career_overlap_is_hard_excluded():
    candidate = make_candidate(
        years_of_experience=6.0,
        career_history=[
            {
                "company": "Alpha",
                "title": "Senior Software Engineer",
                "start_date": "2020-01-01",
                "end_date": "2022-12-31",
                "duration_months": 36,
                "is_current": False,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built backend search APIs.",
            },
            {
                "company": "Beta",
                "title": "Lead ML Engineer",
                "start_date": "2021-01-01",
                "end_date": "2023-01-01",
                "duration_months": 24,
                "is_current": False,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built ranking services.",
            },
        ],
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is True
    assert_has_flag(assessment.hard_flags, "SEVERE_OVERLAPPING_EMPLOYMENT")


def test_moderate_career_overlap_soft_flags_only():
    candidate = make_candidate(
        years_of_experience=5.0,
        career_history=[
            {
                "company": "Alpha",
                "title": "Software Engineer",
                "start_date": "2021-01-01",
                "end_date": "2022-05-31",
                "duration_months": 17,
                "is_current": False,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built backend APIs.",
            },
            {
                "company": "Beta",
                "title": "ML Engineer",
                "start_date": "2022-01-01",
                "end_date": None,
                "duration_months": 53,
                "is_current": True,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built retrieval pipelines and deployed ranking services.",
            },
        ],
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is False
    assert_has_flag(assessment.soft_flags, "MODERATE_OVERLAPPING_EMPLOYMENT")


def test_thin_career_history_flag():
    candidate = make_candidate(years_of_experience=12.0)
    assessment = TrustChecker().assess(candidate)
    assert_has_flag(assessment.soft_flags, "THIN_CAREER_HISTORY")


def test_suspicious_skill_inflation_flag():
    many_skills = [
        {"name": f"Skill{i}", "proficiency": "advanced", "endorsements": 1, "duration_months": 12}
        for i in range(1, 21)
    ]
    candidate = make_candidate(skills=many_skills)
    assessment = TrustChecker().assess(candidate)
    assert_has_flag(assessment.soft_flags, "SUSPICIOUS_SKILL_COUNT")


def test_missing_verifications_reduce_multiplier():
    candidate = make_candidate(
        signal_overrides={
            "verified_email": False,
            "verified_phone": False,
            "linkedin_connected": False,
        }
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.trust_multiplier == 0.8


def test_behavioral_contradiction_reduces_multiplier():
    candidate = make_candidate(
        signal_overrides={
            "recruiter_response_rate": 0.92,
            "avg_response_time_hours": 240,
        }
    )
    assessment = TrustChecker().assess(candidate)
    assert_has_flag(assessment.soft_flags, "BEHAVIORAL_CONTRADICTION")
    assert assessment.trust_multiplier == 0.95


def test_consulting_only_profile_soft_flag():
    candidate = make_candidate(
        years_of_experience=8.0,
        career_history=[
            {
                "company": "Infosys",
                "title": "Senior Engineer",
                "start_date": "2018-01-01",
                "end_date": None,
                "duration_months": 96,
                "is_current": True,
                "industry": "IT Services",
                "company_size": "10001+",
                "description": "Worked on client delivery, reporting, and support operations.",
            }
        ],
        skills=[
            {"name": "Python", "proficiency": "advanced", "endorsements": 1, "duration_months": 36},
            {"name": "TensorFlow", "proficiency": "advanced", "endorsements": 1, "duration_months": 24},
        ],
    )
    assessment = TrustChecker().assess(candidate)
    assert_has_flag(assessment.soft_flags, "CONSULTING_ONLY_PROFILE")


def test_cv_only_candidate_soft_flag():
    candidate = make_candidate(
        current_title="Computer Vision Engineer",
        career_history=[
            {
                "company": "VisionCo",
                "title": "Computer Vision Engineer",
                "start_date": "2020-01-01",
                "end_date": None,
                "duration_months": 72,
                "is_current": True,
                "industry": "AI/ML",
                "company_size": "51-200",
                "description": "Built object detection, YOLO, OCR, and speech recognition pipelines.",
            }
        ],
        skills=[
            {"name": "YOLO", "proficiency": "expert", "endorsements": 2, "duration_months": 48},
            {"name": "OCR", "proficiency": "advanced", "endorsements": 2, "duration_months": 36},
        ],
    )
    assessment = TrustChecker().assess(candidate)
    assert_has_flag(assessment.soft_flags, "CV_SPEECH_ROBOTICS_ONLY")


def test_international_candidate_with_relocation_is_not_flagged():
    candidate = make_candidate(
        country="United States",
        signal_overrides={"willing_to_relocate": True},
        profile_overrides={"location": "Seattle, Washington"},
    )
    assessment = TrustChecker().assess(candidate)
    assert_lacks_flag(assessment.soft_flags, "INTERNATIONAL_WITHOUT_RELOCATION")


def test_invalid_career_dates_hard_exclude():
    candidate = make_candidate(
        career_history=[
            {
                "company": "BrokenCo",
                "title": "ML Engineer",
                "start_date": "2023-15-01",
                "end_date": "2024-01-01",
                "duration_months": 12,
                "is_current": False,
                "industry": "Software",
                "company_size": "51-200",
                "description": "Built ranking jobs.",
            }
        ]
    )
    assessment = TrustChecker().assess(candidate)
    assert assessment.hard_excluded is True
    assert_has_flag(assessment.hard_flags, "INVALID_CAREER_DATES")


def test_verify_remains_backward_compatible():
    checker = TrustChecker()
    passed, flags = checker.verify(make_candidate())
    assert passed is True
    assert isinstance(flags, list)
