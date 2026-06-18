"""
Reusable candidate field and source-aware feature extraction helpers.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.jd_profile import DEFAULT_EVALUATION_DATE, build_structured_jd_profile


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def _ensure_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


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
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    return default


def _parse_date(value: Any) -> Optional[date]:
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _normalize_text(text: str) -> str:
    cleaned = _clean_text(text).lower()
    normalized = re.sub(r"[^a-z0-9\+]+", " ", cleaned)
    return f" {normalized} "


def _contains_term(text: str, terms: Sequence[str]) -> int:
    normalized_text = _normalize_text(text)
    return sum(1 for term in terms if f" {term.lower()} " in normalized_text)


def _contains_any(text: str, terms: Sequence[str]) -> bool:
    return _contains_term(text, terms) > 0


class FeatureExtractor:
    SOURCE_FIELDS = (
        "profile_title",
        "headline",
        "summary",
        "skills_list",
        "career_titles",
        "career_descriptions",
        "certifications",
        "education",
    )

    def __init__(
        self,
        jd_profile: Optional[Dict[str, Any]] = None,
        evaluation_date: Optional[str] = None,
    ):
        self.jd_profile = jd_profile or build_structured_jd_profile()
        self.evaluation_date = _parse_date(
            evaluation_date or self.jd_profile.get("evaluation_date") or DEFAULT_EVALUATION_DATE
        ) or date.fromisoformat(DEFAULT_EVALUATION_DATE)
        self.term_groups = self.jd_profile.get("term_groups", {})
        self.location_tiers = self.jd_profile.get("location_tiers", {})

    def extract(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        profile = candidate.get("profile") or {}
        career_history = _ensure_list(candidate.get("career_history"))
        education_entries = _ensure_list(candidate.get("education"))
        skill_entries = _ensure_list(candidate.get("skills"))
        certification_entries = _ensure_list(candidate.get("certifications"))
        signals = candidate.get("redrob_signals") or {}

        career_titles = [
            _clean_text(item.get("title"))
            for item in career_history
            if _clean_text(item.get("title"))
        ]
        career_descriptions = [
            _clean_text(item.get("description"))
            for item in career_history
            if _clean_text(item.get("description"))
        ]
        companies = [
            _clean_text(item.get("company"))
            for item in career_history
            if _clean_text(item.get("company"))
        ]
        skills = [
            _clean_text(item.get("name"))
            for item in skill_entries
            if _clean_text(item.get("name"))
        ]
        certifications = [
            " | ".join(
                part
                for part in [
                    _clean_text(item.get("name")),
                    _clean_text(item.get("issuer")),
                    _clean_text(item.get("year")),
                ]
                if part
            )
            for item in certification_entries
            if any(item.get(key) for key in ("name", "issuer", "year"))
        ]
        education = [
            " | ".join(
                part
                for part in [
                    _clean_text(item.get("institution")),
                    _clean_text(item.get("degree")),
                    _clean_text(item.get("field_of_study")),
                ]
                if part
            )
            for item in education_entries
            if any(item.get(key) for key in ("institution", "degree", "field_of_study"))
        ]

        source_texts = {
            "profile_title": _clean_text(profile.get("current_title")),
            "headline": _clean_text(profile.get("headline")),
            "summary": _clean_text(profile.get("summary")),
            "skills_list": "\n".join(skills),
            "career_titles": "\n".join(career_titles),
            "career_descriptions": "\n".join(career_descriptions),
            "certifications": "\n".join(certifications),
            "education": "\n".join(education),
        }

        redrob_signal_fields = {
            "profile_completeness_score",
            "signup_date",
            "last_active_date",
            "open_to_work_flag",
            "profile_views_received_30d",
            "applications_submitted_30d",
            "recruiter_response_rate",
            "avg_response_time_hours",
            "skill_assessment_scores",
            "connection_count",
            "endorsements_received",
            "notice_period_days",
            "expected_salary_range_inr_lpa",
            "preferred_work_mode",
            "willing_to_relocate",
            "github_activity_score",
            "search_appearance_30d",
            "saved_by_recruiters_30d",
            "interview_completion_rate",
            "offer_acceptance_rate",
            "verified_email",
            "verified_phone",
            "linkedin_connected",
        }
        redrob_signals = {
            key: value for key, value in signals.items() if key in redrob_signal_fields
        }

        extracted = {
            "candidate_id": _clean_text(candidate.get("candidate_id")),
            "profile_title": source_texts["profile_title"],
            "current_title": source_texts["profile_title"],
            "headline": source_texts["headline"],
            "summary": source_texts["summary"],
            "location": _clean_text(profile.get("location")),
            "country": _clean_text(profile.get("country")),
            "total_experience": profile.get("years_of_experience"),
            "current_industry": _clean_text(profile.get("current_industry")),
            "career_titles": career_titles,
            "career_descriptions": career_descriptions,
            "companies": companies,
            "skills": skills,
            "certifications": certifications,
            "education": education,
            "source_texts": source_texts,
            "redrob_signals": redrob_signals,
        }
        extracted["derived_features"] = self._derive_features(
            candidate=candidate,
            extracted=extracted,
            career_history=career_history,
            skill_entries=skill_entries,
            signals=redrob_signals,
        )
        return extracted

    def _derive_features(
        self,
        candidate: Dict[str, Any],
        extracted: Dict[str, Any],
        career_history: Sequence[Dict[str, Any]],
        skill_entries: Sequence[Dict[str, Any]],
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        source_texts = extracted["source_texts"]
        location = extracted.get("location", "")
        country = extracted.get("country", "")

        career_history_sorted = sorted(
            career_history,
            key=lambda item: (
                _parse_date(item.get("start_date")) or date.min,
                _safe_int(item.get("duration_months"), 0) or 0,
            ),
        )
        total_career_months = sum(_safe_int(item.get("duration_months"), 0) or 0 for item in career_history_sorted)
        ml_months = 0
        product_months = 0
        consulting_months = 0
        cv_months = 0
        ml_role_scores: List[int] = []

        for role in career_history_sorted:
            months = _safe_int(role.get("duration_months"), 0) or 0
            title = _clean_text(role.get("title"))
            description = _clean_text(role.get("description"))
            company = _clean_text(role.get("company"))
            industry = _clean_text(role.get("industry"))
            role_signal = self._role_ml_signal(title, description)
            ml_role_scores.append(role_signal)

            if role_signal > 0:
                ml_months += months
            if self._is_product_company(company, industry):
                product_months += months
            if self._is_consulting_company(company, industry):
                consulting_months += months
            if self._is_cv_speech_robotics_dominant(title, description):
                cv_months += months

        recent_role = career_history_sorted[-1] if career_history_sorted else {}
        recent_title = _clean_text(recent_role.get("title")) or extracted.get("profile_title", "")
        recent_description = _clean_text(recent_role.get("description"))

        location_tier_key, location_tier = self._normalize_location_tier(
            location=location,
            country=country,
            willing_to_relocate=_safe_bool(signals.get("willing_to_relocate"), False),
        )

        days_since_active = self._days_since(signals.get("last_active_date"))
        verification_count = sum(
            1
            for key in ("verified_email", "verified_phone", "linkedin_connected")
            if _safe_bool(signals.get(key), False)
        )

        evidence_features = self._evidence_features(source_texts, career_history_sorted, skill_entries)
        trajectory_score, trajectory_label = self._career_trajectory(ml_role_scores)
        recent_ai_pivot = self._recent_ai_pivot(career_history_sorted)

        technical_months = max(ml_months + cv_months, 0)
        cv_dominance_ratio = (cv_months / technical_months) if technical_months else 0.0

        derived = {
            **evidence_features,
            "total_career_months": total_career_months,
            "applied_ml_career_ratio": (ml_months / total_career_months) if total_career_months else 0.0,
            "product_company_ratio": (product_months / total_career_months) if total_career_months else 0.0,
            "consulting_company_ratio": (consulting_months / total_career_months) if total_career_months else 0.0,
            "current_hands_on_technical_role": 1 if self._is_hands_on_technical_role(recent_title, recent_description) else 0,
            "career_trajectory_score": trajectory_score,
            "career_trajectory_label": trajectory_label,
            "cv_speech_robotics_dominance": cv_dominance_ratio,
            "recent_ai_pivot_under_12_months": 1 if recent_ai_pivot else 0,
            "normalized_location_tier": location_tier,
            "normalized_location_tier_label": location_tier_key,
            "notice_period_days": _safe_int(signals.get("notice_period_days"), None),
            "willing_to_relocate": _safe_bool(signals.get("willing_to_relocate"), False),
            "days_since_active": days_since_active,
            "open_to_work_status": _safe_bool(signals.get("open_to_work_flag"), False),
            "response_rate": _safe_float(signals.get("recruiter_response_rate"), None),
            "interview_completion": _safe_float(signals.get("interview_completion_rate"), None),
            "offer_acceptance": _safe_float(signals.get("offer_acceptance_rate"), None),
            "profile_completeness": _safe_float(signals.get("profile_completeness_score"), None),
            "verification_count": verification_count,
            "github_score": self._github_score(signals.get("github_activity_score")),
        }
        return derived

    def _evidence_features(
        self,
        source_texts: Dict[str, str],
        career_history: Sequence[Dict[str, Any]],
        skill_entries: Sequence[Dict[str, Any]],
    ) -> Dict[str, Any]:
        desc_text = source_texts["career_descriptions"]
        skill_text = source_texts["skills_list"]
        production_terms = self.term_groups.get("production_scale", [])

        def grouped_terms(*names: str) -> List[str]:
            terms: List[str] = []
            for name in names:
                terms.extend(self.term_groups.get(name, []))
            return terms

        families = {
            "retrieval": grouped_terms("retrieval_embeddings"),
            "ranking": grouped_terms("ranking_recommendation"),
            "vector_db": grouped_terms("vector_db_hybrid_search"),
            "evaluation": grouped_terms("evaluation"),
            "fine_tuning": grouped_terms("fine_tuning"),
            "python": grouped_terms("python_engineering"),
        }
        features: Dict[str, Any] = {}
        for feature_name, terms in families.items():
            desc_hits = _contains_term(desc_text, terms)
            skill_hits = _contains_term(skill_text, terms)
            features[f"{feature_name}_career_description_evidence"] = desc_hits
            features[f"{feature_name}_skills_evidence"] = skill_hits
            features[f"{feature_name}_career_description_present"] = 1 if desc_hits else 0
            features[f"{feature_name}_skills_present"] = 1 if skill_hits else 0

        production_evidence = 0
        scale_metrics_evidence = 0
        for role in career_history:
            description = _clean_text(role.get("description"))
            production_evidence += _contains_term(description, production_terms)
            scale_metrics_evidence += self._scale_metrics_hits(description)

        features["production_deployment_evidence"] = production_evidence
        features["scale_metrics_evidence"] = scale_metrics_evidence
        return features

    def _role_ml_signal(self, title: str, description: str) -> int:
        combined = f"{title}\n{description}"
        strong_ai_titles = self.term_groups.get("strong_ai_titles", [])
        adjacent_titles = self.term_groups.get("adjacent_technical_titles", [])
        nontechnical_titles = self.term_groups.get("nontechnical_titles", [])
        ml_terms = (
            self.term_groups.get("retrieval_embeddings", [])
            + self.term_groups.get("ranking_recommendation", [])
            + self.term_groups.get("fine_tuning", [])
        )
        if _contains_any(title, strong_ai_titles):
            return 3
        if _contains_any(combined, ml_terms):
            return 2
        if _contains_any(title, adjacent_titles):
            return 1
        if _contains_any(title, nontechnical_titles):
            return -1
        return 0

    def _career_trajectory(self, ml_role_scores: Sequence[int]) -> Tuple[int, str]:
        if len(ml_role_scores) < 2:
            if ml_role_scores and ml_role_scores[-1] > 0:
                return 0, "stable_ml"
            return 0, "unknown"
        early = ml_role_scores[0]
        recent = ml_role_scores[-1]
        diff = recent - early
        if diff >= 1:
            return 1, "toward_ml"
        if diff <= -1:
            return -1, "away_from_ml"
        return 0, "stable"

    def _recent_ai_pivot(self, career_history: Sequence[Dict[str, Any]]) -> bool:
        if not career_history:
            return False
        recent_role = career_history[-1]
        recent_months = _safe_int(recent_role.get("duration_months"), 0) or 0
        recent_ml = self._role_ml_signal(
            _clean_text(recent_role.get("title")),
            _clean_text(recent_role.get("description")),
        ) > 0
        prior_ml = any(
            self._role_ml_signal(_clean_text(role.get("title")), _clean_text(role.get("description"))) > 0
            for role in career_history[:-1]
        )
        return recent_ml and not prior_ml and 0 < recent_months <= 12

    def _scale_metrics_hits(self, text: str) -> int:
        terms = [
            "10m",
            "1m",
            "100k",
            "millions",
            "latency",
            "throughput",
            "ctr",
            "engagement metrics",
            "queries",
            "requests",
            "users",
            "documents",
            "candidates",
        ]
        return _contains_term(text, terms)

    def _is_product_company(self, company: str, industry: str) -> bool:
        industry_norm = industry.lower()
        if self._is_consulting_company(company, industry):
            return False
        product_industries = {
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
        if industry_norm in product_industries:
            return True
        text = f"{company} {industry}"
        return _contains_any(text, self.term_groups.get("product_startup_experience", []))

    def _is_consulting_company(self, company: str, industry: str) -> bool:
        company_norm = company.lower()
        industry_norm = industry.lower()
        consulting_terms = self.term_groups.get("consulting_companies", [])
        return company_norm in consulting_terms or industry_norm in {"consulting", "it services"}

    def _is_hands_on_technical_role(self, title: str, description: str) -> bool:
        technical_titles = (
            self.term_groups.get("strong_ai_titles", [])
            + self.term_groups.get("adjacent_technical_titles", [])
        )
        blocking_terms = ["director", "vp", "vice president", "head", "manager", "principal architect"]
        if _contains_any(title, blocking_terms) and not _contains_any(description, ["python", "built", "deployed", "implemented"]):
            return False
        return _contains_any(title, technical_titles) or _contains_any(description, ["python", "deployed", "built", "implemented"])

    def _is_cv_speech_robotics_dominant(self, title: str, description: str) -> bool:
        text = f"{title}\n{description}"
        cv_terms = self.term_groups.get("cv_speech_robotics_only", [])
        ir_terms = self.term_groups.get("retrieval_embeddings", []) + self.term_groups.get("ranking_recommendation", [])
        return _contains_any(text, cv_terms) and not _contains_any(text, ir_terms)

    def _normalize_location_tier(self, location: str, country: str, willing_to_relocate: bool) -> Tuple[str, int]:
        location_norm = location.lower()
        country_norm = country.lower()
        if country_norm == "india":
            if any(city in location_norm for city in self.location_tiers["pune_noida"]["cities"]):
                return "pune_noida", self.location_tiers["pune_noida"]["tier"]
            if any(city in location_norm for city in self.location_tiers["preferred_india"]["cities"]):
                return "preferred_india", self.location_tiers["preferred_india"]["tier"]
            return "other_india", self.location_tiers["other_india"]["tier"]
        if willing_to_relocate:
            return "outside_india_relocatable", self.location_tiers["outside_india_relocatable"]["tier"]
        return "outside_india", self.location_tiers["outside_india"]["tier"]

    def _days_since(self, last_active_date: Any) -> Optional[int]:
        active_date = _parse_date(last_active_date)
        if active_date is None:
            return None
        return max((self.evaluation_date - active_date).days, 0)

    def _github_score(self, value: Any) -> Optional[float]:
        if value is None:
            return None
        score = _safe_float(value, None)
        if score is None:
            return None
        if score == -1:
            return -1.0
        return score

    def build_candidate_text(self, extracted_candidate: Dict[str, Any]) -> str:
        """
        Backward-compatible helper restricted to source buckets instead of raw field concatenation.
        """
        source_texts = extracted_candidate.get("source_texts", {})
        ordered_parts = [source_texts.get(field, "") for field in self.SOURCE_FIELDS]
        return "\n".join(part for part in ordered_parts if part)

    def extract_scoring_features(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compatibility helper for the existing scoring pipeline.
        """
        extracted = self.extract(candidate)
        profile = candidate.get("profile", {})
        skills_list = _ensure_list(candidate.get("skills"))
        education_list = _ensure_list(candidate.get("education"))
        signals = candidate.get("redrob_signals", {})
        derived = extracted["derived_features"]

        candidate_years = profile.get("years_of_experience", 0.0) or 0.0
        target_min = self.jd_profile.get("min_experience_years", 0)
        target_max = self.jd_profile.get("max_experience_years", 50)

        candidate_skill_names = {
            _clean_text(skill.get("name")).lower()
            for skill in skills_list
            if _clean_text(skill.get("name"))
        }
        jd_required = {skill.lower() for skill in self.jd_profile.get("required_skills", [])}
        jd_preferred = {skill.lower() for skill in self.jd_profile.get("preferred_skills", [])}

        required_overlap = candidate_skill_names.intersection(jd_required)
        preferred_overlap = candidate_skill_names.intersection(jd_preferred)

        assessment_scores = signals.get("skill_assessment_scores", {})
        matching_scores = [
            score
            for skill_name, score in assessment_scores.items()
            if skill_name.lower() in jd_required or skill_name.lower() in jd_preferred
        ]

        highest_tier = 4
        for edu in education_list:
            tier_str = edu.get("tier", "unknown")
            if tier_str == "tier_1":
                highest_tier = min(highest_tier, 1)
            elif tier_str == "tier_2":
                highest_tier = min(highest_tier, 2)
            elif tier_str == "tier_3":
                highest_tier = min(highest_tier, 3)

        return {
            "exp_years": candidate_years,
            "exp_deficit": max(0.0, target_min - candidate_years),
            "exp_surplus": max(0.0, candidate_years - target_max),
            "required_skills_match_ratio": (
                len(required_overlap) / len(jd_required) if jd_required else 1.0
            ),
            "preferred_skills_match_ratio": (
                len(preferred_overlap) / len(jd_preferred) if jd_preferred else 1.0
            ),
            "avg_relevant_assessment_score": (
                sum(matching_scores) / len(matching_scores) if matching_scores else 0.0
            ),
            "education_tier": highest_tier,
            "profile_completeness": signals.get("profile_completeness_score", 0.0),
            "github_activity": self._github_score(signals.get("github_activity_score")),
            "response_rate": signals.get("recruiter_response_rate", 0.0),
            "notice_period": signals.get("notice_period_days", 90),
            "open_to_work": 1.0 if signals.get("open_to_work_flag", False) else 0.0,
            **derived,
        }
