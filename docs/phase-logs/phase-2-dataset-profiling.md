# Phase Log: Phase 2 - Dataset Profiling

## Overview

- **Timestamp**: 2026-06-18
- **Goal**: Inspect the official challenge dataset and supporting specs, then build Phase 2 utilities for safe streaming, profiling, and reusable candidate field extraction.

## Files Read

- `data/candidate_schema.json`
- `data/candidates.jsonl`
- `data/job_description.docx`
- `data/redrob_signals_doc.docx`
- `data/submission_spec.docx`
- `data/sample_submission.csv`
- `data/validate_submission.py`

## Implementation Completed

1. **Streaming data loader**
   - Replaced the placeholder candidate loader in `src/data_loader.py`.
   - Added a standard-library DOCX text extractor.
   - Added `JSONLStreamStats` to track yielded, blank, and malformed lines.
   - Ensured the loader yields one candidate at a time and never materializes the full JSONL file.

2. **Dataset profiler**
   - Implemented `scripts/profile_dataset.py`.
   - Generated [dataset-profile-report.md](/D:/Internal/HireSense%20AI/hiresense-ai/docs/dataset-profile-report.md) from the full `100000`-record file.
   - Captured runtime and approximate peak Python memory via `tracemalloc`.

3. **Reusable feature extraction**
   - Replaced the scoring-only extractor behavior in `src/feature_extractor.py` with a reusable candidate field extractor.
   - Preserved a compatibility method, `extract_scoring_features`, so the existing scoring pipeline still imports cleanly.

4. **Tests**
   - Rewrote `tests/test_data_loader.py` around real streaming and malformed-line handling.
   - Rewrote `tests/test_feature_extractor.py` around the Phase 2 extraction contract and scoring compatibility.

## Measured Results

- Dataset count: `100000`
- Malformed JSON lines: `0`
- Structurally incomplete top-level records: `0`
- Profiling runtime: `36.19s`
- Peak Python memory observed by `tracemalloc`: `14.22 MB`

## Important Findings

- The dataset is structurally clean at the JSON/root-schema level.
- Current titles are dominated by non-AI roles, which supports the JD warning that naive keyword matching will fail.
- Only `994` current titles contain obvious AI/ML-oriented title keywords.
- `64637` candidates have no linked GitHub activity (`github_activity_score = -1`).
- `64661` candidates are not open to work.
- `24887` candidates are outside India, so location and relocation logic will matter later.
- No records were missing career history, and current profile titles/companies aligned cleanly with the current role in career history.

## Deferred Work

- No final ranker logic was built in this phase.
- No external models, APIs, or network-dependent tools were introduced.
- Ranking, feature weighting, and candidate selection remain for later phases.
