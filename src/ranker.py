"""
Streaming ranking orchestration for Phase 7.
"""

from __future__ import annotations

import csv
import heapq
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from src.scorer import ScoreResult, Scorer

logger = logging.getLogger(__name__)

SUBMISSION_COLUMNS = ["candidate_id", "rank", "score", "reasoning"]
AUDIT_COLUMNS = [
    "candidate_id",
    "final_score",
    "base_score",
    "technical_core",
    "experience_quality",
    "role_trajectory",
    "location_logistics",
    "behavioral_fit",
    "availability_multiplier",
    "trust_multiplier",
    "soft_penalty_points",
    "hard_excluded",
    "hard_flags",
    "soft_flags",
    "top10_eligible",
    "evidence_summary",
]


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def _split_sentences(text: str) -> List[str]:
    normalized = _clean_text(text).replace("!", ".").replace("?", ".")
    return [part.strip() for part in normalized.split(".") if part.strip()]


@dataclass(order=True)
class HeapItem:
    strength_key: Tuple[Any, ...]
    candidate_id: str
    entry: "RankedCandidate" = field(compare=False)


@dataclass
class RankedCandidate:
    candidate_id: str
    score_result: ScoreResult
    direct_career_evidence: int
    notice_period_days: int
    interview_completion: float
    context: Dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""
    submission_score: float = 0.0

    @property
    def final_score(self) -> float:
        return float(self.score_result.final_score)

    @property
    def top10_eligible(self) -> bool:
        return bool(self.score_result.top10_eligible)

    @property
    def hard_excluded(self) -> bool:
        return bool(self.score_result.hard_excluded)

    def to_submission_row(self, rank: int) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "rank": rank,
            "score": f"{self.submission_score:.4f}",
            "reasoning": self.reasoning,
        }

    def to_audit_row(self) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "final_score": f"{self.score_result.final_score:.4f}",
            "base_score": f"{self.score_result.base_score:.4f}",
            "technical_core": f"{self.score_result.technical_core:.4f}",
            "experience_quality": f"{self.score_result.experience_quality:.4f}",
            "role_trajectory": f"{self.score_result.role_trajectory:.4f}",
            "location_logistics": f"{self.score_result.location_logistics:.4f}",
            "behavioral_fit": f"{self.score_result.behavioral_fit:.4f}",
            "availability_multiplier": f"{self.score_result.availability_multiplier:.4f}",
            "trust_multiplier": f"{self.score_result.trust_multiplier:.4f}",
            "soft_penalty_points": f"{self.score_result.soft_penalty_points:.4f}",
            "hard_excluded": str(self.score_result.hard_excluded),
            "hard_flags": " | ".join(self.score_result.hard_flags),
            "soft_flags": " | ".join(self.score_result.soft_flags),
            "top10_eligible": str(self.score_result.top10_eligible),
            "evidence_summary": json.dumps(self.score_result.evidence_summary, sort_keys=True),
        }


@dataclass
class RankingRunStats:
    total_candidates: int = 0
    hard_exclusions: int = 0
    top10_eligible_seen: int = 0
    submitted_rows: int = 0
    audit_rows: int = 0
    submission_score_min: float = 0.0
    submission_score_max: float = 0.0
    final_score_min: float = 0.0
    final_score_max: float = 0.0


class CandidateRanker:
    DIRECT_EVIDENCE_FIELDS = (
        "retrieval",
        "ranking",
        "vector_db",
        "evaluation",
        "python",
        "production",
    )

    def __init__(
        self,
        *,
        scorer: Optional[Scorer] = None,
        shortlist_size: int = 100,
        audit_size: int = 200,
        general_heap_size: int = 260,
        top10_pool_size: int = 40,
    ):
        self.scorer = scorer or Scorer()
        self.shortlist_size = shortlist_size
        self.audit_size = audit_size
        self.general_heap_size = max(general_heap_size, audit_size + 10)
        self.top10_pool_size = max(top10_pool_size, 10)

    def process_stream(
        self,
        candidates: Iterable[Dict[str, Any]],
    ) -> Dict[str, Any]:
        general_heap: List[HeapItem] = []
        top10_heap: List[HeapItem] = []

        stats = RankingRunStats()

        for raw_candidate in candidates:
            stats.total_candidates += 1
            entry = self._score_candidate(raw_candidate)

            if entry.hard_excluded:
                stats.hard_exclusions += 1
                continue

            if entry.top10_eligible:
                stats.top10_eligible_seen += 1
                self._push_bounded(top10_heap, entry, self.top10_pool_size, self._top10_strength_key(entry))

            self._push_bounded(general_heap, entry, self.general_heap_size, self._general_strength_key(entry))

        selected_top10 = self._sorted_desc([item.entry for item in top10_heap], self._top10_sort_key)[:10]
        selected_top10_ids = {entry.candidate_id for entry in selected_top10}

        remaining_pool = [item.entry for item in general_heap if item.entry.candidate_id not in selected_top10_ids]
        remaining_ranked = self._sorted_desc(remaining_pool, self._general_sort_key)

        final_ranked = selected_top10 + remaining_ranked
        final_ranked = self._apply_submission_scores(final_ranked)
        self._ensure_reasoning(final_ranked[: max(self.shortlist_size, self.audit_size)])

        submission_rows = [entry.to_submission_row(rank=index + 1) for index, entry in enumerate(final_ranked[: self.shortlist_size])]
        audit_rows = [entry.to_audit_row() for entry in final_ranked[: self.audit_size]]

        submitted_candidates = final_ranked[: self.shortlist_size]
        audited_candidates = final_ranked[: self.audit_size]

        stats.submitted_rows = len(submission_rows)
        stats.audit_rows = len(audit_rows)
        if submitted_candidates:
            stats.submission_score_max = submitted_candidates[0].submission_score
            stats.submission_score_min = submitted_candidates[-1].submission_score
            final_scores = [entry.final_score for entry in submitted_candidates]
            stats.final_score_max = max(final_scores)
            stats.final_score_min = min(final_scores)

        return {
            "submission_rows": submission_rows,
            "audit_rows": audit_rows,
            "top_ranked_entries": final_ranked[: self.audit_size],
            "stats": stats,
        }

    def select_top_k(self, candidates: Sequence[Dict[str, Any]], k: int = 100) -> List[Dict[str, Any]]:
        ranked_entries = [self._entry_from_ranked_dict(candidate) for candidate in candidates]
        ordered = self._sorted_desc(ranked_entries, self._general_sort_key)
        ordered = self._apply_submission_scores(ordered)
        return [entry.to_submission_row(index + 1) for index, entry in enumerate(ordered[:k])]

    def write_submission_csv(self, ranked_candidates: Sequence[Dict[str, Any]], output_path: str) -> None:
        self._write_csv(output_path, SUBMISSION_COLUMNS, ranked_candidates)

    def write_audit_csv(self, audit_rows: Sequence[Dict[str, Any]], output_path: str) -> None:
        self._write_csv(output_path, AUDIT_COLUMNS, audit_rows)

    def _write_csv(self, output_path: str, headers: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(headers))
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    def _score_candidate(self, candidate: Dict[str, Any]) -> RankedCandidate:
        score_result = self.scorer.score_candidate(candidate)
        direct_career_evidence = self._direct_career_evidence(score_result)
        signals = candidate.get("redrob_signals") or {}
        notice_period_days = _safe_int(
            score_result.evidence_summary.get("logistics", {}).get("notice_period_days"),
            _safe_int(signals.get("notice_period_days"), 9999),
        )
        interview_completion = _safe_float(signals.get("interview_completion_rate"), 0.0)
        return RankedCandidate(
            candidate_id=score_result.candidate_id,
            score_result=score_result,
            direct_career_evidence=direct_career_evidence,
            notice_period_days=notice_period_days,
            interview_completion=interview_completion,
            context={
                "profile": candidate.get("profile") or {},
                "career_history": candidate.get("career_history") or [],
                "redrob_signals": signals,
            },
        )

    def _entry_from_ranked_dict(self, candidate: Dict[str, Any]) -> RankedCandidate:
        score_value = _safe_float(candidate.get("score", candidate.get("final_score")), 0.0)
        score_result = ScoreResult(
            candidate_id=_clean_text(candidate.get("candidate_id")),
            technical_core=_safe_float(candidate.get("technical_core"), 0.0),
            experience_quality=_safe_float(candidate.get("experience_quality"), 0.0),
            role_trajectory=_safe_float(candidate.get("role_trajectory"), 0.0),
            location_logistics=_safe_float(candidate.get("location_logistics"), 0.0),
            behavioral_fit=_safe_float(candidate.get("behavioral_fit"), 0.0),
            base_score=_safe_float(candidate.get("base_score"), score_value),
            availability_multiplier=_safe_float(candidate.get("availability_multiplier"), 1.0),
            trust_multiplier=_safe_float(candidate.get("trust_multiplier"), 1.0),
            soft_penalty_points=_safe_float(candidate.get("soft_penalty_points"), 0.0),
            final_score=score_value,
            hard_excluded=bool(candidate.get("hard_excluded", False)),
            hard_flags=list(candidate.get("hard_flags", [])),
            soft_flags=list(candidate.get("soft_flags", [])),
            evidence_summary=dict(candidate.get("evidence_summary", {})),
            top10_eligible=bool(candidate.get("top10_eligible", False)),
        )
        return RankedCandidate(
            candidate_id=score_result.candidate_id,
            score_result=score_result,
            direct_career_evidence=_safe_int(candidate.get("direct_career_evidence"), 0),
            notice_period_days=_safe_int(candidate.get("notice_period_days"), 9999),
            interview_completion=_safe_float(candidate.get("interview_completion"), 0.0),
            context=dict(candidate.get("context", {})),
            reasoning=_clean_text(candidate.get("reasoning")) or "No reasoning provided.",
            submission_score=score_value,
        )

    def _push_bounded(
        self,
        heap: List[HeapItem],
        entry: RankedCandidate,
        limit: int,
        strength_key: Tuple[Any, ...],
    ) -> None:
        item = HeapItem(strength_key=strength_key, candidate_id=entry.candidate_id, entry=entry)
        if len(heap) < limit:
            heapq.heappush(heap, item)
            return
        if item.strength_key > heap[0].strength_key:
            heapq.heapreplace(heap, item)

    def _apply_submission_scores(self, ranked_entries: Sequence[RankedCandidate]) -> List[RankedCandidate]:
        finalized: List[RankedCandidate] = []
        previous_score: Optional[float] = None
        for index, entry in enumerate(ranked_entries):
            priority_boost = 1000.0 if index < 10 and entry.top10_eligible else 0.0
            score = round(entry.final_score + priority_boost, 4)
            if previous_score is not None:
                if score >= previous_score:
                    score = round(previous_score - 0.0001, 4)
            entry.submission_score = score
            previous_score = score
            finalized.append(entry)
        return finalized

    def _general_strength_key(self, entry: RankedCandidate) -> Tuple[Any, ...]:
        return (
            entry.final_score,
            entry.direct_career_evidence,
            -entry.notice_period_days,
            entry.interview_completion,
            -self._candidate_number(entry.candidate_id),
        )

    def _top10_strength_key(self, entry: RankedCandidate) -> Tuple[Any, ...]:
        return (
            entry.final_score,
            entry.direct_career_evidence,
            -entry.notice_period_days,
            entry.interview_completion,
            -self._candidate_number(entry.candidate_id),
        )

    def _general_sort_key(self, entry: RankedCandidate) -> Tuple[Any, ...]:
        return (
            -entry.final_score,
            -entry.direct_career_evidence,
            entry.notice_period_days,
            -entry.interview_completion,
            entry.candidate_id,
        )

    def _top10_sort_key(self, entry: RankedCandidate) -> Tuple[Any, ...]:
        return (
            -entry.final_score,
            -entry.direct_career_evidence,
            entry.notice_period_days,
            -entry.interview_completion,
            entry.candidate_id,
        )

    def _sorted_desc(
        self,
        entries: Sequence[RankedCandidate],
        key_func,
    ) -> List[RankedCandidate]:
        return sorted(entries, key=key_func)

    def _direct_career_evidence(self, score_result: ScoreResult) -> int:
        direct = score_result.evidence_summary.get("direct_evidence", {})
        return sum(_safe_int(direct.get(field), 0) for field in self.DIRECT_EVIDENCE_FIELDS)

    def _build_reasoning(
        self,
        candidate: Dict[str, Any],
        score_result: ScoreResult,
        direct_career_evidence: int,
        notice_period_days: int,
    ) -> str:
        profile = candidate.get("profile") or {}
        signals = candidate.get("redrob_signals") or {}
        career_history = candidate.get("career_history") or []
        strengths = self._strength_sentences(career_history)
        strength_text = strengths[0] if strengths else self._fallback_strength(profile, score_result, direct_career_evidence)
        signal_text = self._practical_signal(profile, signals, score_result, notice_period_days)
        return f"Strength: {strength_text}. Practical signal: {signal_text}."

    def _ensure_reasoning(self, entries: Sequence[RankedCandidate]) -> None:
        for entry in entries:
            if entry.reasoning:
                continue
            entry.reasoning = self._build_reasoning(
                entry.context,
                entry.score_result,
                entry.direct_career_evidence,
                entry.notice_period_days,
            )

    def _strength_sentences(self, career_history: Sequence[Dict[str, Any]]) -> List[str]:
        positive_terms = (
            "retrieval",
            "ranking",
            "search",
            "embedding",
            "vector",
            "recommendation",
            "ndcg",
            "mrr",
            "map",
            "deployed",
            "production",
        )
        strengths: List[str] = []
        for role in reversed(career_history):
            company = _clean_text(role.get("company"))
            title = _clean_text(role.get("title"))
            for sentence in _split_sentences(role.get("description")):
                lowered = sentence.lower()
                if any(term in lowered for term in positive_terms):
                    strengths.append(f"{title} at {company} {sentence[0].lower() + sentence[1:] if len(sentence) > 1 else sentence.lower()}")
                    break
        return strengths

    def _fallback_strength(
        self,
        profile: Dict[str, Any],
        score_result: ScoreResult,
        direct_career_evidence: int,
    ) -> str:
        current_title = _clean_text(profile.get("current_title")) or "current role"
        location = _clean_text(profile.get("location")) or "the stated market"
        if direct_career_evidence > 0:
            return f"{current_title} shows direct production evidence across {direct_career_evidence} career-description signals"
        if score_result.experience_quality >= score_result.role_trajectory:
            return f"{current_title} shows stronger experience quality than trajectory noise in {location}"
        return f"{current_title} still has enough adjacent technical evidence to remain competitive"

    def _practical_signal(
        self,
        profile: Dict[str, Any],
        signals: Dict[str, Any],
        score_result: ScoreResult,
        notice_period_days: int,
    ) -> str:
        location = _clean_text(profile.get("location")) or _clean_text(profile.get("country")) or "unknown location"
        days_since_active = score_result.evidence_summary.get("logistics", {}).get("days_since_active")
        open_to_work = bool(signals.get("open_to_work_flag", False))
        if score_result.soft_flags:
            first_flag = _clean_text(score_result.soft_flags[0]).split(":", 1)[-1].strip()
            return f"{first_flag}; location is {location} and notice is {notice_period_days} days"
        if open_to_work and isinstance(days_since_active, int):
            return f"active {days_since_active} days ago, open to work, and notice is {notice_period_days} days"
        if isinstance(days_since_active, int):
            return f"active {days_since_active} days ago with interview completion {signals.get('interview_completion_rate', '0')}"
        return f"location is {location} and trust multiplier is {score_result.trust_multiplier:.2f}"

    def _candidate_number(self, candidate_id: str) -> int:
        try:
            return int(candidate_id.split("_")[-1])
        except (TypeError, ValueError, AttributeError):
            return 0
