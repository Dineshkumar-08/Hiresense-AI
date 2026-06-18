from src.jd_profile import build_structured_jd_profile, parse_job_description


def test_jd_profile_is_deterministic_and_structured() -> None:
    profile = build_structured_jd_profile()

    assert profile["title"] == "Senior AI Engineer - Founding Team"
    assert profile["min_experience_years"] == 5.0
    assert profile["max_experience_years"] == 9.0
    assert profile["evaluation_date"] == "2026-06-18"
    assert "retrieval_embeddings" in profile["term_groups"]
    assert "ranking_recommendation" in profile["term_groups"]
    assert "vector_db_hybrid_search" in profile["term_groups"]
    assert "evaluation" in profile["term_groups"]
    assert "fine_tuning" in profile["term_groups"]
    assert "product_startup_experience" in profile["term_groups"]
    assert "consulting_companies" in profile["term_groups"]
    assert "strong_ai_titles" in profile["term_groups"]
    assert "adjacent_technical_titles" in profile["term_groups"]
    assert "nontechnical_titles" in profile["term_groups"]
    assert "cv_speech_robotics_only" in profile["term_groups"]
    assert profile["normalized_terms"]["rag"] == "retrieval"
    assert profile["location_tiers"]["pune_noida"]["tier"] == 5


def test_parse_job_description_returns_fixed_phase_profile() -> None:
    jd_text = "Completely different text should still map to the phase role."

    profile = parse_job_description(jd_text)

    assert profile["title"] == "Senior AI Engineer - Founding Team"
    assert "python" in profile["required_skills"]
    assert "lora" in profile["preferred_skills"]
