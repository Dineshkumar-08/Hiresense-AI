# Architecture Overview - HireSense AI

This document details the modular architecture of the HireSense AI candidate ranking system.

## 1. System Context

The system runs completely **offline** inside a single Python process, consuming a Job Description (.docx) and Candidate dataset (.jsonl) to produce a validated submission CSV file.

## 2. Pipeline Architecture

```mermaid
graph TD
    JD_Doc[Job Description Word File] -->|load_job_description| JD_Text[Raw Text]
    JD_Text -->|parse_job_description| JD_Profile[Structured JD Profile]

    Candidates_File[candidates.jsonl] -->|load_candidates_generator| Candidate_Stream[Candidate Stream]
    
    Candidate_Stream -->|verify| Trust_Checker[TrustChecker]
    
    Trust_Checker -->|passed = True| Extractor[FeatureExtractor]
    Trust_Checker -->|passed = False| Skip_Candidate[Skip Candidate]

    JD_Profile -.-> Extractor
    Extractor -->|extract_features| Scorer[Scorer]
    Scorer -->|compute_score| Reasoning[ReasoningGenerator]
    
    Reasoning -->|generate_reasoning| Ranker[CandidateRanker]
    
    Ranker -->|sort and select top 100| Output_CSV[outputs/submission.csv]
```

## 3. Component Details

1. **Data Loader (`src/data_loader.py`)**
   - Utilizes Python generators to stream candidate profiles line by line to keep memory footprint under 16GB.
   - Extracts text paragraphs from the Word Document.

2. **JD Profiler (`src/jd_profile.py`)**
   - Evaluates job text constraints locally using regex matches and heuristic keywords.

3. **Feature Extractor (`src/feature_extractor.py`)**
   - Computes differences and overlap ratios between a candidate's profile and the structured JD.

4. **Scorer (`src/scorer.py`)**
   - Implements a weighted scoring formula combining skills, experience match, education, and platform signals.

5. **Trust Checker (`src/trust_checks.py`)**
   - Runs profile sanity checks to identify unverified emails, unrealistic employment histories, and duration mismatches.

6. **Reasoning Generator (`src/reasoning.py`)**
   - Generates natural language justifications outlining candidate strengths.

7. **Ranker (`src/ranker.py`)**
   - Sorts candidates descending by score. Handles ties by sorting `candidate_id` alphanumeric ascending. Pads the result to exactly 100 entries if necessary.
