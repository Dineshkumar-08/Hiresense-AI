# Challenge Alignment: Intelligent Candidate Discovery & Ranking

This document aligns the HireSense AI architectural components with the official competition objectives for the **India Runs Intelligent Candidate Discovery & Ranking Challenge**.

## 1. Challenge Goal
To build an offline, deterministic ranking engine that processes a job description and a dataset of 100,000 candidate profiles to produce a shortlist of the top 100 candidates.

## 2. Match Criteria and System Mapping

| Challenge Target Dimension | HireSense AI Component | Approach & Rationale |
| :--- | :--- | :--- |
| **Job Requirement Fit** | `src/jd_profile.py` | Extracts keywords, required experience range, and key technical skills. |
| **Profile Parsing** | `src/data_loader.py` | Efficiently loads and reads candidate fields from JSONL data. |
| **Comparative Features** | `src/feature_extractor.py` | Derives structured inputs such as experience deficit, skill coverage, and education scores. |
| **Engagement & Trust** | `src/trust_checks.py` | Cross-checks timeline consistency and validates platform responsiveness. |
| **Explainable Output** | `src/reasoning.py` | Generates transparent, recruiter-facing matching logic reasons for the shortlist. |
| **Strict Output Rules** | `src/ranker.py` | Filters candidates, handles ties by ID, and writes exactly 100 valid CSV entries. |

## 3. Human-in-the-Loop Alignment
The final ranking is not a black box. The reasoning column is structured specifically to communicate *why* a candidate is placed at a specific rank, allowing recruiters to quickly verify suitability.
