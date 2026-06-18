# Phase 3 Log: JD and Feature Correction

Date: 2026-06-18

## Scope

This phase corrected two upstream issues:

1. `src/jd_profile.py` previously used a generic regex parser and did not model the actual Senior AI Engineer - Founding Team role.
2. `src/feature_extractor.py` previously collapsed candidate fields into one text blob, which erased source context and made skill-list keywords look equivalent to career-description evidence.

Protected modules were intentionally left unchanged in this phase:

- `src/scorer.py`
- `src/ranker.py`
- `src/reasoning.py`
- `src/trust_checks.py`

## Changes Made

### JD Profile

- Replaced the heuristic parser with a deterministic structured role profile.
- Added normalized term groups for retrieval, ranking, vector search, evaluation, Python quality, fine-tuning, product experience, consulting penalties, title classes, location tiers, and specialization filters.
- Added a fixed evaluation date of `2026-06-18`.

### Feature Extraction

- Preserved source boundaries for:
  - profile title
  - headline
  - summary
  - skills list
  - career titles
  - career descriptions
  - certifications
  - education
- Added separate skill-list vs career-description evidence features for:
  - retrieval
  - ranking
  - vector databases
  - evaluation
  - fine-tuning
  - Python
- Added derived features for:
  - production and scale evidence
  - total career months
  - applied ML ratio
  - product and consulting ratios
  - current hands-on technical role
  - career trajectory
  - CV/speech/robotics dominance
  - recent AI pivot under 12 months
  - normalized location tier
  - platform activity and verification signals
  - GitHub score without synthetic defaults

## Test Coverage Added

- New `tests/test_jd_profile.py`
- Expanded `tests/test_feature_extractor.py`
- Coverage now includes:
  - JD profile structure
  - source-aware evidence separation
  - missing GitHub handling
  - product vs consulting ratios
  - location normalization
  - nontechnical candidates with AI keyword stuffing
  - backend engineers with real retrieval evidence in career descriptions

## Schema Assumptions

- `career_history[].duration_months` is the authoritative duration input for ratio features.
- `career_history` order is normalized by `start_date` before trajectory logic is applied.
- `redrob_signals.github_activity_score = -1` means GitHub not linked and must remain distinct from low-but-present activity.
- `profile.location` and `profile.country` are sufficient for deterministic location-tier normalization.
- Optional signal fields can be absent in tests and should resolve to `None`, `False`, or `0.0` depending on the feature type.

## Follow-up

Later phases can now consume higher-signal structured features without revisiting the extraction layer. The next scoring update should use career-description evidence as the primary ranking signal and treat skills-list matches as secondary support only.
