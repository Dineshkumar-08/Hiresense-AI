from src.feature_extractor import FeatureExtractor
from src.jd_profile import build_structured_jd_profile


def _base_signals(**overrides):
    signals = {
        "profile_completeness_score": 92.5,
        "signup_date": "2025-01-01",
        "last_active_date": "2026-06-10",
        "open_to_work_flag": True,
        "profile_views_received_30d": 12,
        "applications_submitted_30d": 4,
        "recruiter_response_rate": 0.84,
        "avg_response_time_hours": 18,
        "skill_assessment_scores": {"Python": 88.0},
        "connection_count": 110,
        "endorsements_received": 7,
        "notice_period_days": 30,
        "expected_salary_range_inr_lpa": {"min": 25, "max": 35},
        "preferred_work_mode": "hybrid",
        "willing_to_relocate": True,
        "github_activity_score": 61.0,
        "search_appearance_30d": 8,
        "saved_by_recruiters_30d": 2,
        "interview_completion_rate": 0.9,
        "offer_acceptance_rate": 0.75,
        "verified_email": True,
        "verified_phone": True,
        "linkedin_connected": False,
    }
    signals.update(overrides)
    return signals


def _candidate(**overrides):
    candidate = {
        "candidate_id": "CAND_0000001",
        "profile": {
            "anonymized_name": "Candidate One",
            "headline": "Senior AI Engineer",
            "summary": "Built retrieval and ranking systems.",
            "location": "Pune, Maharashtra",
            "country": "India",
            "years_of_experience": 6.5,
            "current_title": "ML Engineer",
            "current_company": "Redrob",
            "current_company_size": "51-200",
            "current_industry": "AI/ML",
        },
        "career_history": [
            {
                "company": "Redrob",
                "title": "ML Engineer",
                "start_date": "2024-01-01",
                "end_date": None,
                "duration_months": 24,
                "is_current": True,
                "industry": "AI/ML",
                "company_size": "51-200",
                "description": "Built hybrid retrieval and ranking pipelines using Pinecone, embeddings, NDCG, MRR, Python APIs, deployed to production for 1M candidates.",
            },
            {
                "company": "Acme SaaS",
                "title": "Data Engineer",
                "start_date": "2021-01-01",
                "end_date": "2023-12-31",
                "duration_months": 36,
                "is_current": False,
                "industry": "SaaS",
                "company_size": "201-500",
                "description": "Built Spark data pipelines and batch ETL.",
            },
        ],
        "education": [
            {
                "institution": "IIT Delhi",
                "degree": "B.Tech",
                "field_of_study": "Computer Science",
                "start_year": 2015,
                "end_year": 2019,
                "tier": "tier_2",
            }
        ],
        "skills": [
            {"name": "Python", "proficiency": "expert", "endorsements": 4, "duration_months": 60},
            {"name": "Retrieval", "proficiency": "advanced", "endorsements": 3, "duration_months": 24},
            {"name": "Milvus", "proficiency": "advanced", "endorsements": 1, "duration_months": 18},
        ],
        "certifications": [
            {"name": "AWS ML Specialty", "issuer": "AWS", "year": 2024}
        ],
        "redrob_signals": _base_signals(),
    }
    candidate.update(overrides)
    return candidate


def test_feature_extractor_returns_source_aware_candidate_fields() -> None:
    extracted = FeatureExtractor(build_structured_jd_profile()).extract(_candidate())

    assert extracted["candidate_id"] == "CAND_0000001"
    assert extracted["profile_title"] == "ML Engineer"
    assert extracted["headline"] == "Senior AI Engineer"
    assert extracted["summary"] == "Built retrieval and ranking systems."
    assert extracted["career_titles"] == ["ML Engineer", "Data Engineer"]
    assert extracted["skills"] == ["Python", "Retrieval", "Milvus"]
    assert "candidate_text" not in extracted
    assert extracted["source_texts"]["skills_list"] == "Python\nRetrieval\nMilvus"
    assert "hybrid retrieval" in extracted["source_texts"]["career_descriptions"]


def test_feature_extractor_keeps_scoring_compatibility() -> None:
    jd_profile = {
        "min_experience_years": 5.0,
        "max_experience_years": 9.0,
        "required_skills": ["Python", "SQL"],
        "preferred_skills": ["Milvus"],
        "term_groups": build_structured_jd_profile()["term_groups"],
        "location_tiers": build_structured_jd_profile()["location_tiers"],
        "evaluation_date": "2026-06-18",
    }
    candidate = _candidate(
        profile={
            "years_of_experience": 6.0,
            "current_title": "ML Engineer",
            "headline": "",
            "summary": "",
            "location": "Pune",
            "country": "India",
            "current_industry": "AI/ML",
            "anonymized_name": "Candidate One",
            "current_company": "Redrob",
            "current_company_size": "51-200",
        },
        skills=[
            {"name": "Python", "proficiency": "expert", "endorsements": 1},
            {"name": "Milvus", "proficiency": "advanced", "endorsements": 1},
        ],
        education=[{"tier": "tier_2"}],
        career_history=[],
        redrob_signals=_base_signals(skill_assessment_scores={"Python": 88.0}),
    )

    features = FeatureExtractor(jd_profile).extract_scoring_features(candidate)

    assert features["exp_years"] == 6.0
    assert features["exp_deficit"] == 0.0
    assert features["exp_surplus"] == 0.0
    assert features["required_skills_match_ratio"] == 0.5
    assert features["preferred_skills_match_ratio"] == 1.0
    assert features["avg_relevant_assessment_score"] == 88.0
    assert features["education_tier"] == 2
    assert features["open_to_work"] == 1.0


def test_skill_list_and_career_description_evidence_stay_separate() -> None:
    candidate = _candidate(
        career_history=[
            {
                "company": "ProductCo",
                "title": "Backend Engineer",
                "start_date": "2024-01-01",
                "end_date": None,
                "duration_months": 18,
                "is_current": True,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built dense retrieval, hybrid search, Qdrant indices, NDCG dashboards, Python services, and deployed them to production.",
            }
        ],
        skills=[
            {"name": "Python", "proficiency": "expert", "endorsements": 2, "duration_months": 36},
            {"name": "Communication", "proficiency": "advanced", "endorsements": 1, "duration_months": 24},
        ],
    )

    derived = FeatureExtractor().extract(candidate)["derived_features"]

    assert derived["retrieval_career_description_evidence"] > 0
    assert derived["retrieval_skills_evidence"] == 0
    assert derived["vector_db_career_description_evidence"] > 0
    assert derived["vector_db_skills_evidence"] == 0
    assert derived["evaluation_career_description_evidence"] > 0
    assert derived["python_career_description_evidence"] > 0
    assert derived["python_skills_evidence"] > 0


def test_missing_github_score_stays_negative_one() -> None:
    candidate = _candidate(redrob_signals=_base_signals(github_activity_score=-1))

    derived = FeatureExtractor().extract(candidate)["derived_features"]
    scoring = FeatureExtractor().extract_scoring_features(candidate)

    assert derived["github_score"] == -1.0
    assert scoring["github_activity"] == -1.0


def test_product_and_consulting_ratios_are_derived_from_career_months() -> None:
    candidate = _candidate(
        career_history=[
            {
                "company": "Acme SaaS",
                "title": "ML Engineer",
                "start_date": "2024-01-01",
                "end_date": None,
                "duration_months": 24,
                "is_current": True,
                "industry": "SaaS",
                "company_size": "51-200",
                "description": "Built ranking services.",
            },
            {
                "company": "Infosys",
                "title": "Senior Engineer",
                "start_date": "2022-01-01",
                "end_date": "2023-12-31",
                "duration_months": 24,
                "is_current": False,
                "industry": "IT Services",
                "company_size": "10001+",
                "description": "Worked on enterprise delivery.",
            },
        ]
    )

    derived = FeatureExtractor().extract(candidate)["derived_features"]

    assert derived["total_career_months"] == 48
    assert derived["product_company_ratio"] == 0.5
    assert derived["consulting_company_ratio"] == 0.5


def test_location_normalization_prefers_jd_cities() -> None:
    candidate = _candidate(
        profile={
            "anonymized_name": "Candidate One",
            "headline": "",
            "summary": "",
            "location": "Noida, Uttar Pradesh",
            "country": "India",
            "years_of_experience": 6.5,
            "current_title": "ML Engineer",
            "current_company": "Redrob",
            "current_company_size": "51-200",
            "current_industry": "AI/ML",
        }
    )

    derived = FeatureExtractor().extract(candidate)["derived_features"]

    assert derived["normalized_location_tier"] == 5
    assert derived["normalized_location_tier_label"] == "pune_noida"


def test_nontechnical_candidate_with_ai_skills_is_identified() -> None:
    candidate = _candidate(
        profile={
            "anonymized_name": "Candidate One",
            "headline": "AI enthusiast",
            "summary": "Interested in LLMs and vector databases.",
            "location": "Delhi, Delhi",
            "country": "India",
            "years_of_experience": 7.0,
            "current_title": "Marketing Manager",
            "current_company": "BrandCo",
            "current_company_size": "201-500",
            "current_industry": "Manufacturing",
        },
        career_history=[
            {
                "company": "BrandCo",
                "title": "Marketing Manager",
                "start_date": "2021-01-01",
                "end_date": None,
                "duration_months": 36,
                "is_current": True,
                "industry": "Manufacturing",
                "company_size": "201-500",
                "description": "Led marketing campaigns and brand strategy.",
            }
        ],
        skills=[
            {"name": "Python", "proficiency": "advanced", "endorsements": 1, "duration_months": 12},
            {"name": "FAISS", "proficiency": "advanced", "endorsements": 1, "duration_months": 12},
            {"name": "Embeddings", "proficiency": "advanced", "endorsements": 1, "duration_months": 12},
        ],
    )

    derived = FeatureExtractor().extract(candidate)["derived_features"]

    assert derived["current_hands_on_technical_role"] == 0
    assert derived["applied_ml_career_ratio"] == 0.0
    assert derived["retrieval_skills_evidence"] > 0
    assert derived["retrieval_career_description_evidence"] == 0


def test_backend_engineer_with_retrieval_descriptions_gets_strong_career_evidence() -> None:
    candidate = _candidate(
        profile={
            "anonymized_name": "Candidate One",
            "headline": "Backend engineer building search systems",
            "summary": "Production search and ranking engineer.",
            "location": "Hyderabad, Telangana",
            "country": "India",
            "years_of_experience": 5.0,
            "current_title": "Backend Engineer",
            "current_company": "SearchCo",
            "current_company_size": "201-500",
            "current_industry": "Software",
        },
        career_history=[
            {
                "company": "SearchCo",
                "title": "Backend Engineer",
                "start_date": "2023-01-01",
                "end_date": None,
                "duration_months": 18,
                "is_current": True,
                "industry": "Software",
                "company_size": "201-500",
                "description": "Built retrieval and ranking services, hybrid BM25 plus dense retrieval, Elasticsearch and Qdrant, offline MAP and NDCG evaluation, production Python APIs, and latency improvements for 1M candidate documents.",
            },
            {
                "company": "InfraCo",
                "title": "Software Engineer",
                "start_date": "2020-01-01",
                "end_date": "2022-12-31",
                "duration_months": 36,
                "is_current": False,
                "industry": "Software",
                "company_size": "501-1000",
                "description": "Built backend services.",
            },
        ],
    )

    derived = FeatureExtractor().extract(candidate)["derived_features"]

    assert derived["retrieval_career_description_evidence"] > 0
    assert derived["ranking_career_description_evidence"] > 0
    assert derived["evaluation_career_description_evidence"] > 0
    assert derived["production_deployment_evidence"] > 0
    assert derived["scale_metrics_evidence"] > 0
    assert derived["current_hands_on_technical_role"] == 1
