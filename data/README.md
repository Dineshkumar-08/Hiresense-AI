# HireSense AI Challenge Dataset

Please place the official challenge dataset files in this directory. 

The application loader expects the following files to be present here:

1. `candidates.jsonl` - The full candidate dataset containing 100,000 candidate records.
2. `job_description.docx` - The target job description document.
3. `candidate_schema.json` - Schema definition for a candidate profile.
4. `redrob_signals_doc.docx` - Documentation detailing platform engagement signals.
5. `submission_spec.docx` - Submission layout and ranking instructions.
6. `validate_submission.py` - Official validation script to run before submitting your predictions.
7. `sample_submission.csv` - Sample format matching submission requirements.
8. `submission_metadata_template.yaml` - Template for submission metadata to accompany final CSVs.
9. `README.docx` - Challenge instructions, rules, and overview.

You can copy these files from the parent directory `../India_runs_data_and_ai_challenge/` during setup.

## Format Verification

Before running evaluations, ensure that `candidates.jsonl` contains valid JSON records matching the schema defined in `candidate_schema.json`.
