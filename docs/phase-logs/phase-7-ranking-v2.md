# Phase 7: Ranking Engine v2

## Date

2026-06-18

## Scope

Implemented a streaming Phase 7 ranker in `src/ranker.py`, replaced the placeholder CLI flow in `rank.py`, updated validation wiring in `scripts/validate_run.py`, and expanded submission-format coverage in `tests/test_submission_format.py`.

## Changes

- Streamed all candidates from `data/candidates.jsonl` instead of stopping at a mock subset.
- Scored every candidate through the existing Phase 6 extractor, trust checker, and scorer without materially changing those modules.
- Kept memory bounded with two small heaps:
  - a general finalist heap for the strongest overall candidates
  - a top-10-eligible heap used to reserve the first 10 slots for the strongest top-10-ready profiles
- Preserved enough retained context for audit and finalist reasoning while avoiding storage of the full 100,000-candidate dataset in memory.
- Added deterministic ranking logic with the required preferences:
  - top-10 eligibility prioritized into the first 10 positions
  - remaining candidates ordered by final score
  - deterministic tie handling via direct description evidence, notice period, interview completion, and candidate ID
- Excluded hard-rejected candidates from the final top 100.
- Wrote `outputs/top-200-audit.csv` with the required scoring and audit columns.
- Wrote `outputs/submission.csv` with exactly:
  - `candidate_id`
  - `rank`
  - `score`
  - `reasoning`
- Generated reasoning only for retained finalists to reduce runtime while keeping outputs evidence-based and non-template-like.
- Added `--out` CLI support:
  - `python rank.py --candidates data/candidates.jsonl --out outputs/submission.csv`
- Updated the validation script to call the local official validator at `data/validate_submission.py`.
- Added tests for:
  - exactly 100 rows
  - ranks 1-100
  - no duplicate IDs
  - monotonic scores
  - deterministic ranking
  - no hard-excluded candidates
  - top-10 prioritization
  - deterministic tie-breaking
  - required columns
  - non-empty reasoning

## Verification

- `python -m pytest --basetemp .pytest-temp`
  - Result: `49 passed`
- `python rank.py --candidates data/candidates.jsonl --out outputs/submission.csv --audit-out outputs/top-200-audit.csv`
  - Result: completed successfully
- `python scripts/validate_run.py outputs/submission.csv`
  - Result: `Submission is valid.`

## Full Run Metrics

- Candidates processed: `100000`
- Submission rows: `100`
- Audit rows: `200`
- Top-10 eligible candidates seen during streaming: `1185`
- Top-10 eligible candidates in submission ranks 1-10: `10`
- Hard exclusions skipped: `12269`
- Submission score range: `1093.9070` to `65.8350`
- Final score range in submission: `93.9070` to `65.8350`
- Final score range in audit top 200: `93.9070` to `59.4210`
- Total runtime: `288.81` seconds

## Notes

- The submission `score` is a deterministic ranking score used to preserve top-10 prioritization while keeping the CSV monotonic for validator compliance.
- The raw model score remains available as `final_score` in `outputs/top-200-audit.csv`.
- Reasoning is intentionally compact in this phase but grounded in retained career evidence plus one practical signal or gap.
