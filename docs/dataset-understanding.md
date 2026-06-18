# Dataset Understanding

Phase 2 inspected the official schema, the full `data/candidates.jsonl` file, and the challenge support docs. This note captures the practical takeaways we should design against before building the final ranker.

## Dataset Shape

- `data/candidates.jsonl` contains `100000` candidate records.
- The streaming profiler found `0` malformed JSON lines.
- The root objects were structurally consistent across the full file for the required keys:
  - `candidate_id`
  - `profile`
  - `career_history`
  - `education`
  - `skills`
  - `redrob_signals`
- The live records also consistently include optional schema sections such as `certifications` and `languages`, even though those are not required by `candidate_schema.json`.

## Core Record Structure

Each candidate record is a nested object with:

- `candidate_id`: stable key in `CAND_XXXXXXX` format.
- `profile`: current role snapshot, experience, geography, and industry.
- `career_history`: ordered role history with `is_current`, duration, company, and free-text descriptions.
- `education`: 0 to many education entries with institution, degree, field, and tier.
- `skills`: a list of named skills with proficiency and endorsement counts.
- `certifications` and `languages`: optional in schema, present in practice.
- `redrob_signals`: behavioral and availability signals that look important for ranking availability, responsiveness, and trust.

## Measured Distributions

Highlights from `docs/dataset-profile-report.md`:

- Top current titles are dominated by broad non-AI roles such as `Business Analyst`, `HR Manager`, `Mechanical Engineer`, `Accountant`, and `Project Manager`.
- Explicitly AI/ML-like current titles are rare. A quick title scan found only `994` current titles containing AI/ML-oriented keywords out of `100000` records.
- Top skills are highly repetitive and synthetic-looking, with items like `HTML`, `Databricks`, `Redux`, `Terraform`, `Angular`, `Figma`, and `Kafka` all appearing around `12k` times.
- Geography is India-heavy but not India-only:
  - `75113` candidates are in India
  - `24887` are outside India
- Experience is concentrated in the `5-8` and `8-12` year bands.
- Open-to-work is relatively sparse:
  - `35339` true
  - `64661` false
- GitHub is absent for most candidates:
  - `64637` have `github_activity_score = -1`
- Recent activity is skewed older:
  - `40640` last active `91-180d`
  - `26505` last active `181d+`

## Signals Relevant To Ranking

The JD and Redrob signal docs strongly imply we should not rank on keyword density alone.

- The JD explicitly warns that AI-keyword stuffing is a trap.
- Behavioral signals matter for actual hireability:
  - `open_to_work_flag`
  - `recruiter_response_rate`
  - `last_active_date`
  - `notice_period_days`
  - verification fields
- Career history descriptions appear much richer than the top-level title/skills fields, so downstream matching should rely heavily on role narratives and trajectory, not just declared skills.

This is an inference from both the provided docs and sampled records, not just the schema.

## Data Quality Observations

- JSON formatting quality is clean: `0` malformed lines.
- Root schema consistency is clean: `0` incomplete records at the required top level.
- Career history coverage is complete at the file level:
  - `0` records missing career history
  - `0` records missing a current role marked with `is_current = true`
- Current profile snapshots line up with current career entries:
  - `0` current title mismatches
  - `0` current company mismatches
- Skill counts are narrow and capped:
  - average skills per candidate: `9.603`
  - max observed skill count: `23`
  - suspicious-skill threshold used in the report: `21`

## Schema / Dataset Inconsistencies To Keep In Mind

- `candidate_schema.json` marks `certifications` and `languages` as optional, but the released dataset appears to include both fields on every record sampled by the profiler.
- The dataset contains many candidates whose titles are far from the target AI role while still carrying AI-adjacent or modern-tech skills. This is not a schema error, but it is a semantic inconsistency a naive keyword ranker would mishandle.
- The official docs focus on India hiring, yet roughly a quarter of the dataset is outside India. That means location, relocation, and work-mode features will likely matter materially.

## Phase 2 Output

The detailed profile tables live in [dataset-profile-report.md](/D:/Internal/HireSense%20AI/hiresense-ai/docs/dataset-profile-report.md).
