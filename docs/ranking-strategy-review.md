# HireSense AI — Ranking Strategy Review
**Competition:** India Runs Intelligent Candidate Discovery & Ranking Challenge  
**Reviewer role:** Strict competition judge  
**Date:** 2026-06-18  
**Scope:** Full analysis of JD, schema, signals doc, dataset profile, and existing codebase

---

## Executive Summary

The current scorer (`src/scorer.py`) will produce a mediocre ranking and will almost certainly be exploited by the honeypot candidates the organizers explicitly embedded. It treats skills as keywords, ignores consulting-company penalties, misweights education, defaults GitHub to 50 when absent, and has no behavioral gate. The trust checker is a stub. The feature extractor is the only solid part.

The analysis below identifies exactly what to fix, why, and how to weight it.

---

## 1. What the JD Actually Prioritizes

The JD is unusually explicit, and the priority ordering is clear:

**Tier 1 — Hard requirements (absence disqualifies):**
- Production experience with embeddings-based retrieval systems deployed to real users — not notebooks, not demos, not research papers.
- Production experience with vector DBs or hybrid search infra (Pinecone, Weaviate, Qdrant, Milvus, OpenSearch, Elasticsearch, FAISS, or similar).
- Strong Python with real code quality.
- Hands-on experience designing ranking evaluation frameworks — NDCG, MRR, MAP, A/B testing, offline-to-online correlation.

**Tier 2 — Strong fit amplifiers:**
- Shipped at least one end-to-end ranking, search, or recommendation system to real users at meaningful scale.
- Applied ML role at a product company (not pure services).
- 6-8 years total, with 4-5 in applied ML/AI roles.
- Located in or willing to relocate to Pune/Noida. Bangalore, Hyderabad, Mumbai, Delhi NCR also welcome.
- Active on the platform — observable signal of being in the market.
- "Shipper" mindset: can deploy a working ranker in a week.

**Tier 3 — Nice-to-haves (won't reject but won't decide):**
- LLM fine-tuning (LoRA, QLoRA, PEFT).
- Learning-to-rank models (XGBoost, neural LTR).
- Prior HR-tech / marketplace / recruiting tech exposure.
- Open-source contributions in AI/ML.

**Explicitly not prioritized:**
- University tier or prestige — the JD never mentions IITs, IISc, or any institution tier.
- Title progression or seniority level.
- The specific vector DB, embedding model, or framework used.
- Certification count.

---

## 2. Strongest Indicators of Fit

Listed in descending signal strength:

1. **Career description evidence of production retrieval/ranking/search systems.** The descriptions are the highest-signal field in the dataset. A candidate whose role description says "built a hybrid BM25 + dense-retrieval search system for candidate discovery, measured with NDCG@10" is a strong fit regardless of what their skills list says.

2. **Product company employment ratio.** The JD is explicit: entire career at TCS/Infosys/Wipro/Accenture/Cognizant/Capgemini is a disqualifier. Product companies include SaaS, AI/ML, Fintech, EdTech, E-commerce, Food Delivery, Conglomerate (if software-heavy), startup, scale-up.

3. **Applied ML/AI role proportion.** Titles across career history should show a trajectory toward ML/AI, not away from it. "Analytics Engineer → ML Engineer → Senior AI Engineer" is a strong positive trajectory. "Data Engineer → Analytics Engineer with ML interest" is borderline. "Business Analyst → HR Manager → recently listed ML skills" is a red flag.

4. **GitHub activity score > 40.** The JD explicitly requires external validation for candidates who've worked in closed-source environments. GitHub is the strongest proxy for that. Note: 64.6% of the dataset has github_activity_score = -1. A high score is rare and strongly differentiating.

5. **Years of experience in the 5-9 band with lean toward 6-8.** The JD is clear this is a heuristic, not a cutoff — but it should be scored continuously, not as a hard gate.

6. **India location in Pune/Noida/Bangalore/Hyderabad/Mumbai/Delhi NCR, OR willing_to_relocate = true with Indian location.** The JD says case-by-case for outside India and no visa sponsorship. Non-India candidates without relocation intent are logistically weak fits.

7. **Recent platform activity + open_to_work + response rate.** The JD says this explicitly: "Active on Redrob platform (or has clear signal of being in the job market) so we can actually talk to them." This is not a soft signal — it's a hireability gate.

8. **Notice period ≤ 30 days.** The JD says "we'd love sub-30-day notice. We can buy out up to 30 days. 30+ day candidates are still in scope but the bar gets higher." This should shift ranking, not just be logged.

---

## 3. Weak Proxies (Score With Caution)

| Signal | Why It's Weak | Risk If Overweighted |
|---|---|---|
| Skill keyword list | Easily stuffed; most skills appear ~12,000 times in the dataset regardless of role type | Marketing managers, HR managers ranked top-10 |
| Education tier | JD never mentions it; strong ML engineers regularly come from tier-3/tier-4 institutions | Unfairly penalizes candidates who are strong on the evidence that actually matters |
| Endorsement counts | Easily gamed on a synthetic platform; no peer-identity validation | Candidates with 50 endorsements for "Sales" listed alongside "Vector Search" win |
| Connection count | Platform vanity metric; no causal link to job performance | Popular non-technical candidates surfaced |
| Certification count | No mention in JD; certifications in Accounting, HR, PMP etc. are noise | Adjacent-field candidates boosted by total certification volume |
| profile_views_received_30d / search_appearance_30d | Circular: search appearance depends on the platform's own current ranking | Candidates already ranked high by Redrob's existing system are preferentially rewarded |
| saved_by_recruiters_30d | Also circular and depends on current system visibility | Same circularity risk |

The current scorer weights education at 15%. This should be cut to at most 5% or removed entirely in favor of career trajectory evidence.

---

## 4. Keyword-Stuffed Candidates Who Will Fool a Naive System

These candidate types will score high on keyword-overlap rankers but are explicitly disqualified by the JD:

**Type A — Non-technical current role + AI skill list.**  
Example: current_title = "Marketing Manager", current_industry = "Manufacturing", skills include "Embeddings", "LLMs", "Python", "FAISS". The career descriptions will show marketing work. These candidates have no production retrieval work anywhere in their history. The JD says "The right answer involves reasoning about the gap between what the JD says and what the JD means."

**Type B — Pure consulting career with AI keywords.**  
Example: entire career at TCS → Infosys → Wipro with titles like "Senior Engineer" or "Technical Lead", but skills include Kubernetes, Docker, Spark, Python, TensorFlow. This is explicitly called out as a disqualifier. The skills may be real; the product-company shipping experience is absent.

**Type C — Recent LangChain-wrapper projects only.**  
Example: prior career in non-AI domain, then a recent pivot with skills like "LangChain", "Prompt Engineering", "OpenAI API", "RAG". The JD says "If your AI experience consists primarily of recent (under 12 months) projects using LangChain to call OpenAI — we will probably not move forward." Look for pre-LLM-era ML production evidence in career descriptions.

**Type D — CV/Speech/Robotics specialists.**  
Example: skills = "Object Detection", "YOLO", "ASR", "TTS", "Speech Recognition", "GANs", "Image Classification", with career descriptions confirming computer vision work. These are legitimate ML engineers but not a fit for a ranking/retrieval/NLP role. The JD explicitly says they'd be "re-learning fundamentals here."

**Type E — Honeypot profiles (dataset-specific).**  
The organizers embedded ~80 profiles with subtly impossible claims. These will score well on naive keyword rankers but should be identified and excluded.

---

## 5. Candidates a Naive System Will Wrongly Reject

These are candidates the JD explicitly tries to surface that keyword rankers will miss:

**Type F — Strong career-history fit, non-AI current title.**  
Example: current_title = "Backend Engineer" or "Analytics Engineer" but career descriptions show "built hybrid retrieval pipeline", "deployed recommendation engine", "measured ranking quality with NDCG". The JD says: "A Tier 5 candidate may not use the words 'RAG' or 'Pinecone' in their profile, but if their career history shows they built a recommendation system at a product company, they're a fit."

**Type G — Data engineers with ML-adjacent infra work.**  
Example: Kafka + Spark + Elasticsearch career, working closely with data science teams to build feature stores and vector indices. These candidates are borderline fits who deserve a higher slot than keyword rankers give them, because the underlying infra skills transfer directly.

**Type H — International candidates with exceptional signals.**  
~25% of the dataset is outside India. The JD says "case-by-case" for outside India, not "excluded." A US-based candidate with 7 years at Google on the Search ranking team, open_to_work = true, willing_to_relocate = true, github > 70, and career descriptions full of production retrieval work should be in the top 20.

**Type I — Candidates at "unusual" companies.**  
Some companies in the dataset have non-obvious names ("Dunder Mifflin" = Paper Products). Don't penalize company name; score company size, industry classification, and role descriptions.

**Type J — Experience-band outliers with strong signals.**  
The JD explicitly says "We'll seriously consider candidates outside the band if other signals are strong." A 4-year candidate who shipped a full ranking system with eval infrastructure should not be hard-excluded.

---

## 6. Behavioral Signals That Should Affect Ranking

These signals should function as a **multiplicative availability gate**, not an additive bonus. A strong-on-paper candidate who is unavailable is worthless to a hiring manager.

| Signal | Effect | Threshold Logic |
|---|---|---|
| last_active_date | Gate | Active within 30d = full weight; 31-90d = 0.85x; 91-180d = 0.70x; >180d = 0.50x |
| open_to_work_flag | Direct modifier | True = +5 pts; False = no penalty, but flag for hiring team |
| recruiter_response_rate | Availability proxy | >0.50 = +4 pts; 0.30-0.50 = +2 pts; <0.15 = -5 pts |
| avg_response_time_hours | Responsiveness | <24h = +2 pts; >72h = -2 pts |
| notice_period_days | Logistics | 0-30 = +6 pts; 31-60 = +2 pts; 61-90 = 0 pts; >90 = -4 pts |
| interview_completion_rate | Reliability | >0.80 = +3 pts; 0.60-0.80 = +1 pt; <0.40 = -3 pts |
| offer_acceptance_rate | Ghosting risk | >0.70 = +2 pts; <0.25 (and not -1) = -3 pts; -1 (no history) = 0 |
| applications_submitted_30d | Active search | >0 = confirms active search; use as tiebreaker only |

**Critical implementation note:** The last_active_date multiplier should be applied to the entire fit score, not added to it. A candidate with a 0.50x multiplier due to 6+ months of inactivity cannot legitimately be in the top 10 regardless of how well their resume matches.

---

## 7. Signals That Should Only Affect Confidence, Not Job Fit

These signals tell you whether to trust the profile data, not whether the candidate is a good fit:

| Signal | Purpose |
|---|---|
| verified_email + verified_phone + linkedin_connected | Confidence multiplier: 3/3 verified = 1.0x trust; 0/3 = 0.80x trust on all feature scores |
| profile_completeness_score | Low score (<40) means some features may be missing; treat as data quality flag |
| search_appearance_30d | Circular signal; use only as a very weak tiebreaker, not as a ranking signal |
| saved_by_recruiters_30d | Also circular; useful as tiebreaker only |
| connection_count | Platform activity indicator, not a job fit signal; ignore for ranking |
| endorsements_received | Social proof, not skill verification; use only as weak confirmation |

The current scorer uses profile_completeness and response_rate inside the engagement subscore additive formula. These should instead be applied as trust multipliers so they don't inflate scores for candidates who happen to be prolific platform users but poor fits.

---

## 8. Honeypot and Inconsistency Checks Required

The spec explicitly says ~80 honeypots are included and that a honeypot rate > 10% in the top 100 results in Stage 3 disqualification. The checks below must run before scoring.

**Hard inconsistencies (flag as HONEYPOT, exclude from top 100):**

1. **Company tenure impossibility:** A career_history entry's start_date predates the company's plausible founding date based on described technology (e.g., "built GPT-4 integrations" starting in 2015). This is hard to detect without external data, but a start_date > 5 years before the company's plausible founding is a flag.

2. **Expert proficiency with 0 months of use:** `proficiency = "expert"` and `duration_months = 0` on the same skill. This is explicitly called out in the submission spec as a honeypot indicator.

3. **Career duration mismatch:** Sum of `duration_months` across all career entries significantly exceeds `years_of_experience * 12 + 24` (more than 2 years of overlap that isn't explained by concurrent roles). The existing trust checker catches >5 year deviation but misses subtler cases.

4. **Company-tenure impossibility v2:** A career entry with `duration_months > 0` and a company that was founded after the `end_date`. This requires knowing company founding dates, which aren't in the schema. Use indirect heuristics: if a company-size is `1-10` and the role description references mature infrastructure ("handled 10M daily requests since 2015") at a date when that company size bucket implies it didn't exist yet.

5. **YOE < sum of all described senior roles:** If all career entries list titles containing "Senior", "Lead", "Principal", "Head" and the total YOE is less than 5, something is fabricated.

6. **Education end_year inconsistency:** If the first career entry `start_date` predates the listed education `end_year` by more than 1 year (started working before finishing the degree in an implausible way).

**Soft inconsistencies (penalize -10 to -20 pts, don't exclude):**

- `profile_completeness_score` < 40 AND skills list has 15+ entries (inflated skills on sparse profile).
- `years_of_experience` > 12 but career_history has only 1 or 2 entries (implausibly thin history for claimed experience).
- All skills listed as "expert" or "advanced" with no "intermediate" or "beginner" entries (self-rating inflation).
- All `endorsements = 0` across every skill despite high connection_count (endorsements never received = possible fake account or very new profile).
- Skills list contains > 18 skills (the dataset profile flagged 21+ as suspicious; the maximum legitimate count appears to be ~18-20 for a real senior engineer).

---

## 9. Top-10 vs Top-100 Ranking Strategy

The scoring metric is **50% NDCG@10 + 30% NDCG@50 + 15% MAP + 5% P@10**. Getting the top 10 exactly right accounts for half your composite. The strategies diverge significantly:

### Top 10 — Maximum precision, strict gates

All of the following must be true for a candidate to be eligible for the top 10:

- Career descriptions contain direct evidence of production retrieval, ranking, embedding, or search systems. Keywords must appear in descriptions, not just skills list.
- At least one role at a product company (not 100% consulting career).
- YOE between 3.5 and 12 years (generous but eliminates obvious mismatches).
- last_active within 90 days (if inactive 90+ days, cannot be top 10).
- No honeypot flags.
- No pure research flag (every role involves production deployment).
- No CV/speech/robotics-only flag.
- Location in India (preferred cities) OR willing_to_relocate = true, OR outside India with exceptional signals.

Within this eligible pool, rank by:

1. Density of production retrieval/ranking evidence in career descriptions (highest weight).
2. Product company ratio.
3. Evaluation framework evidence (NDCG, MRR, MAP in descriptions).
4. Availability multiplier (open_to_work, recent activity, response rate).
5. Notice period as tiebreaker.

### Top 11-100 — Maximize recall, more lenient

Broaden the pool to include:
- Candidates with strong adjacent skills (data engineering with ML exposure, search infra without explicit embedding experience).
- Candidates with slight consulting history if they also have product company experience.
- International candidates with strong fit signals.
- Candidates with notice period > 90 days who are otherwise strong.

The goal here is ensuring the hidden ground truth's "tier 2" candidates (good fits, not perfect fits) are included in positions 11-100 rather than being missed entirely. NDCG@50 rewards getting these broadly right.

The key error to avoid in positions 11-100 is including keyword-stuffed non-technical candidates (HR Managers, Marketing Managers, Project Managers from Manufacturing) who matched on skills alone. These inflate your honeypot rate and suppress your NDCG.

---

## 10. Recommended Scoring Model (100 points)

### Final Score Formula

```
FitScore = (TechCore × 0.40) + (ExperienceQuality × 0.25) + (RoleTrajectory × 0.15) + (LocationLogistics × 0.10) + (BehavioralFit × 0.10)

FinalScore = FitScore × AvailabilityMultiplier × TrustMultiplier
```

Where:
- AvailabilityMultiplier ∈ [0.50, 1.05] based on last_active_date + open_to_work
- TrustMultiplier ∈ [0.80, 1.00] based on verification status
- Then apply hard penalties and exclusions

### Category 1 — Technical Core (40 points)

Evidence must come primarily from **career descriptions**, not skills lists. Skills list matches are treated as a weaker signal and capped.

| Sub-signal | Max pts | Measurement |
|---|---|---|
| Production retrieval/embedding system in career descriptions | 16 | Keyword density in descriptions for: retrieval, embedding, vector search, semantic search, BM25, hybrid search, FAISS, Elasticsearch, OpenSearch, Qdrant, Weaviate, Milvus, Pinecone, sentence-transformers, BGE, E5, dense retrieval, ranking, recommendation at scale |
| Evaluation framework evidence in descriptions | 8 | NDCG, MRR, MAP, A/B test, relevance evaluation, offline benchmark, ranking quality in descriptions |
| Vector DB / search infra operational evidence in descriptions | 8 | Same vector DB keywords above, but requiring operational context words: "deployed", "production", "index", "latency", "drift", "refresh", "scale" nearby |
| Python code quality signal | 4 | Python in skills with proficiency advanced/expert + evidence in descriptions of code review, quality, design |
| LLM/fine-tuning nice-to-have | 4 | LoRA, QLoRA, PEFT, fine-tuning, LLM in descriptions (not just skills list) |

**Total: 40 pts**

### Category 2 — Experience Quality (25 points)

| Sub-signal | Max pts | Measurement |
|---|---|---|
| Product company ratio | 10 | (Product company months / total career months). 0% = 0 pts. 100% = 10 pts. Consulting companies list: TCS, Infosys, Wipro, Accenture, Cognizant, Capgemini, HCL, Tech Mahindra, Mphasis, LTIMindtree — any career exclusively composed of these = 0 pts on this component |
| Years of experience band fit | 6 | Score peaks at 7 years (6 pts). Scored as 6 × max(0, 1 − |YOE−7| / 4). This gives: 3 yrs = 3 pts, 5-9 yrs = 4.5-6 pts, 11 yrs = 4.5 pts, 15 yrs = 3 pts |
| Hands-on coding recency | 5 | Current role involves technical work (not pure architect/tech lead without coding). Detect via current title keywords: "Engineer", "Developer", "Scientist", "Researcher" vs. "Director", "Head of", "VP", "Manager" (non-IC). JD disqualifies "senior engineer who hasn't written production code in last 18 months" |
| Applied ML/AI proportion of career | 4 | Count career months in roles with ML/AI/Data Science/Search/Ranking titles vs. total. Pure ML career = 4 pts. No ML career = 0 pts |

**Total: 25 pts**

### Category 3 — Role and Trajectory Fit (15 points)

| Sub-signal | Max pts | Measurement |
|---|---|---|
| Current/recent title alignment | 7 | Strong: ML Engineer, AI Engineer, Applied ML, Data Scientist (search/ranking context), Senior SWE with ML history = 5-7 pts. Moderate: Backend Engineer, Data Engineer with ML adjacent evidence = 2-4 pts. Weak: Project Manager, Business Analyst, HR = 0 pts |
| Career trajectory direction | 5 | Is the candidate moving toward ML/search/retrieval, or away from it? Measure: are more recent roles more ML-focused than earlier roles? Positive trajectory = 5 pts. Flat = 3 pts. Negative trajectory (moving away from technical work) = 0 pts |
| Domain relevance (not CV/speech/robotics-only) | 3 | Check for NLP/IR/search signal vs. computer vision/speech/robotics dominance. If CV/speech/robotics accounts for > 60% of skill evidence and descriptions with no NLP/IR evidence: 0 pts. Otherwise proportional |

**Total: 15 pts**

### Category 4 — Location and Logistics (10 points)

| Sub-signal | Max pts | Measurement |
|---|---|---|
| Location fit | 6 | Pune or Noida = 6 pts; Bangalore, Hyderabad, Mumbai, Delhi/NCR, Chennai = 5 pts; Other India Tier-1 = 4 pts; Other India = 3 pts; Outside India with willing_to_relocate = true = 4 pts; Outside India without relocation = 2 pts |
| Notice period | 4 | 0-30 days = 4 pts; 31-60 days = 2 pts; 61-90 days = 1 pt; >90 days = 0 pts |

**Total: 10 pts**

### Category 5 — Behavioral Fit (10 points)

| Sub-signal | Max pts | Measurement |
|---|---|---|
| Open-to-work flag | 2 | True = 2 pts; False = 0 pts |
| Recruiter response rate | 3 | ≥0.60 = 3 pts; 0.40-0.60 = 2 pts; 0.25-0.40 = 1 pt; <0.25 = 0 pts |
| Interview completion rate | 2 | ≥0.80 = 2 pts; 0.60-0.80 = 1 pt; <0.60 = 0 pts |
| Offer acceptance rate | 1 | ≥0.70 = 1 pt; -1 (no history) = 0.5 pt; <0.25 = 0 pts |
| avg_response_time_hours | 1 | <24h = 1 pt; 24-72h = 0.5 pt; >72h = 0 pts |
| Profile completeness | 1 | ≥80 = 1 pt; 60-80 = 0.5 pt; <60 = 0 pts |

**Total: 10 pts**

### Availability Multiplier (applied after sum)

```
days_since_active = (today - last_active_date).days
if days_since_active <= 30: multiplier = 1.05
elif days_since_active <= 90: multiplier = 1.00
elif days_since_active <= 180: multiplier = 0.75
else: multiplier = 0.50
```

### Trust Multiplier

```
verified_count = verified_email + verified_phone + linkedin_connected
if verified_count == 3: trust = 1.00
elif verified_count == 2: trust = 0.95
elif verified_count == 1: trust = 0.90
else: trust = 0.80
```

---

## Positive Signal Dictionary

These terms in career **descriptions** (not skills lists) are strong positive indicators. Weight descriptions 3x over skills list matches.

**Tier 1 — Must-Have Evidence Terms:**
```
retrieval, embedding, vector search, semantic search, hybrid search, dense retrieval,
sparse retrieval, BM25, ranking system, recommendation system at scale, candidate ranking,
job matching, talent matching, search relevance, retrieval quality, NDCG, MRR, MAP,
A/B test, offline evaluation, ranking evaluation, embedding drift, index refresh,
sentence-transformers, BGE, E5, FAISS, Elasticsearch (with search/retrieval context),
OpenSearch, Qdrant, Weaviate, Milvus, Pinecone, Annoy, ScaNN, approximate nearest neighbor,
ANN index, vector database, embedding index, re-ranking, cross-encoder, bi-encoder,
two-tower model, learning to rank, LTR, pointwise ranking, pairwise ranking, listwise ranking
```

**Tier 2 — Strong Supporting Terms:**
```
production ML, deployed to production, real users, production system, latency optimization,
feature store, feature pipeline, ML pipeline, inference pipeline, model serving,
fine-tuning (with deployment context), LoRA, QLoRA, PEFT, RAG (with production context),
information retrieval, IR, NLP pipeline, text embedding, relevance scoring, query understanding,
query expansion, document retrieval, passage retrieval, neural IR, sparse-dense hybrid
```

**Tier 3 — Contextual Positive Terms:**
```
product company, startup, scale-up, Series A/B/C, shipped, launched, owned,
team lead (technical), mentored engineers, grew team, evaluation infrastructure,
online metrics, click-through rate, engagement metrics, recruiter feedback loop,
scale (with metrics: "10M queries", "100K candidates", "1M documents")
```

---

## Negative Signal Dictionary

These terms are negative signals when they dominate the profile without compensating evidence:

**Title Red Flags (in current_title or majority of career_history titles):**
```
Marketing Manager, HR Manager, Business Analyst (without AI context),
Content Writer, Graphic Designer, Project Manager (without AI context),
Account Manager, Sales Executive, Customer Support,
Operations Manager, Civil Engineer, Mechanical Engineer, Accountant
```

**Company Red Flags (for entire-career patterns):**
```
TCS, Tata Consultancy Services, Infosys, Wipro, Accenture, Cognizant,
Capgemini, HCL Technologies, Tech Mahindra, Mphasis, LTIMindtree, Hexaware,
Mindtree (if 100% of career, not just current role)
```
Note: Current employer = one of these is NOT a red flag if prior experience is at product companies. Entire career = red flag.

**Skill Red Flags (when they dominate without compensating IR/NLP evidence):**
```
Object Detection, YOLO, Image Classification (CV-only signals),
ASR, TTS, Speech Recognition (speech-only, no NLP/IR),
Photoshop, Illustrator, Figma, CSS (design tools with no adjacent ML work),
SAP, Salesforce CRM (enterprise software without product ML context),
PMP, PRINCE2 (pure project management credentials)
```

**Behavioral Red Flags:**
```
last_active > 180 days
recruiter_response_rate < 0.15
interview_completion_rate < 0.40
offer_acceptance_rate < 0.20 (and not -1)
```

---

## Hard Exclusion Rules

These candidates should never appear in the top 100. Apply before scoring:

1. **Honeypot detection:** Any candidate triggering the checks in Section 8 (expert + 0 months, impossible career dates, experience mismatch >5 years as already implemented). Assign score = 0.

2. **No technical background at all:** Current title AND entire career history are non-technical AND no technical career description evidence exists. A candidate who has worked exclusively in Marketing, HR, Sales, Operations, Finance, or Civil/Mechanical Engineering with no technical role in their entire history cannot be in the top 100. This protects against the most egregious keyword-stuffed profiles.

3. **Pure research only — no production deployment:** If career descriptions contain exclusively terms like "published", "paper", "ICML", "NeurIPS", "EMNLP", "ACL", "lab", "PhD", "academic" and no production deployment evidence, apply hard penalty.

4. **No India connection and not willing to relocate:** Country not India AND willing_to_relocate = false AND preferred work mode = remote is acceptable to include but only in positions 51-100.

---

## Soft Penalty Rules

These penalties reduce score without excluding:

| Condition | Penalty |
|---|---|
| Entire career at consulting firms (as defined above) | −20 pts |
| Last active > 90 days | ×0.75 multiplier |
| Last active > 180 days | ×0.50 multiplier |
| Notice period 61-90 days | −2 pts |
| Notice period > 90 days | −4 pts |
| Pure CV/speech/robotics without NLP/IR | −15 pts |
| Skills list > 18 with all "expert"/"advanced" | −5 pts (potential stuffing) |
| 100% skills match via list but 0 career description evidence | −10 pts (keyword stuffing flag) |
| Recent AI experience < 12 months with no pre-LLM ML history | −8 pts |
| Non-India location without willing_to_relocate | −6 pts |
| profile_completeness < 40 | −3 pts |

---

## Trust and Consistency Checks

The current trust_checks.py stub needs these additional checks:

1. **Expert-proficiency + zero-months contradiction:** For each skill, if proficiency = "expert" and duration_months = 0, flag HONEYPOT_SKILL. Three or more such skills → exclude from top 100.

2. **Career date overlap detection (currently a placeholder):** Parse start_date and end_date for all career entries. If any two non-current entries overlap by more than 3 months, flag OVERLAPPING_EMPLOYMENT (currently not implemented despite being declared).

3. **Company tenure before company founding:** If career entry start_date is more than 10 years before the end of the dataset period (2026) and the company has size "1-10" or "11-50", cross-check duration_months against described scale. A company of 1-10 employees cannot have "production systems processing 50M requests" in 2010.

4. **Suspicious skill count:** 18+ skills → SUSPICIOUS_SKILL_COUNT. 23 skills (max observed) → soft penalty −5 pts, not exclusion (could be legitimate).

5. **YOE vs career entry count mismatch:** If years_of_experience > 10 but career_history has exactly 1 entry, flag THIN_HISTORY.

6. **All-expert self-rating with zero endorsements:** If every skill is rated advanced/expert but total endorsements across all skills = 0, flag UNVALIDATED_EXPERT_CLAIMS.

7. **Response rate vs. avg_response_time contradiction:** If recruiter_response_rate > 0.80 but avg_response_time_hours > 200, these values are inconsistent. Flag RESPONSE_RATE_INCONSISTENCY and apply trust multiplier 0.90.

---

## Top-10 Optimization Recommendations

1. **Re-run scoring on career descriptions with exact phrase matching for the three must-have evidence clusters:** (a) retrieval/search/embedding production, (b) vector DB operational, (c) evaluation framework design. A candidate missing any one cluster should not be in the top 10, regardless of overall score.

2. **Apply a minimum threshold on the behavioral availability gate for top-10 candidates.** Specifically: if (last_active > 90 days) OR (recruiter_response_rate < 0.25 AND open_to_work = false), candidate cannot be in the top 10.

3. **Boost candidates who show all three of: product company experience, India location in preferred cities, and notice period ≤ 30 days.** These three together represent genuine hireability, not just fit.

4. **Do not break top-10 ties on candidate_id.** Ties this close in score should instead be broken by notice_period_days (ascending) then interview_completion_rate (descending). Candidate_id is alphabetic and has no signal value — don't let an artificial ordering contaminate your NDCG@10.

5. **Verify the top 10 manually using the reasoning column.** The spec heavily weights reasoning quality at Stage 4. Ensure each top-10 reasoning entry names specific evidence from career descriptions (company names, system names, metrics mentioned) rather than templated text. Vague reasoning like "strong AI background and good engagement" is penalized.

6. **Check that no two of your top-10 candidates have identical reasoning patterns.** The spec penalizes all-identical reasoning strings.

7. **Spot-check your top 10 against the honeypot checklist.** A single honeypot in the top 10 is catastrophic for your Stage 3 audit.

---

## Critical Flaws in the Current Implementation

For the record, these are the specific gaps in the existing code that will cause poor performance:

| File | Flaw | Impact |
|---|---|---|
| `scorer.py` | Skills match is against `required_skills_match_ratio` which is computed from the skills LIST, not career descriptions | Keyword stuffing succeeds; Marketing Manager with AI skill list scores high |
| `scorer.py` | Education weighted at 15% | JD never mentions education tier; this penalty unfairly downranks strong engineers from tier-3/4 colleges |
| `scorer.py` | GitHub defaults to 50 when not linked (`github_activity_score = -1`) | 64,637 candidates get a middling 50/100 score boost they don't deserve; the rare candidate with actual GitHub activity (74 candidates with score 81-100) is not differentially rewarded |
| `scorer.py` | No consulting-company penalty | TCS/Infosys candidates not penalized despite explicit JD disqualifier |
| `scorer.py` | No location or notice period scoring | Two of the most explicitly weighted signals in the JD are completely absent |
| `scorer.py` | Behavioral signals are purely additive | A perfect-on-paper candidate who last logged in 8 months ago scores identically to one who logged in yesterday, before the engagement subscore. Last-active should be a multiplier. |
| `trust_checks.py` | Overlap check is a stub (does nothing) | The most common honeypot pattern (impossible overlapping employment) is not detected |
| `trust_checks.py` | Expert + 0 months check doesn't exist | The organizers explicitly named this as a honeypot pattern |
| `feature_extractor.py` | `build_candidate_text` concatenates everything into one string and loses field-source context | Skills list and career descriptions are treated identically; a skill mentioned in a description is weighted the same as a skill in the skills list |

---

## Risks Judges Will Criticize

1. **Overweighting skill keywords over career description narrative.** This is the explicit trap the organizers named. Any ranker that gets this wrong will fail the "did you actually read the JD" test in Stage 4.

2. **No behavioral gate.** If your top 10 includes candidates last active 200 days ago with a 5% response rate, a judge will ask: "did you actually build a hiring tool, or a resume matcher?" The JD explicitly addresses this.

3. **Honeypots in the top 100.** A honeypot rate > 10% is auto-disqualification at Stage 3. This is the single highest-severity risk.

4. **Identical or templated reasoning strings.** Stage 4 samples 10 reasoning entries and penalizes identical or templated ones. If your reasoning is "Candidate has strong AI skills and good engagement," you will be penalized.

5. **Education tier at 15%.** A judge who reads your methodology and sees education weighted at 15% while the JD never mentions education will question whether you actually read the JD.

6. **GitHub at 50 for unlinked profiles.** If a judge audits your scores and finds that 64K unlinked-GitHub candidates all received 50/100 on GitHub (a middling boost rather than a neutral), they will flag this as a calibration error.

7. **Not differentiating career description evidence from skill list evidence.** The organizers explicitly said "the right answer involves reasoning about what the JD says and what the JD means." A system that equates "Milvus in skills list" with "deployed Milvus to production for candidate search" fails this test.

8. **Ranking non-India candidates too high without relocation signal.** If your top 10 includes three US-based candidates without willing_to_relocate = true, judges will note this as a practicality failure.

---

*End of review. This document is intended for engineering use as a ranking strategy specification, not as a scoring rubric for competition submission itself.*
