"""
Reusable candidate field and source-aware feature extraction helpers.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.jd_profile import DEFAULT_EVALUATION_DATE, build_structured_jd_profile

NON_ALNUM_RE = re.compile(r"[^a-z0-9\+]+")
SCALE_METRIC_TERMS = (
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
)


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


def _normalize_text(text: Any) -> str:
    cleaned = _clean_text(text).lower()
    normalized = NON_ALNUM_RE.sub(" ", cleaned)
    return f" {normalized} "


def _compile_terms(terms: Sequence[str]) -> Tuple[str, ...]:
    compiled = {f" {' '.join(_clean_text(term).lower().split())} " for term in terms if _clean_text(term)}
    return tuple(sorted(compiled))


def _count_terms(normalized_text: str, normalized_terms: Sequence[str]) -> int:
    if not normalized_text or normalized_text == " ":
        return 0
    return sum(1 for term in normalized_terms if term in normalized_text)


def _contains_any_normalized(normalized_text: str, normalized_terms: Sequence[str]) -> bool:
    return _count_terms(normalized_text, normalized_terms) > 0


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

    EVIDENCE_FAMILY_GROUPS = {
        "retrieval": ("retrieval_embeddings",),
        "ranking": ("ranking_recommendation",),
        "vector_db": ("vector_db_hybrid_search",),
        "evaluation": ("evaluation",),
        "fine_tuning": ("fine_tuning",),
        "python": ("python_engineering",),
    }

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
        self.compiled_term_groups = {
            name: _compile_terms(terms)
            for name, terms in self.term_groups.items()
        }
        self.compiled_evidence_families = {
            feature_name: self._grouped_terms(*group_names)
            for feature_name, group_names in self.EVIDENCE_FAMILY_GROUPS.items()
        }
        self.compiled_production_terms = self.compiled_term_groups.get("production_scale", ())
        self.compiled_scale_metric_terms = _compile_terms(SCALE_METRIC_TERMS)
        self.compiled_technical_role_blockers = _compile_terms(
            ["director", "vp", "vice president", "head", "manager", "principal architect"]
        )
        self.compiled_technical_role_support = _compile_terms(["python", "built", "deployed", "implemented"])
        self.compiled_product_industry_terms = _compile_terms(
            ["software", "saas", "ai/ml", "fintech", "e-commerce", "marketplace", "hr-tech", "product"]
        )
        self.compiled_research_only_terms = _compile_terms(
            ["published", "publication", "paper", "papers", "icml", "neurips", "emnlp", "acl", "phd", "research lab", "academic"]
        )
        self.compiled_ownership_terms = _compile_terms(
            ["owned", "ownership", "shipped", "launched", "built end-to-end", "built and deployed", "drove", "led", "roadmap", "product", "production"]
        )

    def _grouped_terms(self, *names: str) -> Tuple[str, ...]:
        terms = []
        for name in names:
            terms.extend(self.compiled_term_groups.get(name, ()))
        return tuple(dict.fromkeys(terms))

    def extract(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        profile = candidate.get("profile") or {}
        career_history = _ensure_list(candidate.get("career_history"))
        education_entries = _ensure_list(candidate.get("education"))
        skill_entries = _ensure_list(candidate.get("skills"))
        certification_entries = _ensure_list(candidate.get("certifications"))
        signals = candidate.get("redrob_signals") or {}

        career_history_prepared: List[Dict[str, Any]] = []
        career_titles: List[str] = []
        career_descriptions: List[str] = []
        companies: List[str] = []

        for item in career_history:
            title = _clean_text(item.get("title"))
            description = _clean_text(item.get("description"))
            company = _clean_text(item.get("company"))
            industry = _clean_text(item.get("industry"))
            start_date = _parse_date(item.get("start_date"))
            end_raw = item.get("end_date")
            is_current = _safe_bool(item.get("is_current"), False)
            end_date = self.evaluation_date if is_current and end_raw in (None, "") else _parse_date(end_raw)
            duration_months = _safe_int(item.get("duration_months"), 0) or 0

            normalized_title = _normalize_text(title)
            normalized_description = _normalize_text(description)
            normalized_combined = f"{normalized_title}{normalized_description}"

            prepared_role = {
                "title": title,
                "description": description,
                "company": company,
                "industry": industry,
                "duration_months": duration_months,
                "start_date": item.get("start_date"),
                "end_date": item.get("end_date"),
                "is_current": is_current,
                "parsed_start_date": start_date,
                "parsed_end_date": end_date,
                "normalized_title": normalized_title,
                "normalized_description": normalized_description,
                "normalized_combined": normalized_combined,
            }
            career_history_prepared.append(prepared_role)

            if title:
                career_titles.append(title)
            if description:
                career_descriptions.append(description)
            if company:
                companies.append(company)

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
        normalized_source_texts = {
            key: _normalize_text(value)
            for key, value in source_texts.items()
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
            "normalized_source_texts": normalized_source_texts,
            "redrob_signals": redrob_signals,
            "career_history_prepared": career_history_prepared,
        }
        extracted["derived_features"] = self._derive_features(
            candidate=candidate,
            extracted=extracted,
            career_history=career_history_prepared,
            skill_entries=skill_entries,
            education_entries=education_entries,
            signals=redrob_signals,
        )
        return extracted

    def _derive_features(
        self,
        candidate: Dict[str, Any],
        extracted: Dict[str, Any],
        career_history: Sequence[Dict[str, Any]],
        skill_entries: Sequence[Dict[str, Any]],
        education_entries: Sequence[Dict[str, Any]],
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        source_texts = extracted["source_texts"]
        normalized_source_texts = extracted["normalized_source_texts"]
        location = extracted.get("location", "")
        country = extracted.get("country", "")

        career_history_sorted = sorted(
            career_history,
            key=lambda item: (
                item.get("parsed_start_date") or date.min,
                item.get("duration_months", 0),
            ),
        )
        total_career_months = sum(item.get("duration_months", 0) for item in career_history_sorted)
        ml_months = 0
        product_months = 0
        consulting_months = 0
        cv_months = 0
        ml_role_scores: List[int] = []

        production_evidence = 0
        scale_metrics_evidence = 0
        ownership_evidence_present = False
        research_only_signal = False

        for role in career_history_sorted:
            months = role.get("duration_months", 0)
            normalized_title = role.get("normalized_title", "")
            normalized_description = role.get("normalized_description", "")
            normalized_combined = role.get("normalized_combined", "")
            company = role.get("company", "")
            industry = role.get("industry", "")

            role_signal = self._role_ml_signal(normalized_title, normalized_combined)
            ml_role_scores.append(role_signal)

            if role_signal > 0:
                ml_months += months
            if self._is_product_company(company, industry):
                product_months += months
            if self._is_consulting_company(company, industry):
                consulting_months += months
            if self._is_cv_speech_robotics_dominant(normalized_combined):
                cv_months += months

            production_evidence += _count_terms(normalized_description, self.compiled_production_terms)
            scale_metrics_evidence += self._scale_metrics_hits(normalized_description)
            ownership_evidence_present = ownership_evidence_present or _contains_any_normalized(
                normalized_description, self.compiled_ownership_terms
            )
            research_only_signal = research_only_signal or _contains_any_normalized(
                normalized_description, self.compiled_research_only_terms
            )

        recent_role = career_history_sorted[-1] if career_history_sorted else {}
        recent_title = recent_role.get("title") or extracted.get("profile_title", "")
        recent_description = recent_role.get("description", "")
        recent_normalized_title = recent_role.get("normalized_title", "")
        recent_normalized_description = recent_role.get("normalized_description", "")
        recent_normalized_combined = recent_role.get("normalized_combined", "")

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

        evidence_features = self._evidence_features(
            normalized_source_texts=normalized_source_texts,
            production_evidence=production_evidence,
            scale_metrics_evidence=scale_metrics_evidence,
        )
        trajectory_score, trajectory_label = self._career_trajectory(ml_role_scores)
        recent_ai_pivot = self._recent_ai_pivot(career_history_sorted, ml_role_scores)

        technical_months = max(ml_months + cv_months, 0)
        cv_dominance_ratio = (cv_months / technical_months) if technical_months else 0.0
        skill_names_lower = {skill.lower() for skill in extracted.get("skills", [])}
        jd_required = {skill.lower() for skill in self.jd_profile.get("required_skills", [])}
        jd_preferred = {skill.lower() for skill in self.jd_profile.get("preferred_skills", [])}
        assessment_scores = signals.get("skill_assessment_scores", {})
        matching_scores = [
            score
            for skill_name, score in assessment_scores.items()
            if skill_name.lower() in jd_required or skill_name.lower() in jd_preferred
        ]

        highest_tier = 4
        for edu in education_entries:
            tier_str = edu.get("tier", "unknown")
            if tier_str == "tier_1":
                highest_tier = min(highest_tier, 1)
            elif tier_str == "tier_2":
                highest_tier = min(highest_tier, 2)
            elif tier_str == "tier_3":
                highest_tier = min(highest_tier, 3)

        required_overlap = skill_names_lower.intersection(jd_required)
        preferred_overlap = skill_names_lower.intersection(jd_preferred)
        profile = candidate.get("profile", {})
        candidate_years = profile.get("years_of_experience", 0.0) or 0.0
        target_min = self.jd_profile.get("min_experience_years", 0)
        target_max = self.jd_profile.get("max_experience_years", 50)
        retrieval_desc_present = evidence_features["retrieval_career_description_present"] == 1
        ranking_desc_present = evidence_features["ranking_career_description_present"] == 1
        vector_desc_present = evidence_features["vector_db_career_description_present"] == 1
        current_role_direct_alignment = (
            retrieval_desc_present or ranking_desc_present or vector_desc_present
        ) and self._current_role_direct_alignment(recent_normalized_combined)

        derived = {
            **evidence_features,
            "total_career_months": total_career_months,
            "applied_ml_career_ratio": (ml_months / total_career_months) if total_career_months else 0.0,
            "product_company_ratio": (product_months / total_career_months) if total_career_months else 0.0,
            "consulting_company_ratio": (consulting_months / total_career_months) if total_career_months else 0.0,
            "current_hands_on_technical_role": 1 if self._is_hands_on_technical_role(recent_normalized_title, recent_normalized_description) else 0,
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
            "avg_response_time_hours": _safe_float(signals.get("avg_response_time_hours"), None),
            "interview_completion": _safe_float(signals.get("interview_completion_rate"), None),
            "offer_acceptance": _safe_float(signals.get("offer_acceptance_rate"), None),
            "profile_completeness": _safe_float(signals.get("profile_completeness_score"), None),
            "verification_count": verification_count,
            "github_score": self._github_score(signals.get("github_activity_score")),
            "career_ai_evidence_total": sum(
                evidence_features[key]
                for key in (
                    "retrieval_career_description_evidence",
                    "ranking_career_description_evidence",
                    "vector_db_career_description_evidence",
                    "evaluation_career_description_evidence",
                    "fine_tuning_career_description_evidence",
                    "python_career_description_evidence",
                )
            ),
            "skill_ai_evidence_total": sum(
                evidence_features[key]
                for key in (
                    "retrieval_skills_evidence",
                    "ranking_skills_evidence",
                    "vector_db_skills_evidence",
                    "evaluation_skills_evidence",
                    "fine_tuning_skills_evidence",
                    "python_skills_evidence",
                )
            ),
            "ownership_evidence_present": 1 if ownership_evidence_present else 0,
            "research_only_career": 1 if (research_only_signal and production_evidence == 0) else 0,
            "current_role_direct_alignment": 1 if current_role_direct_alignment else 0,
            "recent_titles": list(extracted.get("career_titles", [])),
            "recent_role_title": recent_title,
            "recent_role_description": recent_description,
            "required_skills_match_ratio": len(required_overlap) / len(jd_required) if jd_required else 1.0,
            "preferred_skills_match_ratio": len(preferred_overlap) / len(jd_preferred) if jd_preferred else 1.0,
            "avg_relevant_assessment_score": sum(matching_scores) / len(matching_scores) if matching_scores else 0.0,
            "education_tier": highest_tier,
            "exp_years": candidate_years,
            "exp_deficit": max(0.0, target_min - candidate_years),
            "exp_surplus": max(0.0, candidate_years - target_max),
        }
        return derived

    def _evidence_features(
        self,
        *,
        normalized_source_texts: Dict[str, str],
        production_evidence: int,
        scale_metrics_evidence: int,
    ) -> Dict[str, Any]:
        desc_text = normalized_source_texts["career_descriptions"]
        skill_text = normalized_source_texts["skills_list"]

        features: Dict[str, Any] = {}
        for feature_name, normalized_terms in self.compiled_evidence_families.items():
            desc_hits = _count_terms(desc_text, normalized_terms)
            skill_hits = _count_terms(skill_text, normalized_terms)
            features[f"{feature_name}_career_description_evidence"] = desc_hits
            features[f"{feature_name}_skills_evidence"] = skill_hits
            features[f"{feature_name}_career_description_present"] = 1 if desc_hits else 0
            features[f"{feature_name}_skills_present"] = 1 if skill_hits else 0

        features["production_deployment_evidence"] = production_evidence
        features["scale_metrics_evidence"] = scale_metrics_evidence
        return features

    def _role_ml_signal(self, normalized_title: str, normalized_combined: str) -> int:
        strong_ai_titles = self.compiled_term_groups.get("strong_ai_titles", ())
        adjacent_titles = self.compiled_term_groups.get("adjacent_technical_titles", ())
        nontechnical_titles = self.compiled_term_groups.get("nontechnical_titles", ())
        ml_terms = (
            self.compiled_term_groups.get("retrieval_embeddings", ())
            + self.compiled_term_groups.get("ranking_recommendation", ())
            + self.compiled_term_groups.get("fine_tuning", ())
        )
        if _contains_any_normalized(normalized_title, strong_ai_titles):
            return 3
        if _contains_any_normalized(normalized_combined, ml_terms):
            return 2
        if _contains_any_normalized(normalized_title, adjacent_titles):
            return 1
        if _contains_any_normalized(normalized_title, nontechnical_titles):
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

    def _recent_ai_pivot(self, career_history: Sequence[Dict[str, Any]], ml_role_scores: Sequence[int]) -> bool:
        if not career_history:
            return False
        recent_role = career_history[-1]
        recent_months = recent_role.get("duration_months", 0)
        recent_ml = bool(ml_role_scores and ml_role_scores[-1] > 0)
        prior_ml = any(score > 0 for score in ml_role_scores[:-1])
        return recent_ml and not prior_ml and 0 < recent_months <= 12

    def _scale_metrics_hits(self, normalized_text: str) -> int:
        return _count_terms(normalized_text, self.compiled_scale_metric_terms)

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
        return _contains_any_normalized(
            _normalize_text(f"{company} {industry}"),
            self.compiled_term_groups.get("product_startup_experience", ()),
        )

    def _is_consulting_company(self, company: str, industry: str) -> bool:
        company_norm = company.lower()
        industry_norm = industry.lower()
        consulting_terms = self.term_groups.get("consulting_companies", [])
        return company_norm in consulting_terms or industry_norm in {"consulting", "it services"}

    def _is_hands_on_technical_role(self, normalized_title: str, normalized_description: str) -> bool:
        technical_titles = (
            self.compiled_term_groups.get("strong_ai_titles", ())
            + self.compiled_term_groups.get("adjacent_technical_titles", ())
        )
        if _contains_any_normalized(normalized_title, self.compiled_technical_role_blockers) and not _contains_any_normalized(
            normalized_description, self.compiled_technical_role_support
        ):
            return False
        return _contains_any_normalized(normalized_title, technical_titles) or _contains_any_normalized(
            normalized_description, self.compiled_technical_role_support
        )

    def _is_cv_speech_robotics_dominant(self, normalized_text: str) -> bool:
        cv_terms = self.compiled_term_groups.get("cv_speech_robotics_only", ())
        ir_terms = (
            self.compiled_term_groups.get("retrieval_embeddings", ())
            + self.compiled_term_groups.get("ranking_recommendation", ())
        )
        return _contains_any_normalized(normalized_text, cv_terms) and not _contains_any_normalized(normalized_text, ir_terms)

    def _current_role_direct_alignment(self, normalized_text: str) -> bool:
        direct_terms = (
            self.compiled_term_groups.get("retrieval_embeddings", ())
            + self.compiled_term_groups.get("ranking_recommendation", ())
            + self.compiled_term_groups.get("vector_db_hybrid_search", ())
            + self.compiled_term_groups.get("evaluation", ())
        )
        return _contains_any_normalized(normalized_text, direct_terms)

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
        return self.extract_scoring_features_from_extracted(extracted, candidate)

    def extract_scoring_features_from_extracted(
        self,
        extracted: Dict[str, Any],
        candidate: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        derived = dict(extracted.get("derived_features", {}))
        return {
            "candidate_id": extracted.get("candidate_id") or "UNKNOWN",
            "profile_completeness": extracted.get("redrob_signals", {}).get("profile_completeness_score", 0.0),
            "github_activity": self._github_score(extracted.get("redrob_signals", {}).get("github_activity_score")),
            "response_rate": extracted.get("redrob_signals", {}).get("recruiter_response_rate", 0.0),
            "notice_period": extracted.get("redrob_signals", {}).get("notice_period_days", 90),
            "open_to_work": 1.0 if extracted.get("redrob_signals", {}).get("open_to_work_flag", False) else 0.0,
            **derived,
        }
