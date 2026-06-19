import json
import pytest
import io
import csv
from pathlib import Path
from typing import Any, Dict, List

from app import parse_uploaded_candidates
from demo.demo_runner import load_candidates_from_file, run_pipeline

# Create custom UploadedFile mock for Streamlit file uploads
class MockUploadedFile:
    def __init__(self, name: str, content: bytes):
        self.name = name
        self._content = content
        self.size = len(content)

    def read(self) -> bytes:
        return self._content


@pytest.fixture
def base_candidate() -> Dict[str, Any]:
    return {
        "candidate_id": "CAND_0000001",
        "profile": {
            "anonymized_name": "Test Candidate",
            "headline": "ML Engineer",
            "summary": "Building retrieval models",
            "location": "Pune",
            "country": "India",
            "years_of_experience": 5.0,
            "current_title": "ML Engineer",
            "current_company": "Acme Corp",
            "current_industry": "Software"
        },
        "career_history": [],
        "education": [],
        "skills": [],
        "certifications": [],
        "redrob_signals": {}
    }


def test_sample_upload_valid_json(base_candidate):
    """Test parse_uploaded_candidates with a valid JSON file."""
    content = json.dumps([base_candidate]).encode("utf-8")
    mock_file = MockUploadedFile("test.json", content)
    
    records = parse_uploaded_candidates(mock_file)
    assert len(records) == 1
    assert records[0]["candidate_id"] == "CAND_0000001"


def test_sample_upload_valid_jsonl(base_candidate):
    """Test parse_uploaded_candidates with a valid JSONL file."""
    line = json.dumps(base_candidate)
    content = f"{line}\n{line}\n".encode("utf-8")
    mock_file = MockUploadedFile("test.jsonl", content)
    
    records = parse_uploaded_candidates(mock_file)
    assert len(records) == 2
    assert records[0]["candidate_id"] == "CAND_0000001"
    assert records[1]["candidate_id"] == "CAND_0000001"


def test_more_than_100_candidates(base_candidate):
    """Test rejection when input contains more than 100 records."""
    large_list = [base_candidate.copy() for _ in range(101)]
    for i, item in enumerate(large_list):
        item["candidate_id"] = f"CAND_{i:07d}"

    # JSON test
    json_content = json.dumps(large_list).encode("utf-8")
    mock_json = MockUploadedFile("large.json", json_content)
    with pytest.raises(ValueError, match="limit exceeded"):
        parse_uploaded_candidates(mock_json)

    # JSONL test
    jsonl_content = "\n".join(json.dumps(item) for item in large_list).encode("utf-8")
    mock_jsonl = MockUploadedFile("large.jsonl", jsonl_content)
    with pytest.raises(ValueError, match="limit exceeded"):
        parse_uploaded_candidates(mock_jsonl)


def test_malformed_input():
    """Test graceful handling of malformed input."""
    # Invalid JSON
    mock_json = MockUploadedFile("bad.json", b"{invalid_json}")
    with pytest.raises(ValueError, match="Malformed JSON"):
        parse_uploaded_candidates(mock_json)

    # Invalid JSONL
    mock_jsonl = MockUploadedFile("bad.jsonl", b"{}\n{bad_line}\n")
    with pytest.raises(ValueError, match="Malformed JSON"):
        parse_uploaded_candidates(mock_jsonl)

    # Missing profile
    bad_schema = {"candidate_id": "CAND_1234567"}
    mock_schema = MockUploadedFile("bad_schema.json", json.dumps([bad_schema]).encode("utf-8"))
    with pytest.raises(ValueError, match="missing the required 'profile'"):
        parse_uploaded_candidates(mock_schema)


def test_deterministic_ranking():
    """Test that ranking is deterministic for a set of candidates."""
    # Load demo candidates
    sample_path = Path(__file__).parent.parent / "demo" / "sample_candidates.json"
    if not sample_path.exists():
        sample_path = Path(__file__).parent.parent / "data" / "sample_candidates.json"

    with open(sample_path, "r", encoding="utf-8") as f:
        candidates = json.load(f)[:100]

    jd_path = Path(__file__).parent.parent / "data" / "job_description.docx"

    # Run twice
    res1 = run_pipeline(candidates, jd_path)
    res2 = run_pipeline(candidates, jd_path)

    # Verify scores and ranks are identical
    sub1 = res1["submission_rows"]
    sub2 = res2["submission_rows"]

    assert len(sub1) == len(sub2)
    for row1, row2 in zip(sub1, sub2):
        assert row1["candidate_id"] == row2["candidate_id"]
        assert row1["rank"] == row2["rank"]
        assert row1["score"] == row2["score"]
        assert row1["reasoning"] == row2["reasoning"]


def test_csv_export_columns():
    """Verify that export CSV matches requirements and validate_submission spec columns."""
    sample_path = Path(__file__).parent.parent / "demo" / "sample_candidates.json"
    if not sample_path.exists():
        sample_path = Path(__file__).parent.parent / "data" / "sample_candidates.json"

    with open(sample_path, "r", encoding="utf-8") as f:
        candidates = json.load(f)[:20]

    jd_path = Path(__file__).parent.parent / "data" / "job_description.docx"
    result = run_pipeline(candidates, jd_path)
    submission_rows = result["submission_rows"]

    # Write to a string buffer to simulate st.download_button export
    csv_buffer = io.StringIO()
    writer = csv.DictWriter(csv_buffer, fieldnames=["candidate_id", "rank", "score", "reasoning"])
    writer.writeheader()
    for row in submission_rows:
        writer.writerow(row)

    csv_content = csv_buffer.getvalue()
    
    # Read back and verify columns
    reader = csv.DictReader(io.StringIO(csv_content))
    assert reader.fieldnames == ["candidate_id", "rank", "score", "reasoning"]
    
    rows = list(reader)
    assert len(rows) == len(submission_rows)
    for idx, row in enumerate(rows):
        assert row["candidate_id"] == submission_rows[idx]["candidate_id"]
        assert int(row["rank"]) == idx + 1
        assert float(row["score"]) == float(submission_rows[idx]["score"])
        assert row["reasoning"] == submission_rows[idx]["reasoning"]


def test_no_hard_excluded_candidate_in_results():
    """Verify that any hard-excluded candidate does not appear in ranked shortlist."""
    sample_path = Path(__file__).parent.parent / "demo" / "sample_candidates.json"
    if not sample_path.exists():
        sample_path = Path(__file__).parent.parent / "data" / "sample_candidates.json"

    with open(sample_path, "r", encoding="utf-8") as f:
        candidates = json.load(f)[:100]

    # Let's verify by manually injecting a hard-excluded candidate
    # A candidate with EXPERT_ZERO_DURATION_HARD (3 or more skills marked expert with 0 months duration)
    hard_ex_candidate = {
        "candidate_id": "CAND_9999999",
        "profile": {
            "anonymized_name": "Hard Excluded",
            "headline": "Fake Profile",
            "summary": "Expert at nothing",
            "location": "Pune",
            "country": "India",
            "years_of_experience": 10.0,
            "current_title": "ML Engineer"
        },
        "career_history": [
            {
                "company": "Acme",
                "title": "ML Engineer",
                "start_date": "2020-01-01",
                "end_date": "2021-01-01",
                "duration_months": 12,
                "is_current": False
            }
        ],
        "education": [],
        "skills": [
            {"name": "Python", "proficiency": "expert", "duration_months": 0},
            {"name": "PyTorch", "proficiency": "expert", "duration_months": 0},
            {"name": "NLP", "proficiency": "expert", "duration_months": 0}
        ],
        "certifications": [],
        "redrob_signals": {}
    }

    candidates_with_hard = candidates + [hard_ex_candidate]
    
    jd_path = Path(__file__).parent.parent / "data" / "job_description.docx"
    result = run_pipeline(candidates_with_hard, jd_path)

    # Check stats hard exclusions count
    assert result["stats"].hard_exclusions >= 1

    # Verify CAND_9999999 is NOT in the shortlist rows
    shortlisted_ids = [row["candidate_id"] for row in result["submission_rows"]]
    assert "CAND_9999999" not in shortlisted_ids

    # Verify CAND_9999999 is NOT in the audit rows list of eligible candidates
    audit_ids = [row["candidate_id"] for row in result["audit_rows"]]
    assert "CAND_9999999" not in audit_ids
