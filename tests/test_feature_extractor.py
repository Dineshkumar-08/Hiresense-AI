from src.feature_extractor import FeatureExtractor


def test_feature_extractor_returns_phase_2_candidate_fields() -> None:
    candidate = {
        "candidate_id": "CAND_0000001",
        "profile": {
            "headline": "Senior AI Engineer",
            "summary": "Built retrieval and ranking systems.",
            "location": "Pune",
            "country": "India",
            "years_of_experience": 6.5,
            "current_title": "ML Engineer",
            "current_industry": "HR Tech",
        },
        "career_history": [
            {
                "company": "Redrob",
                "title": "ML Engineer",
                "description": "Owned vector search and ranking pipelines.",
            },
            {
                "company": "Acme",
                "title": "Data Engineer",
                "description": "Built Spark data pipelines.",
            },
        ],
        "education": [
            {
                "institution": "IIT Delhi",
                "degree": "B.Tech",
                "field_of_study": "Computer Science",
            }
        ],
        "skills": [
            {"name": "Python"},
            {"name": "Retrieval"},
            {"name": "Milvus"},
        ],
        "certifications": [
            {"name": "AWS ML Specialty", "issuer": "AWS", "year": 2024}
        ],
        "redrob_signals": {
            "profile_completeness_score": 92.5,
            "open_to_work_flag": True,
            "recruiter_response_rate": 0.84,
            "notice_period_days": 30,
            "preferred_work_mode": "hybrid",
            "willing_to_relocate": True,
            "github_activity_score": 61.0,
            "last_active_date": "2026-06-10",
            "verified_email": True,
            "verified_phone": True,
            "linkedin_connected": False,
            "ignored_field": "should not appear",
        },
    }

    extracted = FeatureExtractor().extract(candidate)

    assert extracted["candidate_id"] == "CAND_0000001"
    assert extracted["current_title"] == "ML Engineer"
    assert extracted["headline"] == "Senior AI Engineer"
    assert extracted["summary"] == "Built retrieval and ranking systems."
    assert extracted["location"] == "Pune"
    assert extracted["country"] == "India"
    assert extracted["total_experience"] == 6.5
    assert extracted["current_industry"] == "HR Tech"
    assert extracted["career_titles"] == ["ML Engineer", "Data Engineer"]
    assert extracted["career_descriptions"] == [
        "Owned vector search and ranking pipelines.",
        "Built Spark data pipelines.",
    ]
    assert extracted["companies"] == ["Redrob", "Acme"]
    assert extracted["skills"] == ["Python", "Retrieval", "Milvus"]
    assert extracted["certifications"] == ["AWS ML Specialty | AWS | 2024"]
    assert extracted["education"] == ["IIT Delhi | B.Tech | Computer Science"]
    assert "ignored_field" not in extracted["redrob_signals"]
    assert "ML Engineer" in extracted["candidate_text"]
    assert "profile_completeness_score: 92.5" in extracted["candidate_text"]


def test_feature_extractor_keeps_scoring_compatibility() -> None:
    jd_profile = {
        "min_experience_years": 5.0,
        "max_experience_years": 9.0,
        "required_skills": ["Python", "SQL"],
        "preferred_skills": ["Milvus"],
    }
    candidate = {
        "profile": {"years_of_experience": 6.0},
        "skills": [{"name": "Python"}, {"name": "Milvus"}],
        "education": [{"tier": "tier_2"}],
        "redrob_signals": {
            "skill_assessment_scores": {"Python": 88.0},
            "profile_completeness_score": 80.0,
            "github_activity_score": 55.0,
            "recruiter_response_rate": 0.5,
            "notice_period_days": 45,
            "open_to_work_flag": True,
        },
    }

    features = FeatureExtractor(jd_profile).extract_scoring_features(candidate)

    assert features["exp_years"] == 6.0
    assert features["exp_deficit"] == 0.0
    assert features["exp_surplus"] == 0.0
    assert features["required_skills_match_ratio"] == 0.5
    assert features["preferred_skills_match_ratio"] == 1.0
    assert features["avg_relevant_assessment_score"] == 88.0
    assert features["education_tier"] == 2
    assert features["open_to_work"] == 1.0
