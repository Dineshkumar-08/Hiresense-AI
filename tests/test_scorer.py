"""
Unit Tests for scorer module
"""

import pytest
from src.scorer import Scorer

def test_scorer_boundaries():
    """
    TODO: Verify scorer produces outputs bounded between 0.0 and 100.0.
    Ensure features map to expected composite scores according to weighted ratios.
    """
    scorer = Scorer()
    
    mock_features = {
        "required_skills_match_ratio": 1.0,
        "preferred_skills_match_ratio": 1.0,
        "avg_relevant_assessment_score": 100.0,
        "exp_deficit": 0.0,
        "exp_surplus": 0.0,
        "education_tier": 1, # maps to edu subscore 100
        "profile_completeness": 100.0,
        "response_rate": 1.0,
        "github_activity": 100.0
    }
    
    score = scorer.compute_score(mock_features)
    assert 0.0 <= score <= 100.0
    # With perfect features, composite score should be close to 100.0
    assert score > 90.0
