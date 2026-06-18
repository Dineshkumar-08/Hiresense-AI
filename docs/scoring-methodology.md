# Scoring Methodology

This phase does not change `src/scorer.py`, `src/ranker.py`, `src/reasoning.py`, or `src/trust_checks.py`. Instead, it corrects the upstream job-description profile and candidate feature extraction so later scoring phases can distinguish genuine career evidence from keyword stuffing.

## 1. JD Profile

`src/jd_profile.py` now returns a deterministic structured profile for the `Senior AI Engineer - Founding Team` role. The profile contains:

- A fixed evaluation date: `2026-06-18`
- Experience targets: `5-9` years with a `7` year ideal midpoint
- Required and preferred skill lists for compatibility with the existing scorer
- Term groups for:
  - retrieval and embeddings
  - ranking and recommendation
  - vector databases and hybrid search
  - evaluation terms such as `NDCG`, `MRR`, `MAP`, and `A/B testing`
  - production and scale evidence
  - Python engineering quality
  - LLM fine-tuning: `LoRA`, `QLoRA`, `PEFT`
  - product/startup signals
  - consulting-company penalties
  - strong AI titles, adjacent technical titles, and nontechnical titles
  - CV, speech, and robotics-only signals
  - location tiers and normalized synonyms

The parser is intentionally deterministic for this role and does not depend on heuristic regex extraction.

## 2. Source-Aware Candidate Extraction

`src/feature_extractor.py` no longer relies on one flattened candidate text blob as its primary representation. Instead, it preserves separate source buckets:

- `profile_title`
- `headline`
- `summary`
- `skills_list`
- `career_titles`
- `career_descriptions`
- `certifications`
- `education`

These sources are stored under `source_texts`, and derived features are computed from the relevant source rather than from mixed text.

## 3. Derived Evidence Features

The extractor emits separate description-vs-skill evidence for the role’s highest-signal technical areas:

- `retrieval_*`
- `ranking_*`
- `vector_db_*`
- `evaluation_*`
- `fine_tuning_*`
- `python_*`

Each family includes:

- `*_career_description_evidence`
- `*_skills_evidence`
- `*_career_description_present`
- `*_skills_present`

This preserves the distinction between:

- a candidate who listed `FAISS` or `Embeddings` in skills
- a candidate whose role description says they built and deployed retrieval systems

Additional technical evidence includes:

- `production_deployment_evidence`
- `scale_metrics_evidence`

## 4. Derived Career and Logistics Features

The extractor now also derives:

- `total_career_months`
- `applied_ml_career_ratio`
- `product_company_ratio`
- `consulting_company_ratio`
- `current_hands_on_technical_role`
- `career_trajectory_score`
- `career_trajectory_label`
- `cv_speech_robotics_dominance`
- `recent_ai_pivot_under_12_months`
- `normalized_location_tier`
- `normalized_location_tier_label`
- `notice_period_days`
- `willing_to_relocate`
- `days_since_active`
- `open_to_work_status`
- `response_rate`
- `interview_completion`
- `offer_acceptance`
- `profile_completeness`
- `verification_count`
- `github_score`

## 5. Safety and Determinism Rules

The implementation follows these phase rules:

- Missing GitHub stays `-1` or `None`; it is never defaulted to `50` in the extractor.
- Missing dates and signals remain `None` where appropriate.
- All calculations are offline and CPU-efficient.
- No `datetime.now()` calls are used; date-based features use the fixed configurable evaluation date.
- Ratio features are based on observed career months only and use `0.0` when the denominator is missing.

## 6. Compatibility With Current Scorer

`extract_scoring_features()` still returns the legacy scorer inputs:

- `required_skills_match_ratio`
- `preferred_skills_match_ratio`
- `avg_relevant_assessment_score`
- `exp_*`
- `education_tier`
- `profile_completeness`
- `github_activity`
- `response_rate`
- `notice_period`
- `open_to_work`

It now also includes the new derived features so future scoring phases can consume them without another extractor rewrite.
