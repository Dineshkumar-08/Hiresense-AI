"""
Evidence-backed reasoning helpers for shortlisted candidates.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def _safe_float(value: Any, default: Optional[float] = 0.0) -> Optional[float]:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: Optional[int] = 0) -> Optional[int]:
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes"}:
            return True
        if normalized in {"false", "0", "no"}:
            return False
    return default


def _split_sentences(text: str) -> List[str]:
    normalized = _clean_text(text).replace("!", ".").replace("?", ".")
    return [part.strip() for part in normalized.split(".") if part.strip()]


def _contains_any(text: str, terms: Sequence[str]) -> bool:
    lowered = _clean_text(text).lower()
    return any(term.lower() in lowered for term in terms)


def _sentence_case(text: str) -> str:
    cleaned = _clean_text(text)
    if not cleaned:
        return ""
    return cleaned[0].lower() + cleaned[1:] if len(cleaned) > 1 else cleaned.lower()


def _trim_sentence(text: str, max_words: int = 24) -> str:
    words = _clean_text(text).split()
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]) + " ..."


class ReasoningGenerator:
    TECH_PATTERNS: Tuple[Tuple[str, Tuple[str, ...], int], ...] = (
        ("evaluation", ("ndcg", "mrr", "map", "a/b", "ab test", "offline evaluation"), 6),
        ("ranking", ("ranking", "re-rank", "learning-to-rank", "xgboost", "lightgbm", "recommendation"), 5),
        ("retrieval", ("retrieval", "semantic search", "search", "embedding", "dense retrieval", "rag"), 4),
        ("vector", ("vector", "pinecone", "weaviate", "qdrant", "milvus", "faiss", "opensearch", "elasticsearch"), 3),
        ("python", ("python", "pyspark", "pipeline", "airflow", "mlflow", "kubeflow"), 2),
    )
    ACTION_TERMS = ("built", "owned", "designed", "developed", "implemented", "deployed", "launched", "led", "shipped", "operated")
    PRODUCT_INDUSTRIES = {
        "software",
        "saas",
        "ai/ml",
        "fintech",
        "edtech",
        "e-commerce",
        "food delivery",
        "healthtech",
        "healthtech ai",
        "conversational ai",
        "adtech",
        "insurance tech",
        "gaming",
        "paper products",
        "conglomerate",
    }
    CONSULTING_INDUSTRIES = {"consulting", "it services"}

    def generate_bundle(
        self,
        candidate: Dict[str, Any],
        score_result: Any,
        direct_career_evidence: int,
        notice_period_days: int,
    ) -> Dict[str, Any]:
        profile = candidate.get("profile") or {}
        signals = candidate.get("redrob_signals") or {}
        career_history = list(candidate.get("career_history") or [])
        evidence = self._select_strongest_evidence(career_history)
        strength_sentence = self._build_strength_sentence(
            profile=profile,
            score_result=score_result,
            evidence=evidence,
            direct_career_evidence=direct_career_evidence,
        )
        practical_sentence, primary_gap = self._build_practical_sentence(
            profile=profile,
            signals=signals,
            score_result=score_result,
            notice_period_days=notice_period_days,
            candidate=candidate,
        )
        strongest_evidence = evidence["summary"] if evidence else self._fallback_evidence(profile, score_result, direct_career_evidence)
        reasoning = f"{strength_sentence} {practical_sentence}".strip()
        return {
            "reasoning": reasoning,
            "strongest_evidence": strongest_evidence,
            "primary_gap": primary_gap,
            "hard_flags": list(score_result.hard_flags),
            "soft_flags": list(score_result.soft_flags),
            "description_evidence_used": bool(evidence),
        }

    def generate(self, candidate: Dict[str, Any], features: Dict[str, Any], score: float) -> str:
        class _CompatScore:
            hard_flags: List[str] = []
            soft_flags: List[str] = []
            evidence_summary: Dict[str, Any] = {"logistics": {}}

        bundle = self.generate_bundle(
            candidate=candidate,
            score_result=_CompatScore(),
            direct_career_evidence=_safe_int(features.get("retrieval_career_description_evidence"), 0) or 0,
            notice_period_days=_safe_int(features.get("notice_period_days"), 0) or 0,
        )
        return bundle["reasoning"]

    def _select_strongest_evidence(self, career_history: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        best: Optional[Dict[str, Any]] = None
        ordered_roles = sorted(
            career_history,
            key=lambda role: (
                0 if _safe_bool(role.get("is_current"), False) else 1,
                -(_safe_int(role.get("duration_months"), 0) or 0),
            ),
        )
        for role in ordered_roles:
            title = _clean_text(role.get("title"))
            company = _clean_text(role.get("company"))
            description = _clean_text(role.get("description"))
            industry = _clean_text(role.get("industry"))
            for sentence in _split_sentences(description):
                category, score = self._classify_sentence(sentence)
                if category is None:
                    continue
                candidate_evidence = {
                    "title": title,
                    "company": company,
                    "industry": industry,
                    "sentence": sentence,
                    "category": category,
                    "score": score,
                    "summary": f"{title} at {company}: {_trim_sentence(sentence, max_words=18)}",
                }
                if best is None or candidate_evidence["score"] > best["score"]:
                    best = candidate_evidence
        return best

    def _classify_sentence(self, sentence: str) -> Tuple[Optional[str], int]:
        lowered = sentence.lower()
        best_category: Optional[str] = None
        best_score = -1
        for category, terms, weight in self.TECH_PATTERNS:
            hits = sum(1 for term in terms if term in lowered)
            if hits == 0:
                continue
            score = (hits * weight) + (2 if _contains_any(lowered, self.ACTION_TERMS) else 0)
            if best_category is None or score > best_score:
                best_category = category
                best_score = score
        return best_category, best_score

    def _build_strength_sentence(
        self,
        *,
        profile: Dict[str, Any],
        score_result: Any,
        evidence: Optional[Dict[str, Any]],
        direct_career_evidence: int,
    ) -> str:
        years = _safe_float(profile.get("years_of_experience"), 0.0) or 0.0
        title = _clean_text(profile.get("current_title")) or "Current role"
        if evidence:
            sentence_fragment = _sentence_case(_trim_sentence(evidence["sentence"], max_words=22))
            company = evidence["company"] or "the recent employer"
            evidence_title = evidence["title"] or title
            if evidence["category"] == "evaluation":
                return (
                    f"With {years:.1f} years overall, the {evidence_title} role at {company} explicitly describes {sentence_fragment}, "
                    "which is direct ranking-evaluation evidence from the career history."
                )
            if evidence["category"] == "ranking":
                return (
                    f"The recent {evidence_title} stint at {company} describes {sentence_fragment}, "
                    "giving concrete ranking-system strength from the work history rather than a skills-list-only claim."
                )
            if evidence["category"] == "retrieval":
                return (
                    f"In the career history, {evidence_title} at {company} covers {sentence_fragment}, "
                    "which is solid retrieval or semantic-search evidence for this shortlist."
                )
            if evidence["category"] == "vector":
                return (
                    f"{evidence_title} at {company} mentions {sentence_fragment}, "
                    "a useful sign of hands-on vector or search-infrastructure work backed by the description."
                )
            return (
                f"The profile's recent {evidence_title} work at {company} includes {sentence_fragment}, "
                "which shows practical engineering depth tied to the described system work."
            )
        if direct_career_evidence > 0:
            return (
                f"{title} has {years:.1f} years of experience and multiple direct career-description hits across retrieval, ranking, or production signals, "
                "so the shortlist is still grounded in written work history."
            )
        return (
            f"{title} stays on the shortlist because the profile still shows adjacent technical experience, "
            "but the direct retrieval or ranking evidence is comparatively thin."
        )

    def _build_practical_sentence(
        self,
        *,
        profile: Dict[str, Any],
        signals: Dict[str, Any],
        score_result: Any,
        notice_period_days: int,
        candidate: Dict[str, Any],
    ) -> Tuple[str, str]:
        soft_flags = list(getattr(score_result, "soft_flags", []))
        days_since_active = _safe_int(
            (getattr(score_result, "evidence_summary", {}) or {}).get("logistics", {}).get("days_since_active"),
            None,
        )
        location = _clean_text(profile.get("location")) or _clean_text(profile.get("country")) or "unknown location"
        open_to_work = _safe_bool(signals.get("open_to_work_flag"), False)
        willing_to_relocate = _safe_bool(signals.get("willing_to_relocate"), False)
        response_rate = _safe_float(signals.get("recruiter_response_rate"), None)
        current_industry = _clean_text(profile.get("current_industry"))

        if soft_flags:
            primary_gap = self._flag_explanation(soft_flags[0])
            return (
                f"The main hiring gap is {primary_gap}; location is {location} and notice is {notice_period_days} days.",
                primary_gap,
            )

        if notice_period_days > 90:
            gap = f"a long {notice_period_days}-day notice period"
            return (
                f"The main hiring gap is {gap}, even though the technical evidence is stronger than most of the broader pool.",
                gap,
            )

        if days_since_active is not None and days_since_active > 90:
            gap = f"stale platform activity at {days_since_active} days"
            return (
                f"The main hiring gap is {gap}, which lowers interviewability despite the technical match.",
                gap,
            )

        country = _clean_text(profile.get("country")).lower()
        if country and country != "india" and not willing_to_relocate:
            gap = "no stated relocation signal for an international profile"
            return (
                f"The main hiring gap is {gap}, so location logistics would need manual review before outreach.",
                gap,
            )

        product_signal = self._is_product_context(candidate, current_industry)
        if open_to_work and days_since_active is not None and notice_period_days <= 30:
            signal = f"active {days_since_active} days ago, open to work, and available on a {notice_period_days}-day notice"
            if product_signal:
                signal += " with product-side career context"
            return (f"A practical hiring signal is that the candidate is {signal}.", "")

        if location:
            india_preferred = country == "india" and any(city in location.lower() for city in ("pune", "noida", "bangalore", "bengaluru", "hyderabad", "mumbai", "delhi", "gurgaon", "gurugram", "chennai"))
            if india_preferred and notice_period_days <= 60:
                return (
                    f"A practical hiring signal is the workable location in {location} with a {notice_period_days}-day notice period.",
                    "",
                )

        if response_rate is not None and response_rate >= 0.40:
            return (
                f"A practical hiring signal is a recruiter response rate of {response_rate:.2f} with notice at {notice_period_days} days.",
                "",
            )

        return (
            f"A practical hiring signal is the current location in {location} with notice at {notice_period_days} days, though recruiter-side availability would still need confirmation.",
            "",
        )

    def _flag_explanation(self, flag: str) -> str:
        cleaned = _clean_text(flag)
        if ":" in cleaned:
            return cleaned.split(":", 1)[1].strip()
        return cleaned

    def _fallback_evidence(self, profile: Dict[str, Any], score_result: Any, direct_career_evidence: int) -> str:
        title = _clean_text(profile.get("current_title")) or "Current role"
        if direct_career_evidence > 0:
            return f"{title}: {direct_career_evidence} direct career-description evidence hits"
        return f"{title}: adjacent technical evidence only"

    def _is_product_context(self, candidate: Dict[str, Any], current_industry: str) -> bool:
        if current_industry.lower() in self.PRODUCT_INDUSTRIES:
            return True
        career_history = candidate.get("career_history") or []
        product_months = 0
        consulting_months = 0
        for role in career_history:
            industry = _clean_text(role.get("industry")).lower()
            months = _safe_int(role.get("duration_months"), 0) or 0
            if industry in self.PRODUCT_INDUSTRIES:
                product_months += months
            if industry in self.CONSULTING_INDUSTRIES:
                consulting_months += months
        return product_months > 0 and product_months >= consulting_months
