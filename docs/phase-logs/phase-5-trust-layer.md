# Phase 5 Trust Layer

## Goal

Phase 5 adds a conservative, auditable trust layer that detects:

- impossible dates
- contradictory experience claims
- keyword stuffing
- honeypot-style expert claims
- suspicious behavioral inconsistencies

The implementation is intentionally dataset-internal and does not rely on external company-history lookups.

## Files Updated

- `src/trust_checks.py`
- `tests/test_trust_checks.py`
- `docs/scoring-methodology.md`
- `docs/security-and-constraints.md`

## Main Design Choices

### Structured result

`TrustChecker.assess()` returns `TrustAssessment` with:

- `hard_excluded`
- `hard_flags`
- `soft_flags`
- `trust_multiplier`
- `soft_penalty_points`
- `audit_details`

`TrustChecker.verify()` remains available for backward compatibility and returns `(passed, flags)`.

### Hard checks

- `EXPERT_ZERO_DURATION_HARD`
- `INVALID_CAREER_DATES`
- `CAREER_END_BEFORE_START`
- `SEVERE_OVERLAPPING_EMPLOYMENT`
- `SEVERE_EXPERIENCE_MISMATCH`
- `KEYWORD_STUFFED_NONTECHNICAL_PROFILE`
- `IMPLAUSIBLE_SENIORITY_HARD`

### Soft checks

- `EXPERT_ZERO_DURATION_SOFT`
- `MODERATE_OVERLAPPING_EMPLOYMENT`
- `MODERATE_EXPERIENCE_MISMATCH`
- `IMPLAUSIBLE_SENIORITY_SOFT`
- `SUSPICIOUS_SKILL_COUNT`
- `UNVALIDATED_EXPERT_CLAIMS`
- `THIN_CAREER_HISTORY`
- `SPARSE_PROFILE_WITH_MANY_SKILLS`
- `AI_SKILLS_WITHOUT_CAREER_EVIDENCE`
- `CONSULTING_ONLY_PROFILE`
- `RECENT_AI_PIVOT`
- `CV_SPEECH_ROBOTICS_ONLY`
- `BEHAVIORAL_CONTRADICTION`
- `INTERNATIONAL_WITHOUT_RELOCATION`
- `INACTIVE_PROFILE`
- `LONG_NOTICE_PERIOD`

## Conservative Rules

The following were intentionally kept conservative:

- Only `>= 3` expert-with-zero-duration contradictions hard-exclude; `1-2` are soft penalties.
- Only large unexplained overlaps hard-exclude; moderate overlaps stay soft.
- Experience mismatch compares against unique observed timeline months rather than raw summed durations so concurrent roles do not create false positives.
- Nontechnical keyword stuffing hard-excludes only when both title history and description evidence fail the technical screen while AI evidence exists in skills.
- Seniority inflation needs a majority of senior titles plus very low observed experience before it becomes a hard exclusion.

## Auditability

Each flag stores a plain-language explanation. `audit_details` records:

- evaluation date
- verification count
- base multiplier
- multiplier adjustments
- final multiplier
- soft penalty total
- per-check summaries for skills, dates, overlaps, experience, keyword stuffing, and seniority
