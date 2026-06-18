# Scoring Methodology

This document outlines the evaluation functions, weights, and ranking policies implemented inside `src/scorer.py`.

## 1. Score Formula Structure

The match score is calculated as a weighted average of four major sub-dimensions:

$$\text{Final Score} = w_1 \cdot \text{SkillMatch} + w_2 \cdot \text{ExpFit} + w_3 \cdot \text{EduPrestige} + w_4 \cdot \text{Engagement}$$

### Default Weights Configuration

- **Skill Match ($w_1 = 0.40$)**: Overlap ratio of required skills (60%), preferred skills (20%), and relevant platform assessment performance (20%).
- **Experience Fit ($w_2 = 0.25$)**: Penalizes deviations from the target experience range specified in the Job Description. Deficits are penalized heavily; surplus experience is penalized slightly to avoid over-qualification.
- **Education ($w_3 = 0.15$)**: Maps university tiering to a score from 20 to 100.
- **Engagement ($w_4 = 0.20$)**: Evaluates profile completeness, quick recruiter response rates, and GitHub activity scores.

## 2. Dynamic Adjustments (Planned)

In subsequent phases, we plan to implement:
- **Keyword Boosts**: Dynamic weighting based on JD term frequency.
- **Notice Period Modifiers**: Down-ranking candidates with notice periods exceeding 90 days if the JD emphasizes an immediate joint requirement.

## 3. Tie-Breaking Protocol

Per the official competition specifications in `validate_submission.py`, candidate sorting is governed by:
1. **Match Score** (Descending order)
2. **Candidate ID** (Ascending alphanumeric order, e.g. `CAND_0000001` before `CAND_0000002`)

Our custom `CandidateRanker.select_top_k()` resolves ties explicitly by applying this two-tier sorting pattern.
