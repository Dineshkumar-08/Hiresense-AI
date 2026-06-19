# Phase 10: Ranking Calibration v3

## Date

2026-06-18

## Scope

Calibrated the ranking against the competition-review findings without hardcoding candidate IDs, while keeping the pipeline offline, deterministic, and CPU-only.

## Changes

- Removed the artificial `+1000` top-10 submission score boost in `src/ranker.py`.
- Tightened `top10_eligible` in `src/scorer.py` so top-10 candidates now require:
  - direct current-role alignment to retrieval, ranking, recommendation, vector-search, or evaluation work
  - practical activity and notice-period signals
  - production or ownership evidence from career descriptions
  - ranking or evaluation evidence in career descriptions
  - stronger product-context confidence
- Reduced retrieval-only inflation by capping the retrieval component when ranking evidence is absent.
- Improved deterministic tie-breakers in `src/ranker.py` to prefer ranking, evaluation, production, notice period, interview completion, and GitHub activity before candidate ID.
- Upgraded `src/reasoning.py` so reasoning:
  - stays candidate-specific
  - mentions current-role mismatch when the best evidence is older
  - fills `primary_gap` with the most material missing signal instead of leaving it blank
- Expanded tests to cover:
  - no top-10 score inflation
  - current-role alignment and notice-period gating for top-10 eligibility

## Verification

- `python -m pytest --basetemp .pytest-temp\\phase10-full`
  - Result: `51 passed`
- `python rank.py --candidates data/candidates.jsonl --out outputs/submission-v3.csv --audit-out outputs/top-200-audit-v3.csv`
  - Result:
    - processed `100000` candidates
    - skipped `12269` hard exclusions
    - saw `263` top-10-eligible candidates
    - runtime `301.95` seconds
    - validator `PASS`
- `python scripts/validate_run.py outputs/submission.csv`
  - Result: `Submission is valid.`

## Output Artifacts

- `outputs/submission-v3.csv`
- `outputs/top-200-audit-v3.csv`
- `outputs/top-100-review-v3.csv`
- `outputs/ranking-calibration-comparison.md`
- refreshed canonical outputs:
  - `outputs/submission.csv`
  - `outputs/top-200-audit.csv`
  - `outputs/top-100-review.csv`

## Ranking Impact

- Top-10 removals: `CAND_0069905`, `CAND_0046525`, `CAND_0027691`
- Top-10 additions: `CAND_0079387`, `CAND_0080766`, `CAND_0043228`
- Top-50 set changes:
  - added `CAND_0011327`
  - removed `CAND_0040887`
- Top-100 set changes:
  - added `CAND_0024620`, `CAND_0024466`, `CAND_0079284`, `CAND_0096142`
  - removed `CAND_0016163`, `CAND_0036184`, `CAND_0027801`, `CAND_0076251`

## Constraints Check

- Offline: satisfied
- No external APIs or hosted LLM calls: satisfied
- No downloaded models: satisfied
- CPU-only deterministic ranking: satisfied
