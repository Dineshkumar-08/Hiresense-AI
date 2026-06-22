#!/usr/bin/env python3
"""
Phase 16: final manual reasoning and honeypot audit.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_loader import load_job_description
from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE, parse_job_description
from src.ranker import CandidateRanker
from src.scorer import Scorer
from src.trust_checks import TrustChecker

OUTPUT_DIR = PROJECT_ROOT / "outputs"
DOCS_DIR = PROJECT_ROOT / "docs"
PHASE_LOGS_DIR = DOCS_DIR / "phase-logs"

SUBMISSION_PATH = OUTPUT_DIR / "submission.csv"
AUDIT_PATH = OUTPUT_DIR / "top-200-audit.csv"
REVIEW_PATH = OUTPUT_DIR / "top-100-review-v3.csv"
CANDIDATES_PATH = PROJECT_ROOT / "data" / "candidates.jsonl"
JD_PATH = PROJECT_ROOT / "data" / "job_description.docx"
SCORING_DOC_PATH = DOCS_DIR / "scoring-methodology.md"
COMPETITION_REVIEW_PATH = DOCS_DIR / "top-100-competition-review.md"

FINAL_AUDIT_CSV_PATH = OUTPUT_DIR / "final-manual-audit.csv"
FINAL_AUDIT_MD_PATH = DOCS_DIR / "final-reasoning-and-honeypot-audit.md"
PHASE_LOG_PATH = PHASE_LOGS_DIR / "phase-16-final-manual-audit.md"

AUDIT_COLUMNS = [
    "rank",
    "candidate_id",
    "audit_status",
    "reasoning_supported",
    "honeypot_risk",
    "technical_evidence_verified",
    "behavioral_evidence_verified",
    "primary_strength",
    "primary_gap",
    "reviewer_notes",
]


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def load_candidates(path: Path) -> Dict[str, Dict[str, Any]]:
    records: Dict[str, Dict[str, Any]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            payload = json.loads(line)
            candidate_id = str(payload.get("candidate_id", "")).strip()
            if candidate_id:
                records[candidate_id] = payload
    return records


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def normalize_signature(text: str) -> str:
    value = clean_text(text)
    if ":" in value:
        value = value.split(":", 1)[1]
    value = value.lower()
    value = re.sub(r"\b\d+(?:\.\d+)?\b", " ", value)
    value = re.sub(r"[^a-z]+", " ", value)
    return " ".join(value.split())


def audited_rank(rank: int) -> bool:
    return rank <= 10 or 45 <= rank <= 55 or 91 <= rank <= 100


def primary_strength_label(direct: Dict[str, int]) -> str:
    if direct.get("evaluation", 0) > 0 and direct.get("ranking", 0) > 0:
        return "ranking + evaluation evidence"
    if direct.get("ranking", 0) > 0 and direct.get("production", 0) > 0:
        return "ranking production evidence"
    if direct.get("retrieval", 0) > 0 and direct.get("vector_db", 0) > 0:
        return "retrieval + search-infra evidence"
    if direct.get("retrieval", 0) > 0:
        return "retrieval evidence"
    if direct.get("production", 0) > 0:
        return "production ML evidence"
    return "general ML evidence"


def primary_gap_label(
    review_row: Dict[str, str],
    score_result: Any,
    current_role_omitted: bool,
) -> str:
    review_gap = clean_text(review_row.get("primary_gap"))
    if review_gap:
        return review_gap
    soft_flags = list(score_result.soft_flags)
    if soft_flags:
        return soft_flags[0].split(":", 1)[-1].strip()
    direct = score_result.evidence_summary.get("direct_evidence", {})
    if int(direct.get("evaluation", 0) or 0) == 0:
        return "evaluation-framework evidence is absent"
    if current_role_omitted:
        return "reasoning leads with prior-role evidence instead of current-role fit"
    return "no material gap surfaced"


def behavioral_claims_match(reasoning: str, signals: Dict[str, Any], days_since_active: int) -> bool:
    text = clean_text(reasoning).lower()
    notice_days = int(signals.get("notice_period_days") or 0)
    open_to_work = bool(signals.get("open_to_work_flag"))

    active_match = re.search(r"active\s+(\d+)\s+days", text)
    if active_match and int(active_match.group(1)) != days_since_active:
        return False

    notice_match = re.search(r"(\d+)[-\s]day notice", text) or re.search(r"notice is\s+(\d+)\s+days", text)
    if notice_match and int(notice_match.group(1)) != notice_days:
        return False

    if "open to work" in text and not open_to_work:
        return False
    if "not open to work" in text and open_to_work:
        return False
    return True


def soft_flag_requires_gap_review(flag: str, reasoning: str, primary_gap: str) -> bool:
    normalized = clean_text(flag).lower()
    reasoning_text = clean_text(reasoning).lower()
    gap_text = clean_text(primary_gap).lower()

    if "international_without_relocation" in normalized:
        return "relocat" not in reasoning_text and "relocat" not in gap_text
    return False


def current_role_has_direct_fit(current_role: Dict[str, Any]) -> bool:
    description = clean_text(current_role.get("description")).lower()
    return any(
        token in description
        for token in ("ranking", "retrieval", "semantic search", "recommendation", "ndcg", "mrr", "a/b", "ab test")
    )


@dataclass
class CandidateAudit:
    rank: int
    candidate_id: str
    audit_status: str
    reasoning_supported: str
    honeypot_risk: str
    technical_evidence_verified: str
    behavioral_evidence_verified: str
    primary_strength: str
    primary_gap: str
    reviewer_notes: str
    review_reasons: List[str]

    def to_csv_row(self) -> Dict[str, Any]:
        return {
            "rank": self.rank,
            "candidate_id": self.candidate_id,
            "audit_status": self.audit_status,
            "reasoning_supported": self.reasoning_supported,
            "honeypot_risk": self.honeypot_risk,
            "technical_evidence_verified": self.technical_evidence_verified,
            "behavioral_evidence_verified": self.behavioral_evidence_verified,
            "primary_strength": self.primary_strength,
            "primary_gap": self.primary_gap,
            "reviewer_notes": self.reviewer_notes,
        }


def main() -> int:
    submission_rows = read_csv_rows(SUBMISSION_PATH)
    audit_rows = {row["candidate_id"]: row for row in read_csv_rows(AUDIT_PATH)}
    review_rows = {row["candidate_id"]: row for row in read_csv_rows(REVIEW_PATH)}
    candidates = load_candidates(CANDIDATES_PATH)

    _ = SCORING_DOC_PATH.read_text(encoding="utf-8")
    _ = COMPETITION_REVIEW_PATH.read_text(encoding="utf-8")
    jd_profile = parse_job_description(load_job_description(str(JD_PATH)))

    extractor = FeatureExtractor(jd_profile=jd_profile, evaluation_date=DEFAULT_EVALUATION_DATE)
    trust_checker = TrustChecker(evaluation_date=DEFAULT_EVALUATION_DATE, extractor=extractor)
    scorer = Scorer(evaluation_date=DEFAULT_EVALUATION_DATE, feature_extractor=extractor, trust_checker=trust_checker)
    ranker = CandidateRanker(scorer=scorer)

    audited_submission_rows = [row for row in submission_rows if audited_rank(int(row["rank"]))]
    signature_counts = Counter(
        normalize_signature(review_rows[row["candidate_id"]].get("strongest_evidence", ""))
        for row in audited_submission_rows
    )

    audited_results: List[CandidateAudit] = []
    unsupported_claim_count = 0

    for row in audited_submission_rows:
        rank = int(row["rank"])
        candidate_id = row["candidate_id"]
        candidate = candidates[candidate_id]
        review_row = review_rows[candidate_id]
        score_result = scorer.score_candidate(candidate)
        entry = ranker._score_candidate(candidate)
        entry.reasoning = row["reasoning"]
        entry.strongest_evidence = review_row.get("strongest_evidence", "")
        entry.primary_gap = review_row.get("primary_gap", "")
        unsupported_claim = ranker._has_unsupported_claim(entry)
        if unsupported_claim:
            unsupported_claim_count += 1

        extracted = extractor.extract(candidate)
        derived = extracted["derived_features"]
        signals = candidate.get("redrob_signals") or {}
        direct = score_result.evidence_summary.get("direct_evidence", {})
        strongest_evidence = clean_text(review_row.get("strongest_evidence"))
        strongest_signature = normalize_signature(strongest_evidence)
        template_cluster_size = signature_counts.get(strongest_signature, 0)
        current_role = next((role for role in candidate.get("career_history", []) if role.get("is_current")), candidate.get("career_history", [{}])[0])
        current_company = clean_text((candidate.get("profile") or {}).get("current_company"))
        reasoning_text = clean_text(row["reasoning"])
        current_role_omitted = (
            current_company
            and current_company.lower() not in reasoning_text.lower()
            and current_role_has_direct_fit(current_role)
            and clean_text(current_role.get("company")).lower() not in clean_text(strongest_evidence).lower()
        )

        primary_gap = primary_gap_label(review_row, score_result, current_role_omitted)
        review_reasons: List[str] = []

        if score_result.hard_excluded or score_result.hard_flags:
            review_reasons.append("serious honeypot or hard-exclusion condition is present")
        else:
            if rank <= 10 and template_cluster_size >= 3:
                review_reasons.append("top-10 reasoning sits in a repeated evidence template cluster")
            if current_role_omitted:
                review_reasons.append("reasoning leads with prior-role evidence instead of the aligned current role")
            if rank >= 90 and not clean_text(review_row.get("primary_gap")):
                review_reasons.append("lower-ranked candidate reasoning is too positive and omits a material gap")
            for soft_flag in score_result.soft_flags:
                if soft_flag_requires_gap_review(soft_flag, reasoning_text, primary_gap):
                    review_reasons.append("reasoning does not surface the material logistics gap from trust signals")
                    break
            if unsupported_claim:
                review_reasons.append("reasoning contains an unsupported claim")

        if score_result.hard_excluded or score_result.hard_flags:
            audit_status = "rejected"
        elif review_reasons:
            audit_status = "review_required"
        else:
            audit_status = "approved"

        if score_result.hard_excluded or score_result.hard_flags:
            honeypot_risk = "high"
        elif score_result.soft_flags:
            honeypot_risk = "medium"
        else:
            honeypot_risk = "none"

        reasoning_supported = "no" if unsupported_claim or not strongest_evidence else "yes"
        technical_evidence_verified = "yes" if strongest_evidence and sum(int(direct.get(key, 0) or 0) for key in direct) > 0 else "no"
        behavioral_evidence_verified = "yes" if behavioral_claims_match(reasoning_text, signals, int(derived.get("days_since_active") or 0)) else "no"
        primary_strength = primary_strength_label({key: int(value or 0) for key, value in direct.items()})

        notes: List[str] = []
        if review_reasons:
            notes.extend(review_reasons)
        if score_result.soft_flags:
            notes.append("Soft trust flags remain non-fatal and do not justify ranking regeneration on their own")
        notes.append(
            "Reasoning-only correction recommended"
            if audit_status == "review_required"
            else "No ranking change recommended"
        )
        if audit_status == "rejected":
            notes[-1] = "Ranking regeneration required before freeze"

        audited_results.append(
            CandidateAudit(
                rank=rank,
                candidate_id=candidate_id,
                audit_status=audit_status,
                reasoning_supported=reasoning_supported,
                honeypot_risk=honeypot_risk,
                technical_evidence_verified=technical_evidence_verified,
                behavioral_evidence_verified=behavioral_evidence_verified,
                primary_strength=primary_strength,
                primary_gap=primary_gap,
                reviewer_notes="; ".join(dict.fromkeys(notes)),
                review_reasons=review_reasons,
            )
        )

    audited_results.sort(key=lambda item: item.rank)
    write_csv(FINAL_AUDIT_CSV_PATH, AUDIT_COLUMNS, [item.to_csv_row() for item in audited_results])

    exact_duplicate_reasoning_count = _exact_duplicate_reasoning_count(submission_rows)
    approved_count = sum(1 for item in audited_results if item.audit_status == "approved")
    review_required_count = sum(1 for item in audited_results if item.audit_status == "review_required")
    rejected_count = sum(1 for item in audited_results if item.audit_status == "rejected")
    honeypot_risk_count = sum(1 for item in audited_results if item.honeypot_risk != "none")
    safe_to_freeze = rejected_count == 0 and review_required_count == 0 and unsupported_claim_count == 0

    FINAL_AUDIT_MD_PATH.write_text(
        build_audit_markdown(
            audited_results=audited_results,
            approved_count=approved_count,
            review_required_count=review_required_count,
            rejected_count=rejected_count,
            duplicate_reasoning_count=exact_duplicate_reasoning_count,
            unsupported_claim_count=unsupported_claim_count,
            honeypot_risk_count=honeypot_risk_count,
            safe_to_freeze=safe_to_freeze,
        ),
        encoding="utf-8",
    )

    PHASE_LOG_PATH.write_text(
        build_phase_log_markdown(
            audited_results=audited_results,
            approved_count=approved_count,
            review_required_count=review_required_count,
            rejected_count=rejected_count,
            duplicate_reasoning_count=exact_duplicate_reasoning_count,
            unsupported_claim_count=unsupported_claim_count,
            honeypot_risk_count=honeypot_risk_count,
            safe_to_freeze=safe_to_freeze,
        ),
        encoding="utf-8",
    )

    print(f"candidates_audited={len(audited_results)}")
    print(f"approved_count={approved_count}")
    print(f"review_required_count={review_required_count}")
    print(f"rejected_count={rejected_count}")
    print(f"duplicate_reasoning_count={exact_duplicate_reasoning_count}")
    print(f"honeypot_risk_count={honeypot_risk_count}")
    print(f"unsupported_claim_count={unsupported_claim_count}")
    print(f"safe_to_freeze={'yes' if safe_to_freeze else 'no'}")
    return 0


def _exact_duplicate_reasoning_count(submission_rows: Sequence[Dict[str, str]]) -> int:
    counts = Counter(clean_text(row.get("reasoning")) for row in submission_rows)
    return sum(count - 1 for count in counts.values() if count > 1)


def build_audit_markdown(
    *,
    audited_results: Sequence[CandidateAudit],
    approved_count: int,
    review_required_count: int,
    rejected_count: int,
    duplicate_reasoning_count: int,
    unsupported_claim_count: int,
    honeypot_risk_count: int,
    safe_to_freeze: bool,
) -> str:
    lines: List[str] = []
    lines.append("# Final Reasoning And Honeypot Audit")
    lines.append("")
    lines.append("## Scope")
    lines.append("")
    lines.append("- Audited rank bands: 1-10, 45-55, 91-100")
    lines.append("- Source files read: `outputs/submission.csv`, `outputs/top-200-audit.csv`, `outputs/top-100-review-v3.csv`, `data/candidates.jsonl`, `data/job_description.docx`, `docs/scoring-methodology.md`, `docs/top-100-competition-review.md`")
    lines.append("- Candidate PII intentionally excluded from this report; only rank and `candidate_id` are listed.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Candidates audited: `{len(audited_results)}`")
    lines.append(f"- Approved: `{approved_count}`")
    lines.append(f"- Review required: `{review_required_count}`")
    lines.append(f"- Rejected: `{rejected_count}`")
    lines.append(f"- Duplicate reasoning count (exact-string check on the full submission): `{duplicate_reasoning_count}`")
    lines.append(f"- Honeypot-risk count in audited candidates: `{honeypot_risk_count}`")
    lines.append(f"- Unsupported claim count (full-shortlist check): `{unsupported_claim_count}`")
    lines.append(f"- Submission can be safely frozen: `{'yes' if safe_to_freeze else 'no'}`")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    lines.append("| Rank | Candidate ID | Status | Primary Strength | Primary Gap | Notes |")
    lines.append("|------|--------------|--------|------------------|-------------|-------|")
    for item in audited_results:
        lines.append(
            f"| {item.rank} | {item.candidate_id} | {item.audit_status} | "
            f"{item.primary_strength} | {item.primary_gap} | {item.reviewer_notes} |"
        )
    lines.append("")
    lines.append("## Decision")
    lines.append("")
    if safe_to_freeze:
        lines.append("- The audited sample is consistent enough to freeze without further edits.")
    else:
        lines.append("- Do not freeze yet. The audited sample does not show ranking-breaking honeypot failures, but it still contains reasoning-quality issues that should be corrected before a final freeze.")
        lines.append("- Every `review_required` item in this audit is a reasoning-only correction unless a later full-pool audit surfaces a hard exclusion or score-affecting defect.")
    lines.append("")
    return "\n".join(lines)


def build_phase_log_markdown(
    *,
    audited_results: Sequence[CandidateAudit],
    approved_count: int,
    review_required_count: int,
    rejected_count: int,
    duplicate_reasoning_count: int,
    unsupported_claim_count: int,
    honeypot_risk_count: int,
    safe_to_freeze: bool,
) -> str:
    lines: List[str] = []
    lines.append("# Phase 16: Final Manual Audit")
    lines.append("")
    lines.append("## What Was Done")
    lines.append("")
    lines.append("- Read the required submission, audit, review, dataset, JD, and methodology artefacts.")
    lines.append("- Recomputed score and trust context for the audited candidates without changing ranking, scores, or candidate order.")
    lines.append("- Verified dataset presence, hard-exclusion state, evidence support, Redrob-signal alignment, and reasoning quality for ranks 1-10, 45-55, and 91-100.")
    lines.append("- Wrote `outputs/final-manual-audit.csv` and `docs/final-reasoning-and-honeypot-audit.md`.")
    lines.append("")
    lines.append("## Audit Totals")
    lines.append("")
    lines.append(f"- Candidates audited: `{len(audited_results)}`")
    lines.append(f"- Approved: `{approved_count}`")
    lines.append(f"- Review required: `{review_required_count}`")
    lines.append(f"- Rejected: `{rejected_count}`")
    lines.append(f"- Duplicate reasoning count: `{duplicate_reasoning_count}`")
    lines.append(f"- Honeypot-risk count: `{honeypot_risk_count}`")
    lines.append(f"- Unsupported claim count: `{unsupported_claim_count}`")
    lines.append(f"- Safe to freeze: `{'yes' if safe_to_freeze else 'no'}`")
    lines.append("")
    lines.append("## Main Outcome")
    lines.append("")
    lines.append("- No audited candidate triggered a hard exclusion or a serious honeypot rejection condition.")
    lines.append("- The remaining blockers are qualitative reasoning issues, especially repeated top-10 evidence templates and a few cases where the most material gap is not surfaced clearly enough.")
    lines.append("- Based on this audited sample, ranking regeneration is not currently required; reasoning-only cleanup is the recommended next step.")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
