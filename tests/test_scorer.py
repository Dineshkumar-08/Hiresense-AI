"""
Unit tests for the Phase 6 scoring engine.
"""

from __future__ import annotations

from copy import deepcopy

import pytest

from src.scorer import ScoreResult, Scorer


def make_candidate(
    *,
    candidate_id: str,
    current_title: str = "Senior AI Engineer",
    years_of_experience: float = 8.5,
    current_industry: str = "Software",
    location: str = "Bangalore",
    country: str = "India",
    willing_to_relocate: bool = False,
    notice_period_days: int = 30,
    last_active_date: str = "2026-06-10",
    github_activity_score: int = -1,
    open_to_work_flag: bool = True,
    recruiter_response_rate: float = 0.72,
    avg_response_time_hours: int = 12,
    interview_completion_rate: float = 0.90,
    offer_acceptance_rate: float = 0.80,
    profile_completeness_score: int = 92,
    verified_email: bool = True,
    verified_phone: bool = True,
    linkedin_connected: bool = True,
    skill_overrides: list[dict] | None = None,
    career_history: list[dict] | None = None,
) -> dict:
    return {
        "candidate_id": candidate_id,
        "profile": {
            "current_title": current_title,
            "headline": "Senior ML engineer building ranking and retrieval systems",
            "summary": "Production-focused engineer with Python, retrieval, search, and ranking experience.",
            "location": location,
            "country": country,
            "years_of_experience": years_of_experience,
            "current_industry": current_industry,
        },
        "career_history": career_history
        or [
            {
                "title": "Senior AI Engineer",
                "company": "SearchFlow",
                "industry": "Software",
                "description": (
                    "Owned and shipped a production hybrid retrieval and ranking system for candidate search. "
                    "Built embeddings, BM25 plus dense retrieval, Pinecone indexes, NDCG and MRR evaluation, "
                    "Python services, latency tuning, and recruiter feedback loops for 1M profiles."
                ),
                "start_date": "2023-01-01",
                "end_date": None,
                "duration_months": 42,
                "is_current": True,
            },
            {
                "title": "ML Engineer",
                "company": "Relevate",
                "industry": "Software",
                "description": (
                    "Built recommendation and retrieval pipelines with FAISS, semantic search, and A/B testing. "
                    "Deployed ranking models serving real users with offline benchmark coverage."
                ),
                "start_date": "2020-01-01",
                "end_date": "2022-12-31",
                "duration_months": 36,
                "is_current": False,
            },
            {
                "title": "Backend Engineer",
                "company": "ScaleHire",
                "industry": "Software",
                "description": (
                    "Built Python APIs and data pipelines supporting search relevance and production feature delivery."
                ),
                "start_date": "2018-01-01",
                "end_date": "2019-12-31",
                "duration_months": 24,
                "is_current": False,
            },
        ],
        "skills": skill_overrides
        or [
            {"name": "Python", "proficiency": "expert", "duration_months": 84, "endorsements": 10},
            {"name": "Embeddings", "proficiency": "advanced", "duration_months": 36, "endorsements": 6},
            {"name": "Vector Search", "proficiency": "advanced", "duration_months": 30, "endorsements": 4},
            {"name": "Pinecone", "proficiency": "advanced", "duration_months": 24, "endorsements": 2},
            {"name": "FAISS", "proficiency": "advanced", "duration_months": 24, "endorsements": 2},
            {"name": "NDCG", "proficiency": "advanced", "duration_months": 18, "endorsements": 1},
            {"name": "MRR", "proficiency": "advanced", "duration_months": 18, "endorsements": 1},
        ],
        "education": [
            {
                "institution": "State Technical University",
                "degree": "B.Tech",
                "field_of_study": "Computer Science",
                "tier": "tier_3",
            }
        ],
        "redrob_signals": {
            "profile_completeness_score": profile_completeness_score,
            "last_active_date": last_active_date,
            "open_to_work_flag": open_to_work_flag,
            "recruiter_response_rate": recruiter_response_rate,
            "avg_response_time_hours": avg_response_time_hours,
            "notice_period_days": notice_period_days,
            "willing_to_relocate": willing_to_relocate,
            "github_activity_score": github_activity_score,
            "interview_completion_rate": interview_completion_rate,
            "offer_acceptance_rate": offer_acceptance_rate,
            "verified_email": verified_email,
            "verified_phone": verified_phone,
            "linkedin_connected": linkedin_connected,
            "skill_assessment_scores": {"python": 90, "retrieval": 85},
        },
    }


def keyword_stuffed_candidate() -> dict:
    return make_candidate(
        candidate_id="KW-STUFFED",
        current_title="Marketing Manager",
        years_of_experience=6.0,
        current_industry="Manufacturing",
        career_history=[
            {
                "title": "Marketing Manager",
                "company": "BrandCo",
                "industry": "Manufacturing",
                "description": "Led campaigns, content strategy, and digital growth initiatives.",
                "start_date": "2022-01-01",
                "end_date": None,
                "duration_months": 54,
                "is_current": True,
            },
            {
                "title": "Content Writer",
                "company": "LeadGen Agency",
                "industry": "Marketing",
                "description": "Created website copy, campaign assets, and event content.",
                "start_date": "2020-01-01",
                "end_date": "2021-12-31",
                "duration_months": 24,
                "is_current": False,
            },
        ],
        skill_overrides=[
            {"name": "Embeddings", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
            {"name": "Vector Search", "proficiency": "advanced", "duration_months": 8, "endorsements": 0},
            {"name": "Pinecone", "proficiency": "advanced", "duration_months": 6, "endorsements": 0},
            {"name": "FAISS", "proficiency": "advanced", "duration_months": 6, "endorsements": 0},
            {"name": "Python", "proficiency": "advanced", "duration_months": 10, "endorsements": 0},
        ],
    )


@pytest.fixture
def scorer() -> Scorer:
    return Scorer()


def test_strong_production_retrieval_candidate_scores_high(scorer: Scorer):
    candidate = make_candidate(candidate_id="STRONG-PROD")
    result = scorer.score_candidate(candidate)

    assert isinstance(result, ScoreResult)
    assert result.hard_excluded is False
    assert result.technical_core >= 30.0
    assert result.base_score >= 75.0
    assert result.final_score > 75.0
    assert result.top10_eligible is True


def test_keyword_stuffed_nontechnical_candidate_is_hard_excluded(scorer: Scorer):
    result = scorer.score_candidate(keyword_stuffed_candidate())

    assert result.hard_excluded is True
    assert result.final_score == 0.0
    assert any("KEYWORD_STUFFED_NONTECHNICAL_PROFILE" in flag for flag in result.hard_flags)


def test_skill_only_vector_db_candidate_is_capped(scorer: Scorer):
    candidate = make_candidate(
        candidate_id="SKILL-ONLY",
        current_title="Software Engineer",
        career_history=[
            {
                "title": "Software Engineer",
                "company": "InfraStack",
                "industry": "Software",
                "description": "Built Python APIs, ETL jobs, dashboards, and internal tooling for data workflows.",
                "start_date": "2022-01-01",
                "end_date": None,
                "duration_months": 54,
                "is_current": True,
            },
            {
                "title": "Backend Engineer",
                "company": "InfraStack",
                "industry": "Software",
                "description": "Maintained microservices, queues, and reporting pipelines for internal teams.",
                "start_date": "2018-01-01",
                "end_date": "2021-12-31",
                "duration_months": 48,
                "is_current": False,
            },
        ],
        skill_overrides=[
            {"name": "Python", "proficiency": "expert", "duration_months": 72, "endorsements": 8},
            {"name": "Embeddings", "proficiency": "advanced", "duration_months": 18, "endorsements": 0},
            {"name": "Qdrant", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
            {"name": "Vector Search", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
            {"name": "NDCG", "proficiency": "advanced", "duration_months": 8, "endorsements": 0},
        ],
    )

    result = scorer.score_candidate(candidate)

    assert result.hard_excluded is False
    assert result.technical_core <= 14.0
    assert result.top10_eligible is False
    assert any("AI_SKILLS_WITHOUT_CAREER_EVIDENCE" in flag for flag in result.soft_flags)


def test_strong_description_evidence_beats_skill_only_match(scorer: Scorer):
    description_candidate = make_candidate(
        candidate_id="DESC-STRONG",
        current_title="Backend Engineer",
        skill_overrides=[
            {"name": "Python", "proficiency": "expert", "duration_months": 84, "endorsements": 10},
            {"name": "Elasticsearch", "proficiency": "advanced", "duration_months": 18, "endorsements": 1},
        ],
    )
    skill_only_candidate = make_candidate(
        candidate_id="DESC-SKILL-ONLY",
        current_title="Software Engineer",
        career_history=[
            {
                "title": "Software Engineer",
                "company": "ToolsHub",
                "industry": "Software",
                "description": "Built internal Python tooling, ETL, billing workflows, and admin dashboards.",
                "start_date": "2021-01-01",
                "end_date": None,
                "duration_months": 66,
                "is_current": True,
            }
        ],
        skill_overrides=[
            {"name": "Python", "proficiency": "expert", "duration_months": 72, "endorsements": 10},
            {"name": "Embeddings", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
            {"name": "Pinecone", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
            {"name": "FAISS", "proficiency": "advanced", "duration_months": 12, "endorsements": 0},
        ],
    )

    strong_result = scorer.score_candidate(description_candidate)
    weak_result = scorer.score_candidate(skill_only_candidate)

    assert strong_result.technical_core > weak_result.technical_core
    assert strong_result.final_score > weak_result.final_score


def test_consulting_only_weak_candidate_scores_lower_than_consulting_with_ownership(scorer: Scorer):
    consulting_only = make_candidate(
        candidate_id="CONSULTING-WEAK",
        current_industry="IT Services",
        career_history=[
            {
                "title": "Senior Engineer",
                "company": "Accenture",
                "industry": "IT Services",
                "description": "Supported enterprise analytics delivery, stakeholder updates, and migration tasks.",
                "start_date": "2021-01-01",
                "end_date": None,
                "duration_months": 66,
                "is_current": True,
            },
            {
                "title": "Engineer",
                "company": "TCS",
                "industry": "Consulting",
                "description": "Worked on data integration, reporting, and issue resolution for client projects.",
                "start_date": "2018-01-01",
                "end_date": "2020-12-31",
                "duration_months": 36,
                "is_current": False,
            },
        ],
        skill_overrides=[
            {"name": "Python", "proficiency": "advanced", "duration_months": 48, "endorsements": 2},
            {"name": "Machine Learning", "proficiency": "advanced", "duration_months": 24, "endorsements": 0},
        ],
    )
    consulting_with_ownership = make_candidate(
        candidate_id="CONSULTING-OWNERSHIP",
        current_industry="IT Services",
        career_history=[
            {
                "title": "Lead Engineer",
                "company": "Accenture",
                "industry": "IT Services",
                "description": (
                    "Owned and shipped a retrieval-based candidate matching service for a recruiting client, "
                    "deployed Python APIs, vector indexes, and NDCG evaluation in production."
                ),
                "start_date": "2021-01-01",
                "end_date": None,
                "duration_months": 66,
                "is_current": True,
            },
            {
                "title": "Engineer",
                "company": "TCS",
                "industry": "Consulting",
                "description": "Built search APIs and backend services for enterprise product delivery.",
                "start_date": "2018-01-01",
                "end_date": "2020-12-31",
                "duration_months": 36,
                "is_current": False,
            },
        ],
    )

    weak_result = scorer.score_candidate(consulting_only)
    strong_result = scorer.score_candidate(consulting_with_ownership)

    assert any("CONSULTING_ONLY_PROFILE" in flag for flag in weak_result.soft_flags)
    assert all("CONSULTING_ONLY_PROFILE" not in flag for flag in strong_result.soft_flags)
    assert strong_result.final_score > weak_result.final_score


def test_inactive_strong_candidate_gets_half_availability_multiplier(scorer: Scorer):
    active = scorer.score_candidate(make_candidate(candidate_id="ACTIVE"))
    inactive = scorer.score_candidate(
        make_candidate(candidate_id="INACTIVE", last_active_date="2025-11-01")
    )

    assert inactive.availability_multiplier == 0.50
    assert inactive.top10_eligible is False
    assert inactive.final_score < active.final_score


def test_international_candidate_willing_to_relocate_can_remain_top10_eligible(scorer: Scorer):
    candidate = make_candidate(
        candidate_id="INTL-RELO",
        location="San Francisco",
        country="United States",
        willing_to_relocate=True,
    )
    result = scorer.score_candidate(candidate)

    assert result.location_logistics >= 4.0
    assert result.top10_eligible is True


def test_missing_github_is_neutral(scorer: Scorer):
    missing = scorer.score_candidate(make_candidate(candidate_id="GH-MISSING", github_activity_score=-1))
    present = scorer.score_candidate(make_candidate(candidate_id="GH-PRESENT", github_activity_score=96))

    assert missing.final_score == present.final_score
    assert missing.evidence_summary["github"]["missing_is_neutral"] is True


def test_long_notice_period_reduces_logistics_and_adds_soft_flag(scorer: Scorer):
    normal = scorer.score_candidate(make_candidate(candidate_id="NOTICE-30", notice_period_days=30))
    long_notice = scorer.score_candidate(make_candidate(candidate_id="NOTICE-120", notice_period_days=120))

    assert long_notice.location_logistics < normal.location_logistics
    assert any("LONG_NOTICE_PERIOD" in flag for flag in long_notice.soft_flags)


def test_cv_only_candidate_is_not_top10_eligible(scorer: Scorer):
    candidate = make_candidate(
        candidate_id="CV-ONLY",
        current_title="Computer Vision Engineer",
        current_industry="AI/ML",
        career_history=[
            {
                "title": "Computer Vision Engineer",
                "company": "VisionLab",
                "industry": "AI/ML",
                "description": (
                    "Built YOLO object detection, OCR, ASR, and speech recognition pipelines for robotics perception."
                ),
                "start_date": "2021-01-01",
                "end_date": None,
                "duration_months": 66,
                "is_current": True,
            },
            {
                "title": "ML Engineer",
                "company": "VisionLab",
                "industry": "AI/ML",
                "description": "Worked on image classification, segmentation, and autonomous systems perception.",
                "start_date": "2018-01-01",
                "end_date": "2020-12-31",
                "duration_months": 36,
                "is_current": False,
            },
        ],
        skill_overrides=[
            {"name": "YOLO", "proficiency": "expert", "duration_months": 48, "endorsements": 3},
            {"name": "Speech Recognition", "proficiency": "advanced", "duration_months": 24, "endorsements": 1},
            {"name": "Python", "proficiency": "expert", "duration_months": 72, "endorsements": 8},
        ],
    )

    result = scorer.score_candidate(candidate)

    assert any("CV_SPEECH_ROBOTICS_ONLY" in flag for flag in result.soft_flags)
    assert result.top10_eligible is False


def test_hard_excluded_candidate_scores_zero(scorer: Scorer):
    candidate = make_candidate(
        candidate_id="HARD-EXCLUDED",
        skill_overrides=[
            {"name": "Python", "proficiency": "expert", "duration_months": 0, "endorsements": 0},
            {"name": "Pinecone", "proficiency": "expert", "duration_months": 0, "endorsements": 0},
            {"name": "FAISS", "proficiency": "expert", "duration_months": 0, "endorsements": 0},
        ],
    )
    result = scorer.score_candidate(candidate)

    assert result.hard_excluded is True
    assert result.final_score == 0.0
    assert any("EXPERT_ZERO_DURATION_HARD" in flag for flag in result.hard_flags)


def test_top10_eligibility_requires_direct_description_evidence(scorer: Scorer):
    eligible = scorer.score_candidate(make_candidate(candidate_id="TOP10-YES"))
    not_eligible = scorer.score_candidate(
        make_candidate(
            candidate_id="TOP10-NO",
            career_history=[
                {
                    "title": "ML Engineer",
                    "company": "ProdCo",
                    "industry": "Software",
                    "description": "Built internal ML tooling and notebooks for experimentation and analytics.",
                    "start_date": "2020-01-01",
                    "end_date": None,
                    "duration_months": 78,
                    "is_current": True,
                }
            ],
            skill_overrides=[
                {"name": "Embeddings", "proficiency": "advanced", "duration_months": 18, "endorsements": 1},
                {"name": "Vector Search", "proficiency": "advanced", "duration_months": 18, "endorsements": 1},
                {"name": "Python", "proficiency": "expert", "duration_months": 72, "endorsements": 5},
            ],
        )
    )

    assert eligible.top10_eligible is True
    assert not_eligible.top10_eligible is False


def test_top10_eligibility_requires_current_role_alignment_and_practical_notice(scorer: Scorer):
    current_role_mismatch = make_candidate(
        candidate_id="TOP10-CURRENT-MISMATCH",
        career_history=[
            {
                "title": "AI Engineer",
                "company": "OpsCo",
                "industry": "Software",
                "description": "Built churn prediction pipelines, MLflow tracking, and Kubeflow orchestration for retention models.",
                "start_date": "2024-01-01",
                "end_date": None,
                "duration_months": 30,
                "is_current": True,
            },
            {
                "title": "ML Engineer",
                "company": "SearchCo",
                "industry": "Software",
                "description": "Owned search ranking, Pinecone retrieval, and NDCG evaluation for candidate matching.",
                "start_date": "2021-01-01",
                "end_date": "2023-12-31",
                "duration_months": 36,
                "is_current": False,
            },
        ],
    )
    long_notice = make_candidate(candidate_id="TOP10-LONG-NOTICE", notice_period_days=90)

    mismatch_result = scorer.score_candidate(current_role_mismatch)
    long_notice_result = scorer.score_candidate(long_notice)

    assert mismatch_result.top10_eligible is False
    assert long_notice_result.top10_eligible is False


@pytest.mark.parametrize(
    "candidate_builder",
    [
        lambda: make_candidate(candidate_id="BOUND-STRONG"),
        lambda: make_candidate(candidate_id="BOUND-INACTIVE", last_active_date="2025-11-01"),
        keyword_stuffed_candidate,
        lambda: make_candidate(
            candidate_id="BOUND-CV",
            current_title="Computer Vision Engineer",
            career_history=[
                {
                    "title": "Computer Vision Engineer",
                    "company": "VisionLab",
                    "industry": "AI/ML",
                    "description": "Built YOLO, OCR, ASR, and segmentation models for robotics.",
                    "start_date": "2021-01-01",
                    "end_date": None,
                    "duration_months": 66,
                    "is_current": True,
                }
            ],
            skill_overrides=[
                {"name": "YOLO", "proficiency": "expert", "duration_months": 36, "endorsements": 3},
                {"name": "Python", "proficiency": "expert", "duration_months": 72, "endorsements": 4},
            ],
        ),
    ],
)
def test_score_bounds(scorer: Scorer, candidate_builder):
    result = scorer.score_candidate(candidate_builder())

    assert 0.0 <= result.base_score <= 100.0
    assert 0.0 <= result.final_score <= 105.0


def test_deterministic_repeated_scoring(scorer: Scorer):
    candidate = make_candidate(candidate_id="DETERMINISTIC")
    result_a = scorer.score_candidate(deepcopy(candidate))
    result_b = scorer.score_candidate(deepcopy(candidate))
    result_c = scorer.score_candidate(deepcopy(candidate))

    assert result_a.to_dict() == result_b.to_dict() == result_c.to_dict()
