# HireSense AI

HireSense AI is an offline, deterministic candidate ranking system for the India Runs Intelligent Candidate Discovery & Ranking Challenge. The ranking step consumes `data/job_description.docx` and `data/candidates.jsonl`, produces a top-100 CSV shortlist, and stays within the challenge's CPU-only, no-network, sub-300-second, sub-16-GB constraints.

## Setup

Use Python 3.14 or another compatible Python 3.10+ interpreter.

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Exact Commands

Ranking command:

```bash
python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --out outputs/submission.csv --audit-out outputs/top-200-audit.csv
```

Official validator command:

```bash
python data/validate_submission.py outputs/FINAL_SUBMISSION.csv
```

Full Phase 12 freeze and deterministic reproduction command:

```bash
python scripts/final_validation.py
```

Test command:

```bash
python -m pytest
```

## Final Outputs

- Final frozen submission: `outputs/FINAL_SUBMISSION.csv`
- Validation report: `outputs/final-validation-report.md`
- Runtime benchmark: `outputs/final-runtime-benchmark.md`
- Phase log: `docs/phase-logs/phase-12-submission-freeze.md`

## Phase 12 Results

Three full ranking runs completed successfully and produced identical submission hashes.

| Run | Runtime (s) | Peak RSS (GB) | SHA-256 |
| --- | --- | --- | --- |
| Run 1 | 197.62 | 0.0455 | `0d3c48730a8f125a80df7623fddc9b4c779b47032c3ab94448935d007949c91e` |
| Run 2 | 200.79 | 0.0457 | `0d3c48730a8f125a80df7623fddc9b4c779b47032c3ab94448935d007949c91e` |
| Run 3 | 201.44 | 0.0342 | `0d3c48730a8f125a80df7623fddc9b4c779b47032c3ab94448935d007949c91e` |

Validator result:

- `python data/validate_submission.py outputs/FINAL_SUBMISSION.csv` -> `Submission is valid.`

Constraint verification summary:

- Exactly 100 rows: passed
- Ranks 1-100: passed
- No duplicate IDs: passed
- Non-increasing scores: passed
- Non-empty varied reasoning: passed
- No hard-excluded candidate: passed
- No unsupported reasoning claims: passed
- Runtime below 300 seconds: passed
- Memory below 16 GB: passed
- No network/API usage: passed
- CPU-only execution: passed

## Architecture Summary

The ranking pipeline is intentionally simple and fully local:

1. `src/data_loader.py` streams the 100,000-candidate JSONL dataset and reads the DOCX job description.
2. `src/jd_profile.py` converts the job description into a deterministic structured profile.
3. `src/feature_extractor.py`, `src/trust_checks.py`, and `src/scorer.py` compute source-aware fit, logistics, and trust signals.
4. `src/ranker.py` keeps bounded candidate heaps, applies deterministic tie-breaking, and writes the submission, audit, and review CSVs.
5. `src/reasoning.py` generates evidence-backed shortlist reasoning while avoiding unsupported claims and duplicate text.

## Offline / No-Network Statement

The ranking step does not call hosted APIs, external embedding services, or any network resource. Phase 12 validation reran the full pipeline three times with network primitives explicitly blocked (`socket`, `urllib`, and `http.client`) and observed zero network attempts.

## CPU-Only Statement

The ranking step runs in a single local Python process on CPU only. Phase 12 validation forced `CUDA_VISIBLE_DEVICES=-1` and observed no GPU-related runtime modules loaded.

## Deterministic Reproduction Instructions

1. Run `python scripts/final_validation.py`.
2. Confirm that `outputs/phase12-run1-submission.csv`, `outputs/phase12-run2-submission.csv`, and `outputs/phase12-run3-submission.csv` share the same SHA-256 hash.
3. Confirm that `outputs/FINAL_SUBMISSION.csv` is copied from the validated output and passes `python data/validate_submission.py outputs/FINAL_SUBMISSION.csv`.
4. Confirm that the expected frozen hash is `0d3c48730a8f125a80df7623fddc9b4c779b47032c3ab94448935d007949c91e`.

On PowerShell, you can re-check the frozen file hash with:

```powershell
Get-FileHash outputs/FINAL_SUBMISSION.csv -Algorithm SHA256
```

## Hosted Streamlit Sandbox

HireSense AI includes a visual, interactive Streamlit sandbox to preview and debug the candidate ranking pipeline on small datasets (up to 100 candidates).

### Local Execution

To run the Streamlit app locally:

1. Ensure requirements are installed:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the application:
   ```bash
   streamlit run app.py
   ```
3. Open `http://localhost:8501` in your browser.

### Docker Execution

To build and run the sandbox inside a secure Docker container:

1. Build the Docker image:
   ```bash
   docker build -t hiresense-ai-sandbox .
   ```
2. Run the container:
   ```bash
   docker run -p 8501:8501 hiresense-ai-sandbox
   ```
3. Access `http://localhost:8501` in your web browser.

### Streamlit Cloud Deployment

To deploy this app to Streamlit Community Cloud:

1. Push your repository code (including `app.py`, `src/`, `data/job_description.docx`, `demo/`, `requirements.txt`) to GitHub.
2. Sign in to [Streamlit Share](https://share.streamlit.io/).
3. Click "New App", select your GitHub repository, branch, and specify `app.py` as the entrypoint.
4. Click "Deploy". The application will automatically build and deploy.

### Sandbox Limitations

- **Dataset Size:** The sandbox restricts uploads to a maximum of 100 candidates to prevent browser/server performance degradation.
- **Full Run Confirmation:** The sandbox is only intended for demonstration and verification on small samples. Running the full 100,000-candidate ranking dataset still requires executing the production entrypoint:
  ```bash
  python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --out outputs/submission.csv --audit-out outputs/top-200-audit.csv
  ```
- **CPU & Offline Constraints:** The app is configured for CPU-only processing and requires zero network access during ranking.

## AI Tools Declaration

AI-assisted development tools were used during engineering and documentation work for this repository, including OpenAI Codex for implementation support, validation scripting, and README/report updates. No AI model or hosted API is used during the ranking runtime itself; submission generation is fully offline and deterministic.

