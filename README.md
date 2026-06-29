# HireSense AI

HireSense AI is an offline, deterministic candidate ranking system for the Redrob Intelligent Candidate Discovery & Ranking Challenge. It reads `data/job_description.docx` and `data/candidates.jsonl`, produces a validated top-100 shortlist CSV, and stays within the challenge's CPU-only, no-network, sub-5-minute constraints.

Repository: [github.com/Dineshkumar-08/Hiresense-AI](https://github.com/Dineshkumar-08/Hiresense-AI)  
Sandbox: [hiresense-ai-demo.streamlit.app](https://hiresense-ai-demo.streamlit.app/)

## Exact Commands

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Ranking command:

```bash
python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --out ./hiresense-ai.csv

or if required with the audit for top 200 use the following command
python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --out ./hiresense-ai.csv --audit-out outputs/top-200-audit.csv
```

Validation command:

```bash
python scripts/final_validation.py
```

Official submission-format validator:

```bash
python data/validate_submission.py ./hiresense-ai.csv
```

## Submission Readiness

- Runtime result: `148.41 seconds` #note : the runtime may vary based on the compute service as of +/- 10%
- Compute mode: CPU-only
- Network policy: no network access during ranking
- AI tools declared: ChatGPT, Claude, Codex, and Antigravity

The ranking pipeline does not call hosted APIs, external embedding services, or any network resource during submission generation. The production run is fully local and deterministic.

## Architecture Summary

`src/data_loader.py` streams the 100,000-candidate dataset and reads the job description. `src/jd_profile.py` converts the JD into a structured target profile. `src/feature_extractor.py`, `src/trust_checks.py`, and `src/scorer.py` compute source-aware fit, logistics, trust, and shortlist quality signals. `src/ranker.py` preserves deterministic ordering and writes the submission and audit outputs. `src/reasoning.py` generates evidence-backed reasoning without unsupported claims.

## Methodology Summary

HireSense AI parses the job description into a structured hiring profile, then streams all candidates through deterministic feature extraction, trust checks, scoring, and tie-breaking. Career-history evidence is weighted more strongly than skill-list keywords so keyword stuffing does not dominate. Final ranking combines technical fit, experience quality, role trajectory, logistics, behavioral availability, and trust consistency to produce an auditable top-100 shortlist.

## Outputs

- Submission CSV: `outputs/submission.csv`
- Final frozen submission: `./hiresense-ai.csv`
- Validation report: `outputs/final-validation-report.md`
- Runtime benchmark: `outputs/final-runtime-benchmark.md`

## Streamlit Demo

Run locally:

```bash
streamlit run app.py
```

The sandbox is intended for small-sample reproducibility and supports up to 100 candidates per run.

## Docker Demo

Build the image:

```bash
docker build -t hiresense-ai-sandbox .
```

Run the container:

```bash
docker run -p 8501:8501 hiresense-ai-sandbox
```

Then open `http://localhost:8501`.
