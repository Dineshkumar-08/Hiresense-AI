"""
Reusable candidate field and text extraction helpers.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def _ensure_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


class FeatureExtractor:
    def __init__(self, jd_profile: Optional[Dict[str, Any]] = None):
        self.jd_profile = jd_profile or {}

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

        redrob_signal_fields = {
            "profile_completeness_score",
            "last_active_date",
            "open_to_work_flag",
            "recruiter_response_rate",
            "notice_period_days",
            "preferred_work_mode",
            "willing_to_relocate",
            "github_activity_score",
            "verified_email",
            "verified_phone",
            "linkedin_connected",
        }
        redrob_signals = {
            key: value for key, value in signals.items() if key in redrob_signal_fields
        }

        extracted = {
            "candidate_id": _clean_text(candidate.get("candidate_id")),
            "current_title": _clean_text(profile.get("current_title")),
            "headline": _clean_text(profile.get("headline")),
            "summary": _clean_text(profile.get("summary")),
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
            "redrob_signals": redrob_signals,
        }

        extracted["candidate_text"] = self.build_candidate_text(extracted)
        return extracted

    def build_candidate_text(self, extracted_candidate: Dict[str, Any]) -> str:
        parts: List[str] = [
            extracted_candidate.get("current_title", ""),
            extracted_candidate.get("headline", ""),
            extracted_candidate.get("summary", ""),
            extracted_candidate.get("location", ""),
            extracted_candidate.get("country", ""),
            extracted_candidate.get("current_industry", ""),
        ]
        parts.extend(extracted_candidate.get("career_titles", []))
        parts.extend(extracted_candidate.get("career_descriptions", []))
        parts.extend(extracted_candidate.get("companies", []))
        parts.extend(extracted_candidate.get("skills", []))
        parts.extend(extracted_candidate.get("certifications", []))
        parts.extend(extracted_candidate.get("education", []))

        signal_fragments = [
            f"{key}: {value}"
            for key, value in extracted_candidate.get("redrob_signals", {}).items()
            if value not in (None, "", [])
        ]
        parts.extend(signal_fragments)

        return "\n".join(part for part in parts if part)

    def extract_scoring_features(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compatibility helper for the existing scoring pipeline.
        """
        profile = candidate.get("profile", {})
        skills_list = _ensure_list(candidate.get("skills"))
        education_list = _ensure_list(candidate.get("education"))
        signals = candidate.get("redrob_signals", {})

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
            "github_activity": signals.get("github_activity_score", -1.0),
            "response_rate": signals.get("recruiter_response_rate", 0.0),
            "notice_period": signals.get("notice_period_days", 90),
            "open_to_work": 1.0 if signals.get("open_to_work_flag", False) else 0.0,
        }
