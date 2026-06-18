# Security and Constraints

This document details how HireSense AI satisfies the strict runtime constraints mandated by the competition challenge rules.

## 1. Constraint Summary

- **Hardware**: CPU execution only. No GPU/TPU acceleration.
- **Network**: Strict air-gapped system. Zero internet/API/LLM calls allowed.
- **Resource Bounds**: Maximum memory consumption of 16 GB RAM.
- **Time Window**: Maximum pipeline execution duration of 5 minutes (300 seconds).
- **Shortlist Volume**: Output must contain exactly 100 candidate records.

## 2. Technical Mitigation Strategies

### Memory Optimization
- **Problem**: Loading 100,000 candidate profile JSON records directly can cause memory overheads, approaching or exceeding 16 GB.
- **Solution**: The `data_loader.py` module uses standard Python **Generators** (`yield`) to stream records line-by-line. Candidates are evaluated on-the-fly and only the high-scoring shortlist is kept in memory.

### Speed and Computational Efficiency
- **Problem**: Natural Language Processing on 100,000 rows can be slow.
- **Solution**: We avoid heavy neural models (like deep Transformers) or hosted APIs. All feature extraction, skill matches, and text profiling are processed using fast string matches, compiled regex objects, and local dictionary operations.

### Air-gapped Operations
- **Problem**: Inability to pull online weights, call embeddings, or verify coordinates online.
- **Solution**: All mapping configurations, skill ontologies, and dictionary terms are packed inside the code directory. No dynamic network requests are performed during execution.

## 3. Phase 5 Trust-Layer Constraints

The Phase 5 trust layer in `src/trust_checks.py` is designed to stay within the same sandbox limits:

- **Offline only**: it relies only on candidate JSON fields, the local JD term dictionaries, and a fixed evaluation date.
- **Deterministic**: no `datetime.now()`, no randomness, and no dependency on external company-founding knowledge.
- **CPU-efficient**: checks are simple date parsing, interval overlap inspection, string-term matching, and lightweight aggregation.
- **Streaming-compatible**: each candidate can be assessed independently, so the ranker can keep streaming over `candidates.jsonl` without loading the whole file into memory.
- **Auditable**: every hard or soft flag includes an explanation, and `audit_details` records the exact multiplier and penalty decisions.

### Conservative Exclusion Policy

Hard exclusions are intentionally narrow:

- extreme expert-with-zero-duration contradictions
- invalid or impossible career dates
- severe unexplained overlapping employment
- extreme experience mismatch
- clearly nontechnical keyword-stuffed profiles
- highly implausible seniority compression

Moderate inconsistencies stay in the soft-flag path so legitimate candidates are not wrongly removed from consideration.
