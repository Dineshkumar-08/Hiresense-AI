# Challenge Alignment: Intelligent Candidate Discovery & Ranking

This document aligns HireSense AI with the official competition objective: produce a deterministic offline shortlist that ranks the most practically hireable candidates highest while avoiding keyword stuffing and honeypots.

## 1. Challenge Goal

Build an offline candidate ranking engine that processes the job description and the candidate dataset to produce a top-100 shortlist, with especially high precision in the top 10.

## 2. System Mapping

| Challenge Target Dimension | HireSense AI Component | Phase 6 Alignment |
| :--- | :--- | :--- |
| **JD fit** | `src/jd_profile.py` | Supplies a fixed structured profile and evaluation date. |
| **Source-aware parsing** | `src/feature_extractor.py` | Separates career descriptions from skill lists so stronger evidence can be weighted correctly. |
| **Trust and honeypot defense** | `src/trust_checks.py` | Produces `hard_excluded`, `hard_flags`, `soft_flags`, `trust_multiplier`, and `soft_penalty_points`. |
| **Deterministic fit scoring** | `src/scorer.py` | Applies the five category caps, the availability multiplier, the trust layer, and stricter top-10 calibration rules. |
| **Explainable ranking output** | `src/reasoning.py` | Uses candidate-specific evidence and explicit gap framing so shortlist reasoning stays recruiter-trustable. |
| **Submission-safe ordering** | `src/ranker.py` | Preserves deterministic sorting, validator-safe score ordering, and signal-based tie-breakers for close ranks. |

## 3. What Phase 6 And Phase 10 Fix

Phase 6 explicitly addresses the risks called out in `docs/ranking-strategy-review.md`:

- career-description evidence scores much higher than skill-list evidence
- skill-only matches are capped
- missing GitHub is neutral instead of defaulting to `50`
- hard-excluded candidates score `0`
- availability is multiplicative, not additive
- trust penalties are reused from one auditable source
- top-10 eligibility requires direct description evidence and practical hireability
- top-10 eligibility now also requires current-role alignment, practical notice, and stronger product-context confidence
- close ranking ties are broken using recruiter-meaningful signals instead of a synthetic score boost
- reasoning explicitly calls out the main gap when current-role fit, evaluation evidence, logistics, or trust signals are weaker

## 4. Human-in-the-Loop Alignment

The scorer returns structured evidence rather than opaque weights alone. Recruiters and judges can inspect:

- why a candidate scored well technically
- whether the fit came from descriptions or only from a skills list
- whether penalties came from trust issues, inactivity, or logistics
- whether the candidate was considered strong enough for top-10 precision
