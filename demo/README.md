# HireSense AI hosted Streamlit Sandbox

This directory contains resources for running the **HireSense AI Sandbox Demo** locally or in a containerized environment. The sandbox provides a visual interface for running candidate profiles through the production ranking pipeline.

## Sandbox files

- `demo_runner.py`: Command-line and programmatic helper script to execute the pipeline on small sets of candidates (maximum 100).
- `sample_candidates.json`: The bundled set of 100 sample candidate profiles for demonstration.
- `README.md`: This instruction guide.

## Usage Instructions

### 1. Local execution

To run the Streamlit dashboard on your host machine:

1. Ensure dependencies are installed:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch the Streamlit server from the repository root:
   ```streamlit run app.py```
3. Open your browser to `http://localhost:8501`.

### 2. Programmatic CLI execution

To quickly test the ranking logic from the command line:
```bash
python demo/demo_runner.py --candidates demo/sample_candidates.json --out outputs/demo_submission.csv
```

### 3. Dockerized sandbox

To build and run the sandbox inside a secure Docker container:

1. Build the Docker image:
   ```docker build -t hiresense-sandbox .```
2. Launch the container, mapping port 8501:
   ```docker run -p 8501:8501 hiresense-sandbox```
3. Visit `http://localhost:8501` to use the visual interface.

## Sandbox Limitations

- **Candidate Limit:** Designed and validated for a maximum of 100 candidates. Uploading files with more than 100 records will be rejected to protect local compute.
- **Offline Constraint:** Fully offline; does not support external web calls, hosted LLMs, or model downloads.
- **Hardware Requirement:** Configured for CPU-only execution.
- **Production Validation:** For ranking the full 100,000 candidate dataset, please use the CLI script:
  ```bash
  python rank.py --jd data/job_description.docx --candidates data/candidates.jsonl --out outputs/submission.csv
  ```
