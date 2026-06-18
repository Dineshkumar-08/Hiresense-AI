# Scoring Methodology

This phase leaves `src/scorer.py`, `src/ranker.py`, `src/reasoning.py`, and `src/rank.py` unchanged. It adds a conservative trust layer in `src/trust_checks.py` so later scoring phases can distinguish genuine career evidence from contradictions, stuffing, and honeypot-style profiles without over-excluding legitimate candidates.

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

## 7. Phase 5 Trust Layer

`src/trust_checks.py` now produces a structured `TrustAssessment`:

- `hard_excluded`
- `hard_flags`
- `soft_flags`
- `trust_multiplier`
- `soft_penalty_points`
- `audit_details`

The trust layer is deterministic and uses the fixed evaluation date `2026-06-18`.

### Hard checks

- Expert skill claims with `duration_months = 0`
  - `>= 3` contradictions: hard exclusion
  - `1-2` contradictions: severe soft penalty
- Invalid or impossible career dates
  - invalid ISO dates
  - non-current roles with missing end dates
  - end date before start date
- Severe unexplained full-time employment overlaps
  - large overlapping intervals are excluded
  - moderate overlaps are soft-flagged
- Severe experience mismatch
  - compares claimed `years_of_experience` against unique observed career timeline months
  - only extreme mismatch is excluded
  - moderate mismatch is soft-flagged
- Keyword-stuffed nontechnical profiles
  - current title and full title history are nontechnical
  - career descriptions show no technical evidence
  - AI/retrieval evidence appears only in the skills list
- Implausible seniority
  - majority-senior title histories with implausibly low total experience are flagged conservatively

### Soft checks

- Suspicious skill count
- All skills advanced/expert with zero endorsements
- More than 10 years of experience with only one career entry
- Profile completeness below 40 with 15 or more skills
- Strong AI skill-list match with zero AI evidence in career descriptions
- Entire consulting/services career without product ownership evidence
- Recent AI pivot under 12 months with no prior ML history
- CV/speech/robotics-dominant profile without retrieval/search/ranking evidence
- Response-rate and response-time contradiction
- Non-India candidate without willingness to relocate
- Inactive profile
- Long notice period

### Trust multiplier

Base multiplier comes only from verification coverage:

- `3` verified channels: `1.00`
- `2`: `0.95`
- `1`: `0.90`
- `0`: `0.80`

Small extra reductions are reserved for internal consistency contradictions such as:

- advanced/expert claims with zero endorsements
- very high response rate paired with very slow response time

The multiplier is bounded to `[0.65, 1.00]`, and all adjustments are written into `audit_details`.
