# Final Reasoning And Honeypot Audit

## Scope

- Audited rank bands: 1-10, 45-55, 91-100
- Source files read: `outputs/submission.csv`, `outputs/top-200-audit.csv`, `outputs/top-100-review-v3.csv`, `data/candidates.jsonl`, `data/job_description.docx`, `docs/scoring-methodology.md`, `docs/top-100-competition-review.md`
- Candidate PII intentionally excluded from this report; only rank and `candidate_id` are listed.

## Summary

- Candidates audited: `31`
- Approved: `18`
- Review required: `13`
- Rejected: `0`
- Duplicate reasoning count (exact-string check on the full submission): `0`
- Honeypot-risk count in audited candidates: `8`
- Unsupported claim count (full-shortlist check): `0`
- Submission can be safely frozen: `no`

## Findings

| Rank | Candidate ID | Status | Primary Strength | Primary Gap | Notes |
|------|--------------|--------|------------------|-------------|-------|
| 1 | CAND_0018499 | review_required | ranking + evaluation evidence | no material gap surfaced | top-10 reasoning sits in a repeated evidence template cluster; Reasoning-only correction recommended |
| 2 | CAND_0046064 | review_required | ranking + evaluation evidence | reasoning leads with prior-role evidence instead of current-role fit | top-10 reasoning sits in a repeated evidence template cluster; reasoning leads with prior-role evidence instead of the aligned current role; Reasoning-only correction recommended |
| 3 | CAND_0081846 | review_required | ranking + evaluation evidence | no material gap surfaced | top-10 reasoning sits in a repeated evidence template cluster; Reasoning-only correction recommended |
| 4 | CAND_0052682 | review_required | ranking + evaluation evidence | platform activity is aging at 82 days | top-10 reasoning sits in a repeated evidence template cluster; Reasoning-only correction recommended |
| 5 | CAND_0077337 | approved | ranking + evaluation evidence | Profile lists 20 skills | Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; No ranking change recommended |
| 6 | CAND_0064326 | review_required | ranking + evaluation evidence | reasoning leads with prior-role evidence instead of current-role fit | top-10 reasoning sits in a repeated evidence template cluster; reasoning leads with prior-role evidence instead of the aligned current role; Reasoning-only correction recommended |
| 7 | CAND_0068811 | review_required | ranking + evaluation evidence | Profile lists 19 skills | top-10 reasoning sits in a repeated evidence template cluster; Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; Reasoning-only correction recommended |
| 8 | CAND_0079387 | review_required | ranking + evaluation evidence | Profile lists 20 skills | top-10 reasoning sits in a repeated evidence template cluster; Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; Reasoning-only correction recommended |
| 9 | CAND_0080766 | review_required | ranking + evaluation evidence | Profile lists 21 skills | reasoning leads with prior-role evidence instead of the aligned current role; Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; Reasoning-only correction recommended |
| 10 | CAND_0043228 | review_required | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | top-10 reasoning sits in a repeated evidence template cluster; Reasoning-only correction recommended |
| 45 | CAND_0010149 | approved | ranking production evidence | the current role is less explicit about retrieval or ranking than the earlier evidence | No ranking change recommended |
| 46 | CAND_0065195 | approved | retrieval + search-infra evidence | career descriptions show retrieval work but not explicit ranking ownership | No ranking change recommended |
| 47 | CAND_0081852 | approved | retrieval + search-infra evidence | career descriptions show retrieval work but not explicit ranking ownership | No ranking change recommended |
| 48 | CAND_0075249 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 49 | CAND_0066376 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 50 | CAND_0011327 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 51 | CAND_0096172 | review_required | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | reasoning leads with prior-role evidence instead of the aligned current role; Reasoning-only correction recommended |
| 52 | CAND_0015967 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 53 | CAND_0041669 | approved | ranking + evaluation evidence | Profile lists 20 skills | Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; No ranking change recommended |
| 54 | CAND_0062247 | review_required | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | reasoning leads with prior-role evidence instead of the aligned current role; Reasoning-only correction recommended |
| 55 | CAND_0015578 | approved | retrieval + search-infra evidence | career descriptions show retrieval work but not explicit ranking ownership | No ranking change recommended |
| 91 | CAND_0009024 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 92 | CAND_0061257 | review_required | ranking + evaluation evidence | no material gap surfaced | lower-ranked candidate reasoning is too positive and omits a material gap; Reasoning-only correction recommended |
| 93 | CAND_0054123 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 94 | CAND_0081686 | review_required | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | reasoning does not surface the material logistics gap from trust signals; Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; Reasoning-only correction recommended |
| 95 | CAND_0099401 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 96 | CAND_0081053 | approved | ranking production evidence | the current role is less explicit about retrieval or ranking than the earlier evidence | No ranking change recommended |
| 97 | CAND_0024620 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 98 | CAND_0024466 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; No ranking change recommended |
| 99 | CAND_0079284 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | No ranking change recommended |
| 100 | CAND_0096142 | approved | ranking production evidence | career descriptions do not show explicit evaluation-framework evidence such as NDCG, MRR, MAP, or A/B testing | Soft trust flags remain non-fatal and do not justify ranking regeneration on their own; No ranking change recommended |

## Decision

- Do not freeze yet. The audited sample does not show ranking-breaking honeypot failures, but it still contains reasoning-quality issues that should be corrected before a final freeze.
- Every `review_required` item in this audit is a reasoning-only correction unless a later full-pool audit surfaces a hard exclusion or score-affecting defect.
