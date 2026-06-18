# Cost Optimization Analysis

This document details the cost structure and compute assumptions of the HireSense AI candidate ranking system.

## 1. Zero-Cost Inference Model

Since the challenge requires offline ranking with no hosted LLMs or network API calls:
- **API Call Cost**: \$0.00 (No OpenAI, Anthropic, or proprietary APIs).
- **Network Bandwidth**: \$0.00 (All data is localized).
- **Execution Cost**: Bound strictly to local CPU runtime on target test machines.

## 2. Resource Allocation and Training Trade-offs

Any model refinement or parameter tuning is executed offline prior to submission:
- **Pre-processing / Training**: One-off offline compilation of skill patterns or TF-IDF weights on developer hardware.
- **Inference Complexity**: The scoring pipeline has an algorithmic complexity of $O(N)$ where $N$ is the number of candidates (100,000). Linear parsing guarantees predictable, optimized resource consumption on standard CPU configurations.
