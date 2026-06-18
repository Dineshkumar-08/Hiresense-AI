# Phase 6: Scoring Engine v2

## Date

2026-06-18

## Scope

Implemented a deterministic Phase 6 scorer in `src/scorer.py` and expanded scorer coverage in `tests/test_scorer.py`.

## Changes

- Replaced the legacy weighted composite scorer with a source-aware scoring engine.
- Added a structured `ScoreResult` with category scores, trust outputs, evidence summary, and top-10 eligibility.
- Applied the final score formula:
  - `(base_score × availability_multiplier × trust_multiplier) − soft_penalty_points`
- Implemented the required availability multiplier table using the fixed evaluation date.
- Ensured hard-excluded candidates receive `0`.
- Kept missing GitHub neutral.
- Preserved a float-returning `compute_score()` compatibility path for the existing pipeline.
- Added deterministic tests for:
  - strong production retrieval fit
  - keyword-stuffed nontechnical profile
  - skill-only vector DB profile
  - strong description evidence
  - consulting-only weak fit
  - consulting with ownership evidence
  - inactive strong fit
  - international relocation fit
  - missing GitHub neutrality
  - long notice period
  - CV-only dominance
  - hard exclusion
  - top-10 eligibility
  - score bounds
  - repeated deterministic scoring

## Notes

- Trust penalties remain centralized in `src/trust_checks.py` to avoid double penalties.
- Category scores reflect fit; trust controls contradictions, stuffing, and audit risk.
- Top-10 eligibility is intentionally stricter than general scoring to align with the challenge metric emphasis on `NDCG@10`.
