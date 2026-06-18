# HireSense AI

An offline, deterministic candidate discovery and ranking system designed for the **India Runs Intelligent Candidate Discovery & Ranking Challenge**.

## 1. Challenge Objective
Build a recruiter-trustable offline candidate ranking engine that parses a target Job Description, processes a profile database of **100,000 candidate records**, evaluates skills, career history, education, and platform activity, and outputs a top-100 candidate shortlist.

---

## 2. Key Constraints & Design Parameters

The engine is engineered around the following strict runtime restrictions:
* **CPU Execution Only**: No access to GPUs, TPUs, or external accelerators.
* **Air-gapped / No Network**: No API requests or hosted LLM calls (e.g. OpenAI, Anthropic, or external embedding servers) are permitted during the ranking execution.
* **Maximum Memory**: 16 GB RAM maximum capacity.
* **Maximum Runtime**: 5 minutes (300 seconds) for reading inputs, feature extraction, scoring, ranking, and writing the final CSV.
* **Strict Shortlist Output**: The final file must contain **exactly 100 candidate records** sorted by score descending, formatted as:
  ```csv
  candidate_id,rank,score,reasoning
  ```

---

## 3. Human-in-the-Loop & Trust Positioning
HireSense AI prioritizes recruiter transparency. Instead of outputting black-box scores, the system generates natural-language explanation justification strings (the `reasoning` column) for each ranked candidate. This allows recruiters to understand why a candidate was ranked at a specific level, facilitating quick manual validation.

---

## 4. Pipeline Architecture

The ranking engine follows a modular, streaming pipeline:
1. **Data Loaders**: Streams candidate records line-by-line using Python Generators to preserve RAM limits under 16GB.
2. **JD Profiling**: Locates required skills, education thresholds, and experience years using local regular expressions and keyword indexes.
3. **Trust Verification**: Evaluates candidate credibility flags (e.g. email/phone verification, overlapping career timelines, or experience mismatches).
4. **Feature Extraction**: Compares candidates against JD profiles to build numeric match feature maps (deficit/surplus calculations).
5. **Weighted Scoring**: Evaluates candidate match metrics (40% skills, 25% experience, 15% education prestige tier, 20% engagement signals).
6. **Tie-Breaker Ranking**: Sorts by score descending and breaks ties using `candidate_id` ascending order, outputting exactly 100 rows.

---

## 5. Project Phases

```
┌───────────────────────────┐      ┌───────────────────────────┐      ┌───────────────────────────┐
│    Phase 1: Foundation    │ ───> │     Phase 2: Core ML      │ ───> │   Phase 3: Optimization   │
│ (Skeleton & Skeletons)    │      │ (Logic & Scoring Engine)  │      │ (Runtime & Tuning Checks) │
└───────────────────────────┘      └───────────────────────────┘      └───────────────────────────┘
```

* **Phase 1: Foundation**: Setup workspace, dependencies, folder structures, entrypoints, and documentation skeletons.
* **Phase 2: Dataset Inspection and Profiling (Completed)**: Implement the streaming loader, inspect the official files, build reusable candidate field extraction, and generate the dataset profile report.
* **Phase 3: Ranking Logic (Planned)**: Implement JD-aware ranking, trust-aware scoring, and deterministic shortlist generation.
* **Phase 4: Resource Tuning (Planned)**: Benchmark runtime and memory on the full dataset and verify the 5-minute / 16 GB constraints.

---

## 6. Installation & Development

Ensure Python 3.10+ is installed.

```bash
# Clone the repository and navigate into the project root
cd hiresense-ai

# Set up a virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

---

## 7. How to Run

### Dataset Profiling

```bash
python scripts/profile_dataset.py
```

This generates:

- `docs/dataset-profile-report.md`

On the official Phase 2 run, the profiler reported:

- `100000` candidates
- `0` malformed JSON lines
- `36.19s` runtime
- `14.22 MB` peak Python memory tracked by `tracemalloc`

### Candidate Ranking Command
The ranking entrypoint remains a later-phase pipeline:

```bash
python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --output outputs/submission.csv
```

### Verification & Profiling Scripts

```bash
# Run unit tests
pytest

# Run the official validator script on outputs
python scripts/validate_run.py

# Benchmark execution times and peak memory usage
python scripts/benchmark_runtime.py
```

## 8. Phase 2 Notes

- The loader in `src/data_loader.py` now streams JSONL one record at a time.
- The reusable extractor in `src/feature_extractor.py` exposes normalized candidate fields and aggregate candidate text without building the final ranker yet.
- The dataset profile report is the main source of truth for Phase 2 inspection findings:
  - [dataset-profile-report.md](/D:/Internal/HireSense%20AI/hiresense-ai/docs/dataset-profile-report.md)
