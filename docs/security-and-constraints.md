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
