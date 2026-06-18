# Scoring Methodology

Phase 6 replaces the legacy weighted scorer in `src/scorer.py` with a deterministic, source-aware scoring engine that consumes the Phase 5 feature extraction and trust outputs.

## 1. Design Goals

- Keep scoring fully offline and deterministic.
- Weight career-description evidence much more heavily than skill-list evidence.
- Cap skill-only matches so keyword stuffing cannot dominate.
- Use the fixed evaluation date `2026-06-18`.
- Reuse `trust_multiplier` and `soft_penalty_points` from `src/trust_checks.py`.
- Hard-excluded candidates always score `0`.
- Missing GitHub remains neutral and is never defaulted to `50`.
- Avoid double-penalizing trust issues inside the base category score.

## 2. Returned Score Shape

`Scorer.score_candidate(...)` now returns a `ScoreResult` containing:

- `candidate_id`
- `technical_core`
- `experience_quality`
- `role_trajectory`
- `location_logistics`
- `behavioral_fit`
- `base_score`
- `availability_multiplier`
- `trust_multiplier`
- `soft_penalty_points`
- `final_score`
- `hard_excluded`
- `hard_flags`
- `soft_flags`
- `evidence_summary`
- `top10_eligible`

`Scorer.compute_score(...)` remains as the float-compatible path and returns `final_score`.

## 3. Category Caps

The base score is capped at `100`:

- Technical Core: `40`
- Experience Quality: `25`
- Role & Trajectory: `15`
- Location & Logistics: `10`
- Behavioral Fit: `10`

### Technical Core

This category is source-aware. Career-description evidence is scored with much higher weight than skills evidence.

- Retrieval/ranking production evidence: `16`
- Evaluation framework evidence: `8`
- Vector DB / search infra evidence: `8`
- Python engineering evidence: `4`
- Fine-tuning evidence: `4`

If a signal appears only in the skills list, the component is capped at a small fraction of the category maximum. Description evidence unlocks the higher range.

### Experience Quality

- Product company ratio: `10`
- Experience band fit around 7 years: `6`
- Current hands-on technical work: `5`
- Applied ML/AI career ratio: `4`

### Role & Trajectory

- Current or recent title alignment: `7`
- Career trajectory toward ML/search/retrieval: `5`
- Domain relevance versus CV/speech/robotics dominance: `3`

### Location & Logistics

- Location practicality: `6`
- Notice period: `4`

### Behavioral Fit

- Open to work: `2`
- Recruiter response rate: `3`
- Interview completion: `2`
- Offer acceptance: `1`
- Response time: `1`
- Profile completeness: `1`

## 4. Final Formula

```text
final_score =
(base_score × availability_multiplier × trust_multiplier)
− soft_penalty_points
```

The final score is bounded to `[0, 105]`.

## 5. Availability Multiplier

Availability is applied after the category sum:

- active `<= 30` days: `1.05`
- `31–90` days: `1.00`
- `91–180` days: `0.75`
- `> 180` days: `0.50`

## 6. Trust Handling

The scorer does not re-implement trust checks. It consumes the structured Phase 5 trust output:

- `hard_excluded`
- `hard_flags`
- `soft_flags`
- `trust_multiplier`
- `soft_penalty_points`

This keeps trust penalties centralized and avoids double penalties. Category scores reflect fit. Trust handles contradictions, stuffing, implausibility, and audit risk.

## 7. Top-10 Eligibility Gate

`top10_eligible` is `True` only when all of the following hold:

- no hard exclusion
- direct career-description evidence for retrieval, ranking, search, or embeddings
- product-company evidence or strong ownership evidence
- activity within 90 days
- not pure research-only
- not CV/speech/robotics-only dominant
- practical India location or explicit relocation willingness
- acceptable trust quality

This gate is stricter than general scoring because the challenge overweights `NDCG@10`.

## 8. Auditability

`evidence_summary` records:

- description evidence counts
- skill evidence counts
- product and ML career ratios
- trajectory label
- activity and logistics context
- trust summary
- neutral GitHub treatment

This makes each score inspectable without adding non-deterministic reasoning logic to the scorer itself.
