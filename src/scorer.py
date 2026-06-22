"""
Source-aware deterministic scoring engine for candidate ranking.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence

from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE
from src.trust_checks import TrustAssessment, TrustChecker

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScoreResult:
    candidate_id: str
    technical_core: float
    experience_quality: float
    role_trajectory: float
    location_logistics: float
    behavioral_fit: float
    base_score: float
    availability_multiplier: float
    trust_multiplier: float
    soft_penalty_points: float
    final_score: float
    hard_excluded: bool
    hard_flags: List[str]
    soft_flags: List[str]
    evidence_summary: Dict[str, Any]
    top10_eligible: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: Optional[int] = None) -> Optional[int]:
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


def _contains_any(text: str, terms: Sequence[str]) -> bool:
    normalized = _clean_text(text).lower()
    return any(term.lower() in normalized for term in terms)


class Scorer:
    OWNERSHIP_TERMS = (
        "owned",
        "ownership",
        "shipped",
        "launched",
        "built end-to-end",
        "built and deployed",
        "drove",
        "led",
        "roadmap",
        "product",
        "production",
    )
    RESEARCH_ONLY_TERMS = (
        "published",
        "publication",
        "paper",
        "papers",
        "icml",
        "neurips",
        "emnlp",
        "acl",
        "phd",
        "research lab",
        "academic",
    )
    TOP10_BLOCKING_SOFT_FLAG_PREFIXES = (
        "CONSULTING_ONLY_PROFILE",
        "INTERNATIONAL_WITHOUT_RELOCATION",
        "LONG_NOTICE_PERIOD",
        "MODERATE_EXPERIENCE_MISMATCH",
    )

    def __init__(
        self,
        evaluation_date: str = DEFAULT_EVALUATION_DATE,
        feature_extractor: Optional[FeatureExtractor] = None,
        trust_checker: Optional[TrustChecker] = None,
    ):
        self.evaluation_date = evaluation_date
        self.extractor = feature_extractor or FeatureExtractor(evaluation_date=evaluation_date)
        self.trust_checker = trust_checker or TrustChecker(evaluation_date=evaluation_date, extractor=self.extractor)

    def score_candidate(self, candidate: Dict[str, Any]) -> ScoreResult:
        extracted = self.extractor.extract(candidate)
        features = self.extractor.extract_scoring_features_from_extracted(extracted, candidate)
        trust_assessment = self.trust_checker.assess_extracted(candidate, extracted)
        return self.compute_result(
            payload=features,
            trust_assessment=trust_assessment,
            candidate=candidate,
        )

    def compute_result(
        self,
        payload: Dict[str, Any],
        trust_assessment: Optional[TrustAssessment] = None,
        candidate: Optional[Dict[str, Any]] = None,
    ) -> ScoreResult:
        if self._looks_like_candidate(payload):
            candidate = payload
            return self.score_candidate(candidate)

        candidate_id = _clean_text(payload.get("candidate_id")) or "UNKNOWN"
        trust = trust_assessment or self._trust_from_payload(payload)

        if trust.hard_excluded:
            evidence_summary = self._build_evidence_summary(payload, candidate, trust, top10_eligible=False)
            return ScoreResult(
                candidate_id=candidate_id,
                technical_core=0.0,
                experience_quality=0.0,
                role_trajectory=0.0,
                location_logistics=0.0,
                behavioral_fit=0.0,
                base_score=0.0,
                availability_multiplier=self._availability_multiplier(payload),
                trust_multiplier=trust.trust_multiplier,
                soft_penalty_points=trust.soft_penalty_points,
                final_score=0.0,
                hard_excluded=True,
                hard_flags=list(trust.hard_flags),
                soft_flags=list(trust.soft_flags),
                evidence_summary=evidence_summary,
                top10_eligible=False,
            )

        technical_core = self._technical_core(payload)
        experience_quality = self._experience_quality(payload)
        role_trajectory = self._role_trajectory(payload, candidate)
        location_logistics = self._location_logistics(payload)
        behavioral_fit = self._behavioral_fit(payload, candidate)

        base_score = round(
            technical_core
            + experience_quality
            + role_trajectory
            + location_logistics
            + behavioral_fit,
            4,
        )
        availability_multiplier = self._availability_multiplier(payload)
        raw_final = (base_score * availability_multiplier * trust.trust_multiplier) - trust.soft_penalty_points
        final_score = round(max(0.0, min(105.0, raw_final)), 4)

        top10_eligible = self._is_top10_eligible(payload, candidate, trust)
        evidence_summary = self._build_evidence_summary(payload, candidate, trust, top10_eligible=top10_eligible)

        return ScoreResult(
            candidate_id=candidate_id,
            technical_core=technical_core,
            experience_quality=experience_quality,
            role_trajectory=role_trajectory,
            location_logistics=location_logistics,
            behavioral_fit=behavioral_fit,
            base_score=base_score,
            availability_multiplier=availability_multiplier,
            trust_multiplier=trust.trust_multiplier,
            soft_penalty_points=round(trust.soft_penalty_points, 4),
            final_score=final_score,
            hard_excluded=False,
            hard_flags=list(trust.hard_flags),
            soft_flags=list(trust.soft_flags),
            evidence_summary=evidence_summary,
            top10_eligible=top10_eligible,
        )

    def compute_score(self, payload: Dict[str, Any]) -> float:
        return self.compute_result(payload).final_score

    def _technical_core(self, features: Dict[str, Any]) -> float:
        retrieval_desc = _safe_int(features.get("retrieval_career_description_evidence"), 0) or 0
        ranking_desc = _safe_int(features.get("ranking_career_description_evidence"), 0) or 0
        vector_desc = _safe_int(features.get("vector_db_career_description_evidence"), 0) or 0
        evaluation_desc = _safe_int(features.get("evaluation_career_description_evidence"), 0) or 0
        python_desc = _safe_int(features.get("python_career_description_evidence"), 0) or 0
        fine_tuning_desc = _safe_int(features.get("fine_tuning_career_description_evidence"), 0) or 0

        retrieval_skills = _safe_int(features.get("retrieval_skills_evidence"), 0) or 0
        ranking_skills = _safe_int(features.get("ranking_skills_evidence"), 0) or 0
        vector_skills = _safe_int(features.get("vector_db_skills_evidence"), 0) or 0
        evaluation_skills = _safe_int(features.get("evaluation_skills_evidence"), 0) or 0
        python_skills = _safe_int(features.get("python_skills_evidence"), 0) or 0
        fine_tuning_skills = _safe_int(features.get("fine_tuning_skills_evidence"), 0) or 0

        production = _safe_int(features.get("production_deployment_evidence"), 0) or 0
        scale = _safe_int(features.get("scale_metrics_evidence"), 0) or 0
        current_hands_on = _safe_int(features.get("current_hands_on_technical_role"), 0) or 0

        desc_retrieval_signal = retrieval_desc + ranking_desc
        skill_retrieval_signal = retrieval_skills + ranking_skills

        retrieval_score = self._evidence_component(
            desc_hits=desc_retrieval_signal,
            skill_hits=skill_retrieval_signal,
            max_points=16.0,
            desc_weight=3.6,
            skill_weight=0.7,
            skill_only_cap=5.0,
            support_bonus=min(4.0, production * 0.8 + scale * 0.6),
        )
        if ranking_desc == 0:
            retrieval_score = min(retrieval_score, 12.0 if evaluation_desc > 0 else 10.5)
        evaluation_score = self._evidence_component(
            desc_hits=evaluation_desc,
            skill_hits=evaluation_skills,
            max_points=8.0,
            desc_weight=4.0,
            skill_weight=0.6,
            skill_only_cap=2.0,
            support_bonus=min(1.5, production * 0.3),
        )
        vector_score = self._evidence_component(
            desc_hits=vector_desc,
            skill_hits=vector_skills,
            max_points=8.0,
            desc_weight=3.2,
            skill_weight=0.8,
            skill_only_cap=3.0,
            support_bonus=min(2.0, production * 0.5 + scale * 0.3),
        )
        python_score = self._evidence_component(
            desc_hits=python_desc,
            skill_hits=python_skills,
            max_points=4.0,
            desc_weight=1.8,
            skill_weight=0.4,
            skill_only_cap=1.5,
            support_bonus=1.0 if current_hands_on else 0.0,
        )
        fine_tuning_score = self._evidence_component(
            desc_hits=fine_tuning_desc,
            skill_hits=fine_tuning_skills,
            max_points=4.0,
            desc_weight=2.0,
            skill_weight=0.5,
            skill_only_cap=1.5,
            support_bonus=0.0,
        )

        return round(
            min(40.0, retrieval_score + evaluation_score + vector_score + python_score + fine_tuning_score),
            4,
        )

    def _experience_quality(self, features: Dict[str, Any]) -> float:
        product_ratio = max(0.0, min(1.0, _safe_float(features.get("product_company_ratio"), 0.0)))
        years = _safe_float(features.get("exp_years", features.get("total_experience")), 0.0)
        current_hands_on = (_safe_int(features.get("current_hands_on_technical_role"), 0) or 0) == 1
        ml_ratio = max(0.0, min(1.0, _safe_float(features.get("applied_ml_career_ratio"), 0.0)))

        product_score = round(product_ratio * 10.0, 4)
        years_score = round(6.0 * max(0.0, 1.0 - (abs(years - 7.0) / 4.0)), 4)
        hands_on_score = 5.0 if current_hands_on else 0.5
        ml_score = round(ml_ratio * 4.0, 4)

        return round(min(25.0, product_score + years_score + hands_on_score + ml_score), 4)

    def _role_trajectory(self, features: Dict[str, Any], candidate: Optional[Dict[str, Any]]) -> float:
        titles = list(features.get("recent_titles") or self._recent_titles(candidate))
        title_text = " ".join(titles[-2:]).lower() if titles else ""
        retrieval_desc = (_safe_int(features.get("retrieval_career_description_present"), 0) or 0) == 1
        ranking_desc = (_safe_int(features.get("ranking_career_description_present"), 0) or 0) == 1
        vector_desc = (_safe_int(features.get("vector_db_career_description_present"), 0) or 0) == 1
        current_hands_on = (_safe_int(features.get("current_hands_on_technical_role"), 0) or 0) == 1

        if _contains_any(title_text, self.extractor.term_groups.get("strong_ai_titles", [])):
            title_score = 7.0
        elif current_hands_on and (retrieval_desc or ranking_desc or vector_desc):
            title_score = 5.5
        elif current_hands_on:
            title_score = 3.5
        else:
            title_score = 0.5

        trajectory_label = _clean_text(features.get("career_trajectory_label")).lower()
        if trajectory_label == "toward_ml":
            trajectory_score = 5.0
        elif trajectory_label == "stable_ml":
            trajectory_score = 4.0
        elif trajectory_label == "stable":
            trajectory_score = 3.0
        elif trajectory_label == "away_from_ml":
            trajectory_score = 0.5
        else:
            trajectory_score = 2.0 if current_hands_on else 0.0

        cv_dominance = max(0.0, min(1.0, _safe_float(features.get("cv_speech_robotics_dominance"), 0.0)))
        if cv_dominance >= 0.6 and not (retrieval_desc or ranking_desc or vector_desc):
            domain_score = 0.0
        elif cv_dominance >= 0.3 and not (retrieval_desc or ranking_desc or vector_desc):
            domain_score = 1.0
        else:
            domain_score = 3.0

        return round(min(15.0, title_score + trajectory_score + domain_score), 4)

    def _location_logistics(self, features: Dict[str, Any]) -> float:
        location_label = _clean_text(features.get("normalized_location_tier_label")).lower()
        notice_period = _safe_int(features.get("notice_period_days", features.get("notice_period")), None)

        location_score = {
            "pune_noida": 6.0,
            "preferred_india": 5.0,
            "tier1_india": 4.0,
            "other_india": 3.0,
            "outside_india_relocatable": 4.0,
            "outside_india": 2.0,
        }.get(location_label, 2.0)

        if notice_period is None:
            notice_score = 1.0
        elif notice_period <= 30:
            notice_score = 4.0
        elif notice_period <= 60:
            notice_score = 2.0
        elif notice_period <= 90:
            notice_score = 1.0
        else:
            notice_score = 0.0

        return round(min(10.0, location_score + notice_score), 4)

    def _behavioral_fit(self, features: Dict[str, Any], candidate: Optional[Dict[str, Any]]) -> float:
        response_rate = _safe_float(features.get("response_rate"), 0.0)
        interview_completion = _safe_float(features.get("interview_completion"), 0.0)
        offer_acceptance = features.get("offer_acceptance")
        profile_completeness = _safe_float(features.get("profile_completeness"), 0.0)
        open_to_work = (_safe_int(features.get("open_to_work_status"), None) == 1) or (_safe_float(features.get("open_to_work"), 0.0) >= 1.0)
        avg_response_time = self._response_time_hours(candidate)
        if avg_response_time is None:
            avg_response_time = _safe_float(features.get("avg_response_time_hours"), None)

        open_to_work_score = 2.0 if open_to_work else 0.0
        if response_rate >= 0.60:
            response_score = 3.0
        elif response_rate >= 0.40:
            response_score = 2.0
        elif response_rate >= 0.25:
            response_score = 1.0
        else:
            response_score = 0.0

        if interview_completion >= 0.80:
            interview_score = 2.0
        elif interview_completion >= 0.60:
            interview_score = 1.0
        else:
            interview_score = 0.0

        if offer_acceptance in (-1, None, ""):
            offer_score = 0.5
        else:
            offer_value = _safe_float(offer_acceptance, 0.0)
            offer_score = 1.0 if offer_value >= 0.70 else 0.0

        if avg_response_time is None:
            response_time_score = 0.5
        elif avg_response_time < 24:
            response_time_score = 1.0
        elif avg_response_time <= 72:
            response_time_score = 0.5
        else:
            response_time_score = 0.0

        if profile_completeness >= 80:
            completeness_score = 1.0
        elif profile_completeness >= 60:
            completeness_score = 0.5
        else:
            completeness_score = 0.0

        return round(
            min(
                10.0,
                open_to_work_score
                + response_score
                + interview_score
                + offer_score
                + response_time_score
                + completeness_score,
            ),
            4,
        )

    def _availability_multiplier(self, features: Dict[str, Any]) -> float:
        days_since_active = features.get("days_since_active")
        days = _safe_int(days_since_active, None)
        if days is None:
            return 1.0
        if days <= 30:
            return 1.05
        if days <= 90:
            return 1.0
        if days <= 180:
            return 0.75
        return 0.50

    def _is_top10_eligible(
        self,
        features: Dict[str, Any],
        candidate: Optional[Dict[str, Any]],
        trust: TrustAssessment,
    ) -> bool:
        if trust.hard_excluded:
            return False

        direct = self._direct_evidence(features)
        retrieval_desc_present = (_safe_int(features.get("retrieval_career_description_present"), 0) or 0) == 1
        ranking_desc_present = (_safe_int(features.get("ranking_career_description_present"), 0) or 0) == 1
        vector_desc_present = (_safe_int(features.get("vector_db_career_description_present"), 0) or 0) == 1
        has_direct_desc_evidence = retrieval_desc_present or ranking_desc_present or vector_desc_present
        if not has_direct_desc_evidence:
            return False

        product_ratio = _safe_float(features.get("product_company_ratio"), 0.0)
        ownership_evidence = self._has_ownership_evidence(candidate)
        if not ownership_evidence:
            ownership_evidence = (_safe_int(features.get("ownership_evidence_present"), 0) or 0) == 1
        if product_ratio < 0.15 and not ownership_evidence:
            return False
        if product_ratio < 0.25 and not self._current_industry_is_product(candidate):
            return False

        days_since_active = _safe_int(features.get("days_since_active"), None)
        if days_since_active is None or days_since_active > 90:
            return False

        notice_period = _safe_int(features.get("notice_period_days", features.get("notice_period")), None)
        if notice_period is None or notice_period > 60:
            return False

        open_to_work = (_safe_int(features.get("open_to_work_status"), 0) or 0) == 1
        response_rate = _safe_float(features.get("response_rate"), 0.0)
        if not open_to_work and response_rate < 0.25:
            return False

        if direct["production"] < 2 and not ownership_evidence:
            return False

        if direct["ranking"] == 0 and direct["evaluation"] == 0:
            return False

        if not self._current_role_is_directly_aligned(candidate, features):
            return False

        if self._is_research_only(candidate, features):
            return False

        cv_dominance = _safe_float(features.get("cv_speech_robotics_dominance"), 0.0)
        if cv_dominance >= 0.6 and not has_direct_desc_evidence:
            return False

        location_label = _clean_text(features.get("normalized_location_tier_label")).lower()
        willing_to_relocate = bool(features.get("willing_to_relocate"))
        if location_label == "outside_india" and not willing_to_relocate:
            return False

        if trust.trust_multiplier < 0.90 or trust.soft_penalty_points > 10.0:
            return False

        if any(
            flag.startswith(prefix)
            for flag in trust.soft_flags
            for prefix in self.TOP10_BLOCKING_SOFT_FLAG_PREFIXES
        ):
            return False

        return True

    def _build_evidence_summary(
        self,
        features: Dict[str, Any],
        candidate: Optional[Dict[str, Any]],
        trust: TrustAssessment,
        top10_eligible: bool,
    ) -> Dict[str, Any]:
        ownership_evidence = self._has_ownership_evidence(candidate)
        if not ownership_evidence:
            ownership_evidence = (_safe_int(features.get("ownership_evidence_present"), 0) or 0) == 1
        return {
            "evaluation_date": self.evaluation_date,
            "direct_evidence": {
                "retrieval": int(_safe_int(features.get("retrieval_career_description_evidence"), 0) or 0),
                "ranking": int(_safe_int(features.get("ranking_career_description_evidence"), 0) or 0),
                "vector_db": int(_safe_int(features.get("vector_db_career_description_evidence"), 0) or 0),
                "evaluation": int(_safe_int(features.get("evaluation_career_description_evidence"), 0) or 0),
                "python": int(_safe_int(features.get("python_career_description_evidence"), 0) or 0),
                "production": int(_safe_int(features.get("production_deployment_evidence"), 0) or 0),
            },
            "skills_evidence": {
                "retrieval": int(_safe_int(features.get("retrieval_skills_evidence"), 0) or 0),
                "ranking": int(_safe_int(features.get("ranking_skills_evidence"), 0) or 0),
                "vector_db": int(_safe_int(features.get("vector_db_skills_evidence"), 0) or 0),
                "evaluation": int(_safe_int(features.get("evaluation_skills_evidence"), 0) or 0),
            },
            "career_context": {
                "product_company_ratio": round(_safe_float(features.get("product_company_ratio"), 0.0), 4),
                "applied_ml_career_ratio": round(_safe_float(features.get("applied_ml_career_ratio"), 0.0), 4),
                "career_trajectory_label": _clean_text(features.get("career_trajectory_label")),
                "ownership_evidence": ownership_evidence,
            },
            "logistics": {
                "days_since_active": _safe_int(features.get("days_since_active"), None),
                "location_tier": _clean_text(features.get("normalized_location_tier_label")),
                "notice_period_days": _safe_int(features.get("notice_period_days", features.get("notice_period")), None),
                "willing_to_relocate": bool(features.get("willing_to_relocate")),
            },
            "calibration": {
                "current_role_aligned": self._current_role_is_directly_aligned(candidate, features),
            },
            "trust": {
                "trust_multiplier": trust.trust_multiplier,
                "soft_penalty_points": trust.soft_penalty_points,
                "hard_flag_count": len(trust.hard_flags),
                "soft_flag_count": len(trust.soft_flags),
            },
            "github": {
                "score": features.get("github_score", features.get("github_activity")),
                "missing_is_neutral": True,
            },
            "top10_eligible": top10_eligible,
        }

    def _evidence_component(
        self,
        *,
        desc_hits: int,
        skill_hits: int,
        max_points: float,
        desc_weight: float,
        skill_weight: float,
        skill_only_cap: float,
        support_bonus: float,
    ) -> float:
        desc_points = (desc_hits * desc_weight) + support_bonus
        if desc_hits > 0:
            skill_points = min(max_points * 0.2, skill_hits * skill_weight)
            return round(min(max_points, desc_points + skill_points), 4)
        return round(min(skill_only_cap, skill_hits * skill_weight), 4)

    def _trust_from_payload(self, payload: Dict[str, Any]) -> TrustAssessment:
        return TrustAssessment(
            hard_excluded=bool(payload.get("hard_excluded", False)),
            hard_flags=list(payload.get("hard_flags", [])),
            soft_flags=list(payload.get("soft_flags", [])),
            trust_multiplier=max(0.65, min(1.0, _safe_float(payload.get("trust_multiplier"), 1.0))),
            soft_penalty_points=max(0.0, _safe_float(payload.get("soft_penalty_points"), 0.0)),
            audit_details={},
        )

    def _response_time_hours(self, candidate: Optional[Dict[str, Any]]) -> Optional[float]:
        if not candidate:
            return None
        signals = candidate.get("redrob_signals") or {}
        value = signals.get("avg_response_time_hours")
        if value in (None, ""):
            return None
        return _safe_float(value, 0.0)

    def _recent_titles(self, candidate: Optional[Dict[str, Any]]) -> List[str]:
        if not candidate:
            return []
        career_history = candidate.get("career_history") or []
        return [_clean_text(role.get("title")) for role in career_history if _clean_text(role.get("title"))]

    def _has_ownership_evidence(self, candidate: Optional[Dict[str, Any]]) -> bool:
        if not candidate:
            return False
        descriptions = " ".join(
            _clean_text(role.get("description"))
            for role in (candidate.get("career_history") or [])
        )
        current_industry = _clean_text((candidate.get("profile") or {}).get("current_industry"))
        return _contains_any(descriptions, self.OWNERSHIP_TERMS) or _contains_any(
            current_industry,
            ("software", "saas", "ai/ml", "fintech", "e-commerce", "marketplace", "hr-tech"),
        )

    def _is_research_only(self, candidate: Optional[Dict[str, Any]], features: Dict[str, Any]) -> bool:
        cached = _safe_int(features.get("research_only_career"), None)
        if cached is not None:
            return cached == 1
        if not candidate:
            return False
        descriptions = " ".join(
            _clean_text(role.get("description"))
            for role in (candidate.get("career_history") or [])
        )
        has_research_signal = _contains_any(descriptions, self.RESEARCH_ONLY_TERMS)
        production_signal = (_safe_int(features.get("production_deployment_evidence"), 0) or 0) > 0
        return has_research_signal and not production_signal

    def _direct_evidence(self, features: Dict[str, Any]) -> Dict[str, int]:
        return {
            "retrieval": _safe_int(features.get("retrieval_career_description_evidence"), 0) or 0,
            "ranking": _safe_int(features.get("ranking_career_description_evidence"), 0) or 0,
            "vector_db": _safe_int(features.get("vector_db_career_description_evidence"), 0) or 0,
            "evaluation": _safe_int(features.get("evaluation_career_description_evidence"), 0) or 0,
            "production": _safe_int(features.get("production_deployment_evidence"), 0) or 0,
        }

    def _current_role_is_directly_aligned(
        self,
        candidate: Optional[Dict[str, Any]],
        features: Optional[Dict[str, Any]] = None,
    ) -> bool:
        if not candidate:
            return False
        role = self._current_role(candidate)
        if not role:
            return False
        text = "\n".join(
            [
                _clean_text(role.get("title")),
                _clean_text(role.get("description")),
            ]
        )
        direct_terms = (
            self.extractor.term_groups.get("retrieval_embeddings", [])
            + self.extractor.term_groups.get("ranking_recommendation", [])
            + self.extractor.term_groups.get("vector_db_hybrid_search", [])
            + self.extractor.term_groups.get("evaluation", [])
        )
        return _contains_any(text, direct_terms)

    def _current_role(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        career_history = candidate.get("career_history") or []
        current_roles = [role for role in career_history if role.get("is_current")]
        if current_roles:
            return current_roles[0]
        if career_history:
            return max(
                career_history,
                key=lambda role: (
                    role.get("start_date") or "",
                    _safe_int(role.get("duration_months"), 0) or 0,
                ),
            )
        return {}

    def _current_industry_is_product(self, candidate: Optional[Dict[str, Any]]) -> bool:
        if not candidate:
            return False
        profile = candidate.get("profile") or {}
        current_industry = _clean_text(profile.get("current_industry"))
        return _contains_any(
            current_industry,
            ("software", "saas", "ai/ml", "fintech", "e-commerce", "marketplace", "hr-tech", "product"),
        )

    def _looks_like_candidate(self, payload: Dict[str, Any]) -> bool:
        return any(key in payload for key in ("profile", "career_history", "redrob_signals", "skills"))
