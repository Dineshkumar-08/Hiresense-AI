"""
Job Description Profiler Module
Extracts core criteria, skills, experience requirements, and education constraints from the JD.
"""

import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

def parse_job_description(raw_text: str) -> Dict[str, Any]:
    """
    Parses the raw text of the job description to build a structured JD Profile.
    This works locally using heuristic and regex parsing (no network/no LLMs).
    
    Args:
        raw_text: The complete textual content of the Job Description.
        
    Returns:
        A dictionary mapping JD constraints (e.g., required skills, target experience).
    """
    logger.info("Profiling job description text...")
    
    # Initialize the structured profile with default fields
    profile = {
        "title": "Software Engineer",
        "min_experience_years": 0,
        "max_experience_years": 50,
        "required_skills": [],
        "preferred_skills": [],
        "target_education_tier": "any",
        "preferred_work_mode": "any",
        "max_notice_period_days": 180,
    }
    
    if not raw_text:
        return profile
        
    # Heuristic/regex extraction examples:
    # 1. Experience matching (e.g., "5+ years", "3-7 years")
    exp_patterns = [
        r"(\d+)\s*\+\s*years",
        r"(\d+)\s*to\s*(\d+)\s*years",
        r"(\d+)-(\d+)\s*years",
    ]
    for pattern in exp_patterns:
        match = re.search(pattern, raw_text, re.IGNORECASE)
        if match:
            groups = match.groups()
            if len(groups) == 1:
                profile["min_experience_years"] = float(groups[0])
            elif len(groups) == 2:
                profile["min_experience_years"] = float(groups[0])
                profile["max_experience_years"] = float(groups[1])
            break

    # 2. Heuristic skill matching from common tech words
    tech_keywords = [
        "python", "java", "sql", "aws", "react", "c++", "kubernetes", 
        "docker", "fastapi", "django", "machine learning", "pytorch", 
        "tensorflow", "golang", "typescript", "javascript", "microservices"
    ]
    
    found_skills = []
    for skill in tech_keywords:
        if re.search(r"\b" + re.escape(skill) + r"\b", raw_text, re.IGNORECASE):
            found_skills.append(skill)
            
    # Split discovered keywords into required/preferred placeholders
    if found_skills:
        profile["required_skills"] = found_skills[:3]
        profile["preferred_skills"] = found_skills[3:]
        
    # 3. Work mode discovery
    for mode in ["remote", "hybrid", "onsite"]:
        if re.search(r"\b" + mode + r"\b", raw_text, re.IGNORECASE):
            profile["preferred_work_mode"] = mode
            break
            
    logger.debug(f"Generated JD Profile: {profile}")
    return profile
