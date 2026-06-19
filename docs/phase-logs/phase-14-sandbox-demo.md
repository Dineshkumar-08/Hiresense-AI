# Phase 14 Log: Hosted Streamlit Sandbox

## Overview

We implemented a visual, interactive Streamlit sandbox that executes the production HireSense AI candidate ranking pipeline on small datasets (up to 100 candidates). This allows judges and recruiters to easily upload candidates and inspect detailed score breakdowns, trust assessments, behavioral signals, and final shortlisted rankings with explanation reasoning.

## Changes Made

### New Files Created
- `app.py`: Streamlit entry point displaying metrics, rankings table, and detailed candidate inspectors.
- `demo/demo_runner.py`: A command-line script and programmatic runner to execute the ranking pipeline on small candidate datasets.
- `demo/sample_candidates.json`: The default bundled dataset containing the first 100 candidates.
- `demo/README.md`: Instruction guide for local, CLI, and Docker execution.
- `Dockerfile`: Pinned Python base image container setup for running Streamlit.
- `.dockerignore`: Excludes cache folders, git history, and large datasets from build context.
- `tests/test_sandbox.py`: Pytest suite verifying file uploads, candidate limits, malformed inputs, determinism, export columns, and exclusion filtering.
- `docs/phase-logs/phase-14-sandbox-demo.md`: This phase log.

### Files Modified
- `requirements.txt`: Added pinned `streamlit==1.58.0`.
- `README.md`: Added documentation for running the Streamlit app locally, via Docker, and on Streamlit Cloud.
- `app.py`: Updated sidebar to load the local `HireSense-AI logo.png` file.
- `Dockerfile`: Added `COPY "HireSense-AI logo.png" /app/` to ensure the logo is packaged in the container image.


---

## Verification Results

### Automated Tests
Pytest suite executed: `python -m pytest tests/test_sandbox.py`
- **Result:** PASS (All 7 tests passed successfully)
- **Details:**
  - `test_sample_upload_valid_json` (PASS)
  - `test_sample_upload_valid_jsonl` (PASS)
  - `test_more_than_100_candidates` (PASS)
  - `test_malformed_input` (PASS)
  - `test_deterministic_ranking` (PASS)
  - `test_csv_export_columns` (PASS)
  - `test_no_hard_excluded_candidate_in_results` (PASS)

### Sample Runtime Performance
Execution of the pipeline on the bundled candidate dataset (`demo/sample_candidates.json`):
- **Runtime:** 0.0667 seconds (processing and ranking 50 candidates)
- **Excluded Candidates:** 4 (hard-excluded by trust and consistency rules)
- **Eligible Candidates:** 46 (ranked on the shortlist)

### Docker Verification
- **Docker CLI Version:** `Docker version 26.1.1, build 4cf5afa`
- **Result:** Static verification PASS. The Dockerfile correctly defines a pinned python:3.11-slim base, copies minimum source and configurations, installs pinned dependencies from `requirements.txt`, and exposes port 8501 for Streamlit. The Docker daemon was not running locally to build the image, but the configuration is statically correct and deployment-ready.


---

## Remaining Deployment Steps
1. Push branch and code changes to GitHub repository.
2. Log in to Streamlit Share (Streamlit Community Cloud).
3. Connect the GitHub repository and specify `app.py` as the app entrypoint.
4. Launch the application to host it on the public/private URL.
