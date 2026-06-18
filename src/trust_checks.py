"""
Deterministic trust and consistency checks for candidate profiles.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE

logger = logging.getLogger(__name__)


@dataclass
class TrustAssessment:
    hard_excluded: bool
    hard_flags: List[str]
    soft_flags: List[str]
    trust_multiplier: float
    soft_penalty_points: float
    audit_details: Dict[str, Any] = field(default_factory=dict)


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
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


def _parse_iso_date(value: Any) -> Tuple[Optional[date], Optional[str]]:
    if value in (None, ""):
        return None, "missing"
    if not isinstance(value, str):
        return None, "not_a_string"
    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, "invalid_format"


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def _normalize_text(value: Any) -> str:
    return _clean_text(value).lower()


def _contains_any(text: str, terms: Iterable[str]) -> bool:
    normalized = _normalize_text(text)
    return any(term.lower() in normalized for term in terms)


class TrustChecker:
    ALLOWED_CONCURRENT_TERMS = (
        "advisor",
        "advisory",
        "consultant",
        "consulting",
        "contract",
        "contractor",
        "fractional",
        "freelance",
        "founder",
        "co-founder",
        "independent",
        "part-time",
    )
    SENIORITY_TERMS = ("senior", "lead", "principal", "head", "director")
    PRODUCT_OWNERSHIP_TERMS = (
        "owned",
        "owner",
        "ownership",
        "shipped",
        "launched",
        "product",
        "roadmap",
        "relevance",
        "ranking",
        "retrieval",
        "search",
    )

    def __init__(self, evaluation_date: str = DEFAULT_EVALUATION_DATE):
        self.evaluation_date = date.fromisoformat(evaluation_date)
        self.extractor = FeatureExtractor(evaluation_date=evaluation_date)
        self.term_groups = self.extractor.term_groups

    def assess(self, candidate: Dict[str, Any]) -> TrustAssessment:
        extracted = self.extractor.extract(candidate)
        derived = extracted.get("derived_features", {})
        profile = candidate.get("profile") or {}
        signals = candidate.get("redrob_signals") or {}
        career_history = candidate.get("career_history") or []
        skills = candidate.get("skills") or []

        hard_flags: List[str] = []
        soft_flags: List[str] = []
        flag_explanations: Dict[str, str] = {}
        multiplier_adjustments: List[Dict[str, Any]] = []
        soft_penalty_points = 0.0

        def add_flag(
            *,
            hard: bool,
            code: str,
            explanation: str,
            penalty_points: float = 0.0,
            multiplier_delta: float = 0.0,
        ) -> None:
            nonlocal soft_penalty_points
            formatted = f"{code}: {explanation}"
            flag_explanations[code] = explanation
            if hard:
                hard_flags.append(formatted)
            else:
                soft_flags.append(formatted)
                soft_penalty_points += penalty_points
                if multiplier_delta:
                    multiplier_adjustments.append(
                        {
                            "code": code,
                            "delta": multiplier_delta,
                            "reason": explanation,
                        }
                    )

        verification_count = int(derived.get("verification_count") or 0)
        base_multiplier = {
            3: 1.00,
            2: 0.95,
            1: 0.90,
        }.get(verification_count, 0.80)

        skills_summary = self._evaluate_skills(skills)
        dates_summary = self._evaluate_dates(career_history)
        overlap_summary = self._evaluate_overlaps(dates_summary["intervals"])
        experience_summary = self._evaluate_experience(profile, dates_summary["intervals"])
        nontechnical_summary = self._evaluate_keyword_stuffing(candidate, extracted)
        seniority_summary = self._evaluate_implausible_seniority(profile, career_history, experience_summary)

        if skills_summary["expert_zero_duration_count"] >= 3:
            add_flag(
                hard=True,
                code="EXPERT_ZERO_DURATION_HARD",
                explanation=(
                    f"{skills_summary['expert_zero_duration_count']} skills are marked expert "
                    "with 0 months of duration"
                ),
            )
        elif skills_summary["expert_zero_duration_count"] >= 1:
            add_flag(
                hard=False,
                code="EXPERT_ZERO_DURATION_SOFT",
                explanation=(
                    f"{skills_summary['expert_zero_duration_count']} skills are marked expert "
                    "with 0 months of duration"
                ),
                penalty_points=12.0,
            )

        for issue in dates_summary["hard_issues"]:
            add_flag(hard=True, code=issue["code"], explanation=issue["explanation"])

        if overlap_summary["severe_overlap_months"] >= 12:
            add_flag(
                hard=True,
                code="SEVERE_OVERLAPPING_EMPLOYMENT",
                explanation=(
                    f"Detected {overlap_summary['severe_overlap_months']:.1f} months of unexplained "
                    "full-time overlap across career entries"
                ),
            )
        elif overlap_summary["moderate_overlap_months"] >= 4:
            add_flag(
                hard=False,
                code="MODERATE_OVERLAPPING_EMPLOYMENT",
                explanation=(
                    f"Detected {overlap_summary['moderate_overlap_months']:.1f} months of unexplained "
                    "overlap across career entries"
                ),
                penalty_points=8.0,
            )

        if experience_summary["mismatch_months"] >= 54:
            add_flag(
                hard=True,
                code="SEVERE_EXPERIENCE_MISMATCH",
                explanation=(
                    f"Claimed experience differs from career timeline by "
                    f"{experience_summary['mismatch_months']:.1f} months"
                ),
            )
        elif experience_summary["mismatch_months"] >= 24:
            add_flag(
                hard=False,
                code="MODERATE_EXPERIENCE_MISMATCH",
                explanation=(
                    f"Claimed experience differs from career timeline by "
                    f"{experience_summary['mismatch_months']:.1f} months"
                ),
                penalty_points=7.0,
            )

        if nontechnical_summary["hard_exclude"]:
            add_flag(
                hard=True,
                code="KEYWORD_STUFFED_NONTECHNICAL_PROFILE",
                explanation=nontechnical_summary["explanation"],
            )

        if seniority_summary["hard"]:
            add_flag(
                hard=True,
                code="IMPLAUSIBLE_SENIORITY_HARD",
                explanation=seniority_summary["explanation"],
            )
        elif seniority_summary["soft"]:
            add_flag(
                hard=False,
                code="IMPLAUSIBLE_SENIORITY_SOFT",
                explanation=seniority_summary["explanation"],
                penalty_points=6.0,
            )

        if skills_summary["skill_count"] >= 19:
            severity_points = 4.0 if skills_summary["skill_count"] < 23 else 6.0
            add_flag(
                hard=False,
                code="SUSPICIOUS_SKILL_COUNT",
                explanation=f"Profile lists {skills_summary['skill_count']} skills",
                penalty_points=severity_points,
            )

        if skills_summary["all_advanced_or_expert"] and skills_summary["total_endorsements"] == 0 and skills_summary["skill_count"] >= 5:
            add_flag(
                hard=False,
                code="UNVALIDATED_EXPERT_CLAIMS",
                explanation="All listed skills are advanced/expert and none have endorsements",
                multiplier_delta=-0.03,
            )

        years_of_experience = _safe_float(profile.get("years_of_experience"), 0.0) or 0.0
        if years_of_experience > 10 and len(career_history) == 1:
            add_flag(
                hard=False,
                code="THIN_CAREER_HISTORY",
                explanation="Profile claims more than 10 years of experience with only one career entry",
                penalty_points=5.0,
            )

        profile_completeness = _safe_float(signals.get("profile_completeness_score"), 0.0) or 0.0
        if profile_completeness < 40 and skills_summary["skill_count"] >= 15:
            add_flag(
                hard=False,
                code="SPARSE_PROFILE_WITH_MANY_SKILLS",
                explanation=(
                    f"Profile completeness is {profile_completeness:.1f} with "
                    f"{skills_summary['skill_count']} listed skills"
                ),
                penalty_points=5.0,
            )

        ai_skills_only = self._strong_ai_skills_without_career_evidence(extracted)
        if ai_skills_only:
            add_flag(
                hard=False,
                code="AI_SKILLS_WITHOUT_CAREER_EVIDENCE",
                explanation="AI/retrieval keywords appear strongly in the skills list but not in career descriptions",
                penalty_points=7.0,
            )

        consulting_only = self._consulting_only_without_product_ownership(candidate, extracted)
        if consulting_only:
            add_flag(
                hard=False,
                code="CONSULTING_ONLY_PROFILE",
                explanation="Career history is entirely in consulting/services without product ownership evidence",
                penalty_points=6.0,
            )

        if derived.get("recent_ai_pivot_under_12_months") == 1:
            add_flag(
                hard=False,
                code="RECENT_AI_PIVOT",
                explanation="Recent AI shift appears to be under 12 months with no earlier ML history",
                penalty_points=6.0,
            )

        if self._cv_only_profile(extracted):
            add_flag(
                hard=False,
                code="CV_SPEECH_ROBOTICS_ONLY",
                explanation="Profile is dominated by CV, speech, or robotics evidence without retrieval/ranking/NLP support",
                penalty_points=8.0,
            )

        response_rate = _safe_float(signals.get("recruiter_response_rate"), 0.0) or 0.0
        avg_response_time = _safe_float(signals.get("avg_response_time_hours"), 0.0) or 0.0
        if response_rate > 0.80 and avg_response_time > 200:
            add_flag(
                hard=False,
                code="BEHAVIORAL_CONTRADICTION",
                explanation=(
                    f"Response rate is {response_rate:.2f} while average response time is "
                    f"{avg_response_time:.1f} hours"
                ),
                multiplier_delta=-0.05,
            )

        country = _normalize_text((candidate.get("profile") or {}).get("country"))
        willing_to_relocate = _safe_bool(signals.get("willing_to_relocate"), False)
        if country and country != "india" and not willing_to_relocate:
            add_flag(
                hard=False,
                code="INTERNATIONAL_WITHOUT_RELOCATION",
                explanation="Candidate is outside India and has not indicated willingness to relocate",
                penalty_points=5.0,
            )

        days_since_active = derived.get("days_since_active")
        if isinstance(days_since_active, int) and days_since_active > 180:
            add_flag(
                hard=False,
                code="INACTIVE_PROFILE",
                explanation=f"Candidate has been inactive for {days_since_active} days",
                penalty_points=4.0,
            )

        notice_period = _safe_int(signals.get("notice_period_days"), 0) or 0
        if notice_period > 90:
            add_flag(
                hard=False,
                code="LONG_NOTICE_PERIOD",
                explanation=f"Notice period is {notice_period} days",
                penalty_points=4.0,
            )

        multiplier = base_multiplier + sum(item["delta"] for item in multiplier_adjustments)
        multiplier = max(0.65, min(1.00, round(multiplier, 3)))
        soft_penalty_points = round(soft_penalty_points, 2)
        hard_excluded = len(hard_flags) > 0

        audit_details = {
            "evaluation_date": self.evaluation_date.isoformat(),
            "verification_count": verification_count,
            "base_trust_multiplier": base_multiplier,
            "multiplier_adjustments": multiplier_adjustments,
            "final_trust_multiplier": multiplier,
            "soft_penalty_points": soft_penalty_points,
            "flag_explanations": flag_explanations,
            "skills_summary": skills_summary,
            "date_summary": {
                "invalid_date_entries": dates_summary["invalid_date_entries"],
                "end_before_start_entries": dates_summary["end_before_start_entries"],
            },
            "overlap_summary": {
                "moderate_overlap_months": round(overlap_summary["moderate_overlap_months"], 2),
                "severe_overlap_months": round(overlap_summary["severe_overlap_months"], 2),
                "details": overlap_summary["details"],
            },
            "experience_summary": experience_summary,
            "keyword_stuffing_summary": nontechnical_summary,
            "seniority_summary": seniority_summary,
        }

        return TrustAssessment(
            hard_excluded=hard_excluded,
            hard_flags=hard_flags,
            soft_flags=soft_flags,
            trust_multiplier=multiplier,
            soft_penalty_points=soft_penalty_points,
            audit_details=audit_details,
        )

    def verify(self, candidate: Dict[str, Any]) -> Tuple[bool, List[str]]:
        assessment = self.assess(candidate)
        return (not assessment.hard_excluded), assessment.hard_flags + assessment.soft_flags

    def _evaluate_skills(self, skills: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        expert_zero_duration = 0
        skill_count = len(skills)
        total_endorsements = 0
        advanced_or_expert = 0

        for skill in skills:
            proficiency = _normalize_text(skill.get("proficiency"))
            duration_months = _safe_int(skill.get("duration_months"), None)
            endorsements = _safe_int(skill.get("endorsements"), 0) or 0
            total_endorsements += endorsements
            if proficiency in {"advanced", "expert"}:
                advanced_or_expert += 1
            if proficiency == "expert" and duration_months == 0:
                expert_zero_duration += 1

        return {
            "skill_count": skill_count,
            "expert_zero_duration_count": expert_zero_duration,
            "total_endorsements": total_endorsements,
            "all_advanced_or_expert": skill_count > 0 and advanced_or_expert == skill_count,
        }

    def _evaluate_dates(self, career_history: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        intervals: List[Dict[str, Any]] = []
        invalid_date_entries: List[int] = []
        end_before_start_entries: List[int] = []
        hard_issues: List[Dict[str, str]] = []

        for index, role in enumerate(career_history):
            start_date, start_error = _parse_iso_date(role.get("start_date"))
            end_raw = role.get("end_date")
            is_current = _safe_bool(role.get("is_current"), False)
            if end_raw in (None, "") and is_current:
                end_date, end_error = self.evaluation_date, None
            else:
                end_date, end_error = _parse_iso_date(end_raw)

            if start_error or end_error:
                invalid_date_entries.append(index)
                hard_issues.append(
                    {
                        "code": "INVALID_CAREER_DATES",
                        "explanation": (
                            f"Career entry {index} has invalid date values "
                            f"(start_error={start_error}, end_error={end_error})"
                        ),
                    }
                )
                continue

            if start_date is None or end_date is None:
                invalid_date_entries.append(index)
                hard_issues.append(
                    {
                        "code": "INVALID_CAREER_DATES",
                        "explanation": f"Career entry {index} is missing a required start or end date",
                    }
                )
                continue

            if end_date < start_date:
                end_before_start_entries.append(index)
                hard_issues.append(
                    {
                        "code": "CAREER_END_BEFORE_START",
                        "explanation": (
                            f"Career entry {index} ends before it starts "
                            f"({start_date.isoformat()} > {end_date.isoformat()})"
                        ),
                    }
                )
                continue

            intervals.append(
                {
                    "index": index,
                    "start": start_date,
                    "end": end_date,
                    "company": _clean_text(role.get("company")),
                    "title": _clean_text(role.get("title")),
                    "description": _clean_text(role.get("description")),
                }
            )

        return {
            "intervals": intervals,
            "invalid_date_entries": invalid_date_entries,
            "end_before_start_entries": end_before_start_entries,
            "hard_issues": hard_issues,
        }

    def _evaluate_overlaps(self, intervals: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        moderate_overlap = 0.0
        severe_overlap = 0.0
        details: List[Dict[str, Any]] = []
        ordered = sorted(intervals, key=lambda item: (item["start"], item["end"]))

        for index in range(len(ordered)):
            left = ordered[index]
            for right in ordered[index + 1 :]:
                if right["start"] > left["end"]:
                    break
                overlap_days = (min(left["end"], right["end"]) - max(left["start"], right["start"])).days + 1
                if overlap_days <= 0:
                    continue
                if self._is_explained_concurrency(left, right):
                    continue
                overlap_months = overlap_days / 30.0
                detail = {
                    "left_index": left["index"],
                    "right_index": right["index"],
                    "months": round(overlap_months, 2),
                }
                details.append(detail)
                if overlap_months >= 12:
                    severe_overlap = max(severe_overlap, overlap_months)
                elif overlap_months >= 4:
                    moderate_overlap = max(moderate_overlap, overlap_months)

        return {
            "moderate_overlap_months": moderate_overlap,
            "severe_overlap_months": severe_overlap,
            "details": details,
        }

    def _evaluate_experience(
        self,
        profile: Dict[str, Any],
        intervals: Sequence[Dict[str, Any]],
    ) -> Dict[str, Any]:
        claimed_years = _safe_float(profile.get("years_of_experience"), 0.0) or 0.0
        claimed_months = claimed_years * 12.0
        timeline_months = self._unique_timeline_months(intervals)
        mismatch_months = abs(claimed_months - timeline_months)
        return {
            "claimed_years": claimed_years,
            "claimed_months": round(claimed_months, 2),
            "timeline_months": round(timeline_months, 2),
            "mismatch_months": round(mismatch_months, 2),
        }

    def _evaluate_keyword_stuffing(
        self,
        candidate: Dict[str, Any],
        extracted: Dict[str, Any],
    ) -> Dict[str, Any]:
        profile = candidate.get("profile") or {}
        career_history = candidate.get("career_history") or []
        current_title = _clean_text(profile.get("current_title"))
        current_nontechnical = self._is_nontechnical_title(current_title)
        all_titles_nontechnical = bool(career_history) and all(
            self._is_nontechnical_title(_clean_text(role.get("title")))
            for role in career_history
        )
        derived = extracted.get("derived_features", {})
        career_ai_evidence = sum(
            int(derived.get(key, 0) or 0)
            for key in (
                "retrieval_career_description_evidence",
                "ranking_career_description_evidence",
                "vector_db_career_description_evidence",
                "evaluation_career_description_evidence",
                "fine_tuning_career_description_evidence",
                "python_career_description_evidence",
            )
        )
        skill_ai_evidence = sum(
            int(derived.get(key, 0) or 0)
            for key in (
                "retrieval_skills_evidence",
                "ranking_skills_evidence",
                "vector_db_skills_evidence",
                "evaluation_skills_evidence",
                "fine_tuning_skills_evidence",
                "python_skills_evidence",
            )
        )
        hard_exclude = current_nontechnical and all_titles_nontechnical and career_ai_evidence == 0 and skill_ai_evidence > 0
        explanation = (
            "Current title and all historical titles are nontechnical, career descriptions show no technical "
            "evidence, and AI/retrieval evidence appears only in the skills list"
        )
        return {
            "current_nontechnical": current_nontechnical,
            "all_titles_nontechnical": all_titles_nontechnical,
            "career_ai_evidence": career_ai_evidence,
            "skill_ai_evidence": skill_ai_evidence,
            "hard_exclude": hard_exclude,
            "explanation": explanation,
        }

    def _evaluate_implausible_seniority(
        self,
        profile: Dict[str, Any],
        career_history: Sequence[Dict[str, Any]],
        experience_summary: Dict[str, Any],
    ) -> Dict[str, Any]:
        total_roles = len(career_history)
        senior_roles = 0
        for role in career_history:
            title = _normalize_text(role.get("title"))
            if any(term in title for term in self.SENIORITY_TERMS):
                senior_roles += 1

        majority_senior = total_roles >= 2 and senior_roles / total_roles >= 0.6
        years_of_experience = _safe_float(profile.get("years_of_experience"), 0.0) or 0.0
        timeline_years = (experience_summary["timeline_months"] / 12.0) if experience_summary["timeline_months"] else 0.0
        comparison_years = max(years_of_experience, timeline_years)
        hard = majority_senior and comparison_years < 4.0
        soft = majority_senior and not hard and comparison_years < 6.0
        explanation = (
            f"{senior_roles} of {total_roles} roles are senior/lead/principal/head/director "
            f"while total observed experience is about {comparison_years:.1f} years"
        )
        return {
            "hard": hard,
            "soft": soft,
            "senior_roles": senior_roles,
            "total_roles": total_roles,
            "comparison_years": round(comparison_years, 2),
            "explanation": explanation,
        }

    def _strong_ai_skills_without_career_evidence(self, extracted: Dict[str, Any]) -> bool:
        derived = extracted.get("derived_features", {})
        skill_signal = sum(
            int(derived.get(key, 0) or 0)
            for key in (
                "retrieval_skills_evidence",
                "ranking_skills_evidence",
                "vector_db_skills_evidence",
                "evaluation_skills_evidence",
                "fine_tuning_skills_evidence",
            )
        )
        desc_signal = sum(
            int(derived.get(key, 0) or 0)
            for key in (
                "retrieval_career_description_evidence",
                "ranking_career_description_evidence",
                "vector_db_career_description_evidence",
                "evaluation_career_description_evidence",
                "fine_tuning_career_description_evidence",
            )
        )
        return skill_signal >= 4 and desc_signal == 0

    def _consulting_only_without_product_ownership(
        self,
        candidate: Dict[str, Any],
        extracted: Dict[str, Any],
    ) -> bool:
        career_history = candidate.get("career_history") or []
        if not career_history:
            return False
        derived = extracted.get("derived_features", {})
        consulting_ratio = float(derived.get("consulting_company_ratio") or 0.0)
        if consulting_ratio < 0.95:
            return False
        descriptions = " ".join(_clean_text(role.get("description")) for role in career_history)
        return not _contains_any(descriptions, self.PRODUCT_OWNERSHIP_TERMS)

    def _cv_only_profile(self, extracted: Dict[str, Any]) -> bool:
        derived = extracted.get("derived_features", {})
        cv_dominance = float(derived.get("cv_speech_robotics_dominance") or 0.0)
        retrieval_signal = int(derived.get("retrieval_career_description_present", 0) or 0)
        ranking_signal = int(derived.get("ranking_career_description_present", 0) or 0)
        vector_signal = int(derived.get("vector_db_career_description_present", 0) or 0)
        return cv_dominance >= 0.6 and (retrieval_signal + ranking_signal + vector_signal) == 0

    def _is_nontechnical_title(self, title: str) -> bool:
        return _contains_any(title, self.term_groups.get("nontechnical_titles", []))

    def _is_explained_concurrency(self, left: Dict[str, Any], right: Dict[str, Any]) -> bool:
        combined = " ".join(
            [
                left.get("title", ""),
                right.get("title", ""),
                left.get("description", ""),
                right.get("description", ""),
            ]
        )
        return _contains_any(combined, self.ALLOWED_CONCURRENT_TERMS)

    def _unique_timeline_months(self, intervals: Sequence[Dict[str, Any]]) -> float:
        if not intervals:
            return 0.0
        ordered = sorted(intervals, key=lambda item: (item["start"], item["end"]))
        total_days = 0
        current_start = ordered[0]["start"]
        current_end = ordered[0]["end"]

        for interval in ordered[1:]:
            if interval["start"] <= current_end:
                if interval["end"] > current_end:
                    current_end = interval["end"]
                continue
            total_days += (current_end - current_start).days + 1
            current_start = interval["start"]
            current_end = interval["end"]

        total_days += (current_end - current_start).days + 1
        return total_days / 30.0
