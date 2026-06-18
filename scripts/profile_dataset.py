#!/usr/bin/env python3
"""
Profile the candidate dataset and write a Markdown report.
"""

from __future__ import annotations

import math
import sys
import time
import tracemalloc
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import JSONLStreamStats, load_candidates_generator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = PROJECT_ROOT / "data" / "candidates.jsonl"
DEFAULT_REPORT = PROJECT_ROOT / "docs" / "dataset-profile-report.md"
TODAY = date.today()
ROOT_REQUIRED_FIELDS = {
    "candidate_id",
    "profile",
    "career_history",
    "education",
    "skills",
    "redrob_signals",
}


@dataclass
class ProfileSummary:
    total_candidate_count: int
    malformed_line_count: int
    structurally_incomplete_record_count: int
    root_missing_field_counter: Counter
    current_titles: Counter
    skills: Counter
    industries: Counter
    countries: Counter
    locations: Counter
    experience_distribution: Counter
    profile_completeness_distribution: Counter
    open_to_work_distribution: Counter
    notice_period_distribution: Counter
    preferred_work_mode_distribution: Counter
    willing_to_relocate_distribution: Counter
    github_activity_distribution: Counter
    recruiter_response_rate_distribution: Counter
    recent_activity_distribution: Counter
    verification_status_distribution: Counter
    missing_career_history_candidates: List[str]
    suspicious_skill_count_candidates: List[Tuple[str, int]]
    suspicious_skill_threshold: int
    runtime_seconds: float
    peak_memory_mb: float


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def as_counter_label(value: Any, fallback: str = "unknown") -> str:
    text = normalize_text(value)
    return text if text else fallback


def bin_numeric(
    value: Any,
    edges: Sequence[float],
    labels: Sequence[str],
    missing_label: str = "missing",
) -> str:
    if value is None or value == "":
        return missing_label
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "invalid"

    for edge, label in zip(edges, labels):
        if number <= edge:
            return label
    return labels[-1]


def experience_bucket(value: Any) -> str:
    return bin_numeric(
        value,
        [1, 3, 5, 8, 12, 20],
        ["0-1", "1-3", "3-5", "5-8", "8-12", "12-20", "20+"],
    )


def completeness_bucket(value: Any) -> str:
    return bin_numeric(
        value,
        [20, 40, 60, 80, 100],
        ["0-20", "21-40", "41-60", "61-80", "81-100", "81-100"],
    )


def notice_bucket(value: Any) -> str:
    return bin_numeric(
        value,
        [0, 30, 60, 90, 120, 180],
        ["0", "1-30", "31-60", "61-90", "91-120", "121-180", "181+"],
    )


def github_bucket(value: Any) -> str:
    if value == -1:
        return "not_linked"
    return bin_numeric(
        value,
        [0, 20, 40, 60, 80, 100],
        ["0", "1-20", "21-40", "41-60", "61-80", "81-100", "81-100"],
        missing_label="missing",
    )


def response_rate_bucket(value: Any) -> str:
    return bin_numeric(
        value,
        [0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
        ["0.0", "0.01-0.20", "0.21-0.40", "0.41-0.60", "0.61-0.80", "0.81-1.00", "0.81-1.00"],
    )


def days_since(date_text: Any) -> Optional[int]:
    text = normalize_text(date_text)
    if not text:
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None
    return (TODAY - parsed).days


def recent_activity_bucket(last_active_date: Any) -> str:
    days = days_since(last_active_date)
    if days is None:
        return "missing_or_invalid"
    if days < 0:
        return "future_dated"
    if days <= 7:
        return "0-7d"
    if days <= 30:
        return "8-30d"
    if days <= 90:
        return "31-90d"
    if days <= 180:
        return "91-180d"
    return "181d+"


def verification_bucket(signals: Dict[str, Any]) -> str:
    email = bool(signals.get("verified_email"))
    phone = bool(signals.get("verified_phone"))
    linkedin = bool(signals.get("linkedin_connected"))
    return f"email={email}|phone={phone}|linkedin={linkedin}"


def top_n(counter: Counter, limit: int) -> List[Tuple[str, int]]:
    return counter.most_common(limit)


def percentile_threshold(values: Sequence[int], percentile: float) -> int:
    if not values:
        return 0
    sorted_values = sorted(values)
    index = min(len(sorted_values) - 1, math.ceil(percentile * len(sorted_values)) - 1)
    return sorted_values[index]


def table_from_counter(counter: Counter, limit: Optional[int] = None) -> str:
    rows = ["| Value | Count |", "| --- | ---: |"]
    items = counter.most_common(limit)
    for label, count in items:
        rows.append(f"| {label} | {count} |")
    return "\n".join(rows)


def table_from_pairs(pairs: Iterable[Tuple[Any, Any]], headers: Tuple[str, str]) -> str:
    rows = [f"| {headers[0]} | {headers[1]} |", "| --- | ---: |"]
    for left, right in pairs:
        rows.append(f"| {left} | {right} |")
    return "\n".join(rows)


def profile_dataset(candidates_file: Path) -> ProfileSummary:
    stats = JSONLStreamStats()
    current_titles: Counter = Counter()
    skills: Counter = Counter()
    industries: Counter = Counter()
    countries: Counter = Counter()
    locations: Counter = Counter()
    experience_distribution: Counter = Counter()
    profile_completeness_distribution: Counter = Counter()
    open_to_work_distribution: Counter = Counter()
    notice_period_distribution: Counter = Counter()
    preferred_work_mode_distribution: Counter = Counter()
    willing_to_relocate_distribution: Counter = Counter()
    github_activity_distribution: Counter = Counter()
    recruiter_response_rate_distribution: Counter = Counter()
    recent_activity_distribution: Counter = Counter()
    verification_status_distribution: Counter = Counter()
    root_missing_field_counter: Counter = Counter()

    total_candidate_count = 0
    structurally_incomplete_record_count = 0
    missing_career_history_candidates: List[str] = []
    skill_count_records: List[Tuple[str, int]] = []
    skill_counts: List[int] = []

    for candidate in load_candidates_generator(str(candidates_file), stats=stats):
        total_candidate_count += 1
        candidate_id = as_counter_label(candidate.get("candidate_id"), fallback="missing_candidate_id")

        missing_fields = [field for field in ROOT_REQUIRED_FIELDS if field not in candidate]
        for missing_field in missing_fields:
            root_missing_field_counter[missing_field] += 1

        profile = candidate.get("profile")
        career_history = candidate.get("career_history")
        education = candidate.get("education")
        skill_entries = candidate.get("skills")
        signals = candidate.get("redrob_signals")

        record_is_incomplete = False
        if missing_fields or not isinstance(profile, dict) or not isinstance(signals, dict):
            record_is_incomplete = True
        if not isinstance(career_history, list):
            record_is_incomplete = True
            career_history = []
        if not isinstance(education, list):
            record_is_incomplete = True
        if not isinstance(skill_entries, list):
            record_is_incomplete = True
            skill_entries = []
        if record_is_incomplete:
            structurally_incomplete_record_count += 1

        current_titles[as_counter_label((profile or {}).get("current_title"))] += 1
        industries[as_counter_label((profile or {}).get("current_industry"))] += 1
        countries[as_counter_label((profile or {}).get("country"))] += 1
        locations[as_counter_label((profile or {}).get("location"))] += 1

        for skill in skill_entries:
            if isinstance(skill, dict):
                skills[as_counter_label(skill.get("name"))] += 1
            else:
                skills["invalid_skill_entry"] += 1

        experience_distribution[experience_bucket((profile or {}).get("years_of_experience"))] += 1
        profile_completeness_distribution[
            completeness_bucket((signals or {}).get("profile_completeness_score"))
        ] += 1
        open_to_work_distribution[as_counter_label((signals or {}).get("open_to_work_flag"))] += 1
        notice_period_distribution[notice_bucket((signals or {}).get("notice_period_days"))] += 1
        preferred_work_mode_distribution[
            as_counter_label((signals or {}).get("preferred_work_mode"))
        ] += 1
        willing_to_relocate_distribution[
            as_counter_label((signals or {}).get("willing_to_relocate"))
        ] += 1
        github_activity_distribution[
            github_bucket((signals or {}).get("github_activity_score"))
        ] += 1
        recruiter_response_rate_distribution[
            response_rate_bucket((signals or {}).get("recruiter_response_rate"))
        ] += 1
        recent_activity_distribution[
            recent_activity_bucket((signals or {}).get("last_active_date"))
        ] += 1
        verification_status_distribution[verification_bucket(signals or {})] += 1

        if not career_history:
            missing_career_history_candidates.append(candidate_id)

        skill_count = len(skill_entries)
        skill_counts.append(skill_count)
        skill_count_records.append((candidate_id, skill_count))

    suspicious_skill_threshold = max(20, percentile_threshold(skill_counts, 0.995))
    suspicious_skill_count_candidates = sorted(
        [item for item in skill_count_records if item[1] >= suspicious_skill_threshold],
        key=lambda item: (-item[1], item[0]),
    )[:50]

    runtime_seconds = 0.0
    peak_memory_mb = 0.0
    return ProfileSummary(
        total_candidate_count=total_candidate_count,
        malformed_line_count=stats.skipped_malformed_lines,
        structurally_incomplete_record_count=structurally_incomplete_record_count,
        root_missing_field_counter=root_missing_field_counter,
        current_titles=current_titles,
        skills=skills,
        industries=industries,
        countries=countries,
        locations=locations,
        experience_distribution=experience_distribution,
        profile_completeness_distribution=profile_completeness_distribution,
        open_to_work_distribution=open_to_work_distribution,
        notice_period_distribution=notice_period_distribution,
        preferred_work_mode_distribution=preferred_work_mode_distribution,
        willing_to_relocate_distribution=willing_to_relocate_distribution,
        github_activity_distribution=github_activity_distribution,
        recruiter_response_rate_distribution=recruiter_response_rate_distribution,
        recent_activity_distribution=recent_activity_distribution,
        verification_status_distribution=verification_status_distribution,
        missing_career_history_candidates=missing_career_history_candidates,
        suspicious_skill_count_candidates=suspicious_skill_count_candidates,
        suspicious_skill_threshold=suspicious_skill_threshold,
        runtime_seconds=runtime_seconds,
        peak_memory_mb=peak_memory_mb,
    )


def build_report(summary: ProfileSummary, dataset_path: Path) -> str:
    overview_pairs = [
        ("Dataset path", dataset_path.relative_to(PROJECT_ROOT).as_posix()),
        ("Total candidate count", summary.total_candidate_count),
        ("Malformed JSON line count", summary.malformed_line_count),
        ("Structurally incomplete record count", summary.structurally_incomplete_record_count),
        ("Suspicious skill-count threshold", summary.suspicious_skill_threshold),
        ("Profiling runtime (seconds)", f"{summary.runtime_seconds:.2f}"),
        ("Peak memory (MB, tracemalloc)", f"{summary.peak_memory_mb:.2f}"),
    ]

    missing_fields_pairs = [
        (field, summary.root_missing_field_counter.get(field, 0))
        for field in sorted(ROOT_REQUIRED_FIELDS)
    ]

    missing_career_history_rows = (
        summary.missing_career_history_candidates[:20]
        if summary.missing_career_history_candidates
        else [("None",)]
    )
    suspicious_rows = (
        summary.suspicious_skill_count_candidates
        if summary.suspicious_skill_count_candidates
        else [("None", 0)]
    )

    sections = [
        "# Dataset Profile Report",
        "",
        f"Generated on {datetime.now().isoformat(timespec='seconds')}.",
        "",
        "## Overview",
        table_from_pairs(overview_pairs, ("Metric", "Value")),
        "",
        "## Root Schema Integrity",
        table_from_pairs(missing_fields_pairs, ("Required field", "Missing count")),
        "",
        "## Top 30 Current Titles",
        table_from_pairs(top_n(summary.current_titles, 30), ("Title", "Count")),
        "",
        "## Top 30 Skills",
        table_from_pairs(top_n(summary.skills, 30), ("Skill", "Count")),
        "",
        "## Top Industries",
        table_from_pairs(top_n(summary.industries, 20), ("Industry", "Count")),
        "",
        "## Top Countries",
        table_from_pairs(top_n(summary.countries, 20), ("Country", "Count")),
        "",
        "## Top Locations",
        table_from_pairs(top_n(summary.locations, 20), ("Location", "Count")),
        "",
        "## Experience Distribution",
        table_from_counter(summary.experience_distribution),
        "",
        "## Profile Completeness Distribution",
        table_from_counter(summary.profile_completeness_distribution),
        "",
        "## Open-to-Work Distribution",
        table_from_counter(summary.open_to_work_distribution),
        "",
        "## Notice Period Distribution",
        table_from_counter(summary.notice_period_distribution),
        "",
        "## Preferred Work Mode Distribution",
        table_from_counter(summary.preferred_work_mode_distribution),
        "",
        "## Willing-to-Relocate Distribution",
        table_from_counter(summary.willing_to_relocate_distribution),
        "",
        "## GitHub Activity Score Distribution",
        table_from_counter(summary.github_activity_distribution),
        "",
        "## Recruiter Response-Rate Distribution",
        table_from_counter(summary.recruiter_response_rate_distribution),
        "",
        "## Recent Activity Distribution",
        table_from_counter(summary.recent_activity_distribution),
        "",
        "## Verification-Status Distribution",
        table_from_counter(summary.verification_status_distribution),
        "",
        "## Candidate Records With Missing Career History",
        f"Count: {len(summary.missing_career_history_candidates)}",
        "",
        (
            "| Candidate ID |\n| --- |\n"
            + "\n".join(f"| {candidate_id} |" for candidate_id in missing_career_history_rows)
            if summary.missing_career_history_candidates
            else "| Candidate ID |\n| --- |\n| None |"
        ),
        "",
        "## Candidate Records With Suspiciously Large Skill Counts",
        f"Threshold: >= {summary.suspicious_skill_threshold} skills",
        "",
        table_from_pairs(suspicious_rows, ("Candidate ID", "Skill count")),
    ]
    return "\n".join(sections) + "\n"


def main() -> None:
    dataset_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DATASET
    report_path = DEFAULT_REPORT

    tracemalloc.start()
    started_at = time.perf_counter()
    summary = profile_dataset(dataset_path)
    current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    summary.runtime_seconds = time.perf_counter() - started_at
    summary.peak_memory_mb = peak_bytes / (1024 * 1024)

    report_path.write_text(build_report(summary, dataset_path), encoding="utf-8")

    print(f"Dataset count: {summary.total_candidate_count}")
    print(f"Malformed lines: {summary.malformed_line_count}")
    print(f"Structurally incomplete records: {summary.structurally_incomplete_record_count}")
    print(f"Profiling runtime seconds: {summary.runtime_seconds:.2f}")
    print(f"Peak memory MB (tracemalloc): {summary.peak_memory_mb:.2f}")
    print(f"Report written to: {report_path}")


if __name__ == "__main__":
    main()
