"""
Reasoning Generator Module
Constructs human-in-the-loop transparent justifications for candidates.
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ReasoningGenerator:
    def __init__(self):
        """
        Initializes the explanation/reasoning logic generator.
        """
        pass

    def generate(self, candidate: Dict[str, Any], features: Dict[str, Any], score: float) -> str:
        """
        Constructs a structured rationale detailing the candidate's qualification parameters.
        
        Args:
            candidate: Raw candidate profile dictionary.
            features: Dictionary of extracted features.
            score: The calculated matching score.
            
        Returns:
            A string explanation of the ranking reason.
        """
        profile = candidate.get("profile", {})
        skills = candidate.get("skills", [])
        
        headline = profile.get("headline", "Professional")
        exp = profile.get("years_of_experience", 0.0)
        
        # Extracted metrics
        req_match = features.get("required_skills_match_ratio", 0.0)
        assessment = features.get("avg_relevant_assessment_score", 0.0)
        
        # Build reasoning components
        reasoning = (
            f"Candidate matches {req_match*100:.0f}% of required skills with {exp:.1f} years of experience. "
            f"Current title: '{profile.get('current_title', 'N/A')}' at {profile.get('current_company', 'N/A')}. "
            f"Platform signal evaluation indicates high readiness with an average assessment score of {assessment:.1f}."
        )
        
        return reasoning
