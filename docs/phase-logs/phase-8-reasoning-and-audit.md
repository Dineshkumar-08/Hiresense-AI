# Phase 8: Evidence-Backed Reasoning And Top-100 Audit

## Date

2026-06-18

## Scope

Upgraded finalist reasoning to use only candidate-backed evidence, added reasoning quality checks inside the ranking flow, and generated a dedicated `top-100-review.csv` alongside the existing submission and audit outputs.

## Changes

- Replaced the placeholder reasoning generator in `src/reasoning.py` with evidence-backed reasoning assembly.
- Selected the strongest career-description sentence per shortlisted candidate using retrieval, ranking, vector-search, evaluation, and engineering evidence terms.
- Forced every reasoning string to include:
  - one concrete technical strength from career history
  - one practical hiring signal or one explicit gap
- Kept reasoning grounded to available evidence only:
  - current or recent title
  - years of experience
  - career-description evidence
  - product-side context when supported
  - location, relocation, notice period, activity, and trust or gap flags
- Removed the older template-style fallback text from `src/ranker.py` and routed shortlist reasoning through the new reasoning module.
- Added deterministic reasoning de-duplication so shortlisted candidates do not share identical reasoning strings.
- Added shortlist reasoning checks in `src/ranker.py` for:
  - non-empty reasoning
  - minimum useful length
  - duplicate reasoning detection
  - unsupported claim detection
  - top-10 description-evidence coverage
  - hard-excluded shortlist protection
- Added `top-100-review.csv` generation with:
  - `rank`
  - `candidate_id`
  - `final_score`
  - `top10_eligible`
  - `reasoning`
  - `strongest_evidence`
  - `primary_gap`
  - `hard_flags`
  - `soft_flags`
  - `review_status`
  - `reviewer_notes`
- Kept `review_status` fixed at `pending` and `reviewer_notes` fixed at an empty string for manual review workflow compatibility.
- Expanded `tests/test_submission_format.py` to verify:
  - unique reasoning strings
  - minimum reasoning length
  - review CSV generation
  - required review columns
  - pending review state defaults
  - manual-review surfacing for flagged candidates

## Verification

- `python -m pytest --basetemp .pytest-temp\phase8-full`
  - Result: `50 passed`
- `python rank.py --candidates data/candidates.jsonl --out outputs/submission.csv --audit-out outputs/top-200-audit.csv`
  - Result: completed successfully and regenerated:
    - `outputs/submission.csv`
    - `outputs/top-200-audit.csv`
    - `outputs/top-100-review.csv`
- `python scripts/validate_run.py outputs/submission.csv`
  - Result: `Submission is valid.`

## Run Notes

- Duplicate reasoning count in the final submission: `0`
- Candidates requiring manual review in the top 100: `31`
- The new reasoning intentionally points back to career-history evidence first, then closes with one practical signal or one gap so the shortlist remains audit-friendly.
