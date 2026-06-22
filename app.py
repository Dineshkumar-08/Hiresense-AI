import json
import time
import pandas as pd
import streamlit as st
import io
import csv
from pathlib import Path
from typing import Any, Dict, List

# Add parent dir to path if needed for imports
import sys
sys.path.insert(0, str(Path(__file__).parent))

from src.data_loader import load_job_description
from src.feature_extractor import FeatureExtractor
from src.jd_profile import DEFAULT_EVALUATION_DATE, parse_job_description
from src.ranker import CandidateRanker, RankedCandidate
from src.scorer import Scorer, ScoreResult
from src.trust_checks import TrustChecker, TrustAssessment

# Configure Page Layout and Styles
st.set_page_config(
    page_title="HireSense AI Sandbox",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling using CSS
st.markdown("""
<style>
    .main-title {
        font-family: 'Outfit', 'Inter', sans-serif;
        color: #1E3A8A;
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.1rem;
    }
    .subtitle {
        font-family: 'Inter', sans-serif;
        color: #4B5563;
        font-size: 1.1rem;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 1rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .disclaimer-text {
        font-size: 0.85rem;
        color: #6B7280;
        line-height: 1.4;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def get_cached_jd_profile(jd_path: str) -> Dict[str, Any]:
    """
    Cache parsed job description profile since it is static configuration.
    """
    try:
        jd_text = load_job_description(jd_path)
        return parse_job_description(jd_text)
    except Exception as e:
        st.error(f"Error loading Job Description from {jd_path}: {e}")
        # Return a fallback empty structure so the app doesn't crash
        return {}


def parse_uploaded_candidates(uploaded_file) -> List[Dict[str, Any]]:
    """
    Parse uploaded candidates file (JSON/JSONL). Enforces limits and validates schema.
    """
    # Max file size: 10MB
    MAX_FILE_SIZE = 10 * 1024 * 1024
    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValueError("Uploaded file exceeds the maximum size limit of 10MB.")

    file_name = uploaded_file.name.lower()
    content_bytes = uploaded_file.read()

    if not content_bytes.strip():
        raise ValueError("Uploaded file is empty.")

    try:
        content_str = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("File encoding must be UTF-8.")

    records: List[Dict[str, Any]] = []

    if file_name.endswith(".json"):
        try:
            parsed = json.loads(content_str)
            if isinstance(parsed, list):
                records = parsed
            elif isinstance(parsed, dict):
                records = [parsed]
            else:
                raise ValueError("JSON file must contain a candidate object or a list of candidate objects.")
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON: {exc}")
    elif file_name.endswith(".jsonl") or file_name.endswith(".txt"):
        for i, line in enumerate(content_str.splitlines(), start=1):
            line_stripped = line.strip()
            if not line_stripped:
                continue
            try:
                record = json.loads(line_stripped)
                if not isinstance(record, dict):
                    raise ValueError(f"Line {i} is not a valid JSON object.")
                records.append(record)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON on line {i}: {exc}")
    else:
        raise ValueError("Unsupported file format. Please upload a .json or .jsonl file.")

    # Validate limits
    if len(records) > 100:
        raise ValueError(f"Candidate count limit exceeded: File contains {len(records)} candidates. Max allowed in the sandbox is 100.")

    # Validate basic schemas
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ValueError(f"Candidate record at index {i+1} is not a dictionary.")
        if "candidate_id" not in rec:
            raise ValueError(f"Candidate record at index {i+1} is missing the required 'candidate_id' field.")
        if "profile" not in rec:
            raise ValueError(f"Candidate {rec.get('candidate_id', f'at index {i+1}')} is missing the required 'profile' section.")

    return records


# Sidebar Layout
logo_path = Path("HireSense-AI logo.png")
if logo_path.exists():
    st.sidebar.image(str(logo_path), use_container_width=True)
st.sidebar.markdown("### HireSense AI System Control")

# Challenge details in sidebar
st.sidebar.info("""
**Challenge Alignment:**
- Fully local streaming candidate ranking
- Bounded memory footprint (sub-16 GB RSS)
- Offline & deterministic processing

**Hardware & Security Statement:**
- Running on CPU-only environment
- Zero external APIs, network socket calls, or model downloads
""")

st.sidebar.markdown("---")

# Choose input option
input_option = st.sidebar.radio(
    "Choose Candidate Data Source",
    ("Load Bundled Sample Candidates", "Upload Custom JSON / JSONL File")
)

loaded_candidates: List[Dict[str, Any]] = []
error_message = None

if input_option == "Load Bundled Sample Candidates":
    try:
        sample_path = Path("demo/sample_candidates.json")
        if not sample_path.exists():
            sample_path = Path("data/sample_candidates.json")
        
        with open(sample_path, "r", encoding="utf-8") as f:
            loaded_candidates = json.load(f)[:100]
        st.sidebar.success(f"Loaded {len(loaded_candidates)} bundled candidates.")
    except Exception as e:
        error_message = f"Error loading bundled candidates: {e}"
else:
    uploaded_file = st.sidebar.file_uploader(
        "Upload Candidates JSON or JSONL",
        type=["json", "jsonl", "txt"],
        help="Upload a file containing up to 100 candidate profiles."
    )
    if uploaded_file is not None:
        try:
            loaded_candidates = parse_uploaded_candidates(uploaded_file)
            st.sidebar.success(f"Successfully loaded {len(loaded_candidates)} candidates.")
        except Exception as e:
            error_message = str(e)
            st.sidebar.error(f"Upload error: {e}")

st.sidebar.markdown("---")

# Human-in-the-loop Disclaimer
st.sidebar.warning("""
⚠️ **Human-in-the-Loop Disclaimer:**
HireSense AI is an assistive decision-support tool designed to surface matches based on objective resume criteria. It does not replace qualitative human assessments. All shortlisted candidates should undergo verified recruiter reviews.
""")


# Main Screen Header
st.markdown('<div class="main-title">🎯 HireSense AI Sandbox Dashboard</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">An offline, deterministic candidate ranking system for India Runs Intelligent Candidate Discovery & Ranking Challenge.</div>', unsafe_allow_html=True)

# Check errors
if error_message:
    st.error(f"⚠️ **Data Parsing Error:** {error_message}")
    st.info("Please verify that your file follows the standard candidate profile schema and contains no more than 100 candidates.")
    st.stop()

# Perform processing if we have candidates
if not loaded_candidates:
    st.info("👈 Please select or upload candidate profiles in the sidebar to start ranking.")
else:
    # Execution
    st.markdown("### ⚙️ Processing Candidates & Ranking Pipeline")
    
    with st.spinner("Processing candidates locally..."):
        try:
            start_time = time.time()
            
            # Load static JD profile
            jd_profile = get_cached_jd_profile("data/job_description.docx")
            
            # Initialize pipeline modules
            extractor = FeatureExtractor(jd_profile=jd_profile, evaluation_date=DEFAULT_EVALUATION_DATE)
            trust_checker = TrustChecker(evaluation_date=DEFAULT_EVALUATION_DATE, extractor=extractor)
            scorer = Scorer(
                evaluation_date=DEFAULT_EVALUATION_DATE,
                feature_extractor=extractor,
                trust_checker=trust_checker,
            )
            # Create ranker with shortlist size matching candidate count or 100 max
            ranker = CandidateRanker(scorer=scorer, shortlist_size=len(loaded_candidates))
            
            # Run stream
            ranking_result = ranker.process_stream(loaded_candidates)
            
            elapsed = time.time() - start_time
            stats = ranking_result["stats"]
            
            # Retrieve ranked lists
            submission_rows = ranking_result["submission_rows"]
            audit_rows = ranking_result["audit_rows"]
            review_rows = ranking_result["review_rows"]
            top_ranked_entries = ranking_result["top_ranked_entries"]
            
        except Exception as e:
            st.error("⚠️ **Pipeline Execution Error:**")
            st.write(str(e))
            st.info("Details of the stack trace are hidden for demo safety. Please verify file integrity and try again.")
            st.stop()

    # Display Metrics Cards
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <span style="font-size:0.9rem; color:#6B7280; font-weight:500;">Processed Candidates</span>
            <h2 style="margin: 0; color:#1E3A8A;">{stats.total_candidates}</h2>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <span style="font-size:0.9rem; color:#6B7280; font-weight:500;">Hard-Excluded Candidates</span>
            <h2 style="margin: 0; color:#DC2626;">{stats.hard_exclusions}</h2>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <span style="font-size:0.9rem; color:#6B7280; font-weight:500;">Eligible Candidates Ranked</span>
            <h2 style="margin: 0; color:#059669;">{len(top_ranked_entries)}</h2>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <span style="font-size:0.9rem; color:#6B7280; font-weight:500;">Runtime Performance</span>
            <h2 style="margin: 0; color:#4B5563;">{elapsed * 1000:.1f} ms</h2>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # If no eligible candidates
    if not top_ranked_entries:
        st.warning("⚠️ **No Eligible Candidates:** All processed candidates were hard-excluded based on trust and consistency checks.")
    else:
        # Show shortlist table and details panel
        col_list, col_detail = st.columns([1, 1])

        with col_list:
            st.markdown("### 🏆 Ranked Shortlist")
            
            # Map top_ranked_entries into a list of dicts for pandas dataframe display
            df_rows = []
            for idx, entry in enumerate(top_ranked_entries):
                df_rows.append({
                    "Rank": idx + 1,
                    "Candidate ID": entry.candidate_id,
                    "Final Score": f"{entry.submission_score:.4f}",
                    "Top 10 Eligible": "✅ Yes" if entry.top10_eligible else "❌ No",
                    "Is Current AI Role": "Yes" if entry.score_result.evidence_summary.get("calibration", {}).get("current_role_aligned") else "No"
                })
            
            df = pd.DataFrame(df_rows)
            st.dataframe(df, use_container_width=True, hide_index=True)

            # Export Shortlist CSV
            csv_buffer = io.StringIO()
            writer = csv.DictWriter(csv_buffer, fieldnames=["candidate_id", "rank", "score", "reasoning"])
            writer.writeheader()
            for idx, entry in enumerate(top_ranked_entries):
                writer.writerow({
                    "candidate_id": entry.candidate_id,
                    "rank": idx + 1,
                    "score": f"{entry.submission_score:.4f}",
                    "reasoning": entry.reasoning
                })
            
            st.download_button(
                label="📥 Export Ranked Shortlist (CSV)",
                data=csv_buffer.getvalue(),
                file_name="hiresense_shortlist_export.csv",
                mime="text/csv",
                use_container_width=True
            )

        with col_detail:
            st.markdown("### 🔍 Candidate Detail Inspector")
            
            # Select candidate to inspect
            inspect_ids = [entry.candidate_id for entry in top_ranked_entries]
            selected_id = st.selectbox("Select Candidate ID to Inspect details:", inspect_ids)
            
            # Find candidate entry
            selected_entry = next(entry for entry in top_ranked_entries if entry.candidate_id == selected_id)
            
            # Grab candidate context
            ctx = selected_entry.context or {}
            profile_sec = ctx.get("profile") or {}
            signals_sec = ctx.get("redrob_signals") or {}
            score_res: ScoreResult = selected_entry.score_result
            evidence_summary = score_res.evidence_summary

            # Privacy note: name is masked, showing ID
            st.markdown(f"**Inspecting: {selected_id}** (Name masked for privacy)")

            # Create tabs for detail view
            tab_overview, tab_scores, tab_evidence, tab_logistics, tab_trust = st.tabs([
                "📋 Overview", 
                "📊 Scores", 
                "🔬 Tech Evidence", 
                "✈️ Logistics & Behavior", 
                "🛡️ Trust & Flags"
            ])

            with tab_overview:
                st.markdown("#### Evidence-Backed reasoning")
                st.info(selected_entry.reasoning)
                
                col_ov_1, col_ov_2 = st.columns(2)
                with col_ov_1:
                    st.markdown(f"**Headline:** {profile_sec.get('headline') or 'N/A'}")
                    st.markdown(f"**Current Title:** {profile_sec.get('current_title') or 'N/A'}")
                    st.markdown(f"**Experience:** {profile_sec.get('years_of_experience') or 0.0} years")
                with col_ov_2:
                    st.markdown(f"**Current Industry:** {profile_sec.get('current_industry') or 'N/A'}")
                    st.markdown(f"**Location:** {profile_sec.get('location') or 'N/A'}, {profile_sec.get('country') or 'N/A'}")
                    st.markdown(f"**GitHub Activity:** {selected_entry.github_score if selected_entry.github_score >= 0 else 'N/A'}")

            with tab_scores:
                st.markdown("#### Scoring Breakdown")
                
                col_sc_1, col_sc_2 = st.columns(2)
                with col_sc_1:
                    st.write(f"**Technical Core Score (Max 40):** {score_res.technical_core:.4f}")
                    st.write(f"**Experience Quality Score (Max 25):** {score_res.experience_quality:.4f}")
                    st.write(f"**Role Trajectory Score (Max 15):** {score_res.role_trajectory:.4f}")
                with col_sc_2:
                    st.write(f"**Location & Logistics Score (Max 10):** {score_res.location_logistics:.4f}")
                    st.write(f"**Behavioral Fit Score (Max 10):** {score_res.behavioral_fit:.4f}")
                    st.write(f"**Base Score (Sum, Max 100):** {score_res.base_score:.4f}")

                st.markdown("##### Multipliers & Adjustments")
                st.markdown(f"- **Availability Multiplier:** {score_res.availability_multiplier:.2f}x (derived from last active date)")
                st.markdown(f"- **Trust Multiplier:** {score_res.trust_multiplier:.2f}x (derived from verification flags)")
                st.markdown(f"- **Soft Penalty Points:** -{score_res.soft_penalty_points:.1f} (from soft trust issues)")
                st.markdown(f"**Calculated Final Score:** `{score_res.final_score:.4f}`")

            with tab_evidence:
                st.markdown("#### Written Tech Evidence hits (Career Description)")
                direct_ev = evidence_summary.get("direct_evidence", {})
                skills_ev = evidence_summary.get("skills_evidence", {})
                
                # Show in a table
                ev_df = pd.DataFrame({
                    "Feature Family": ["Retrieval / Embeddings", "Ranking & Recommendation", "Vector DB & Hybrid Search", "Evaluation (NDCG/MRR/MAP/AB)", "Python & Pipelines", "Production Scale Deployment"],
                    "Career Description Hits": [
                        str(direct_ev.get("retrieval", 0)),
                        str(direct_ev.get("ranking", 0)),
                        str(direct_ev.get("vector_db", 0)),
                        str(direct_ev.get("evaluation", 0)),
                        str(direct_ev.get("python", 0)),
                        str(direct_ev.get("production", 0))
                    ],
                    "Skills List Hits": [
                        str(skills_ev.get("retrieval", 0)),
                        str(skills_ev.get("ranking", 0)),
                        str(skills_ev.get("vector_db", 0)),
                        str(skills_ev.get("evaluation", 0)),
                        "N/A", "N/A"
                    ]
                })
                st.table(ev_df)

                st.markdown(f"**Strongest Sentence Evidence:**")
                st.caption(selected_entry.strongest_evidence or "No direct sentence evidence extracted.")
                st.markdown(f"**Primary Professional Gap Identified:**")
                st.caption(selected_entry.primary_gap or "No major gaps identified.")

            with tab_logistics:
                st.markdown("#### Candidate Availability & Behavioral Signals")
                
                col_log_1, col_log_2 = st.columns(2)
                with col_log_1:
                    st.write(f"**Notice Period:** {selected_entry.notice_period_days} days")
                    st.write(f"**Open To Work Status:** {'Yes' if signals_sec.get('open_to_work_flag') else 'No'}")
                    st.write(f"**Willing to Relocate:** {'Yes' if signals_sec.get('willing_to_relocate') else 'No'}")
                    st.write(f"**Days Since Active:** {evidence_summary.get('logistics', {}).get('days_since_active', 'Unknown')} days")
                with col_log_2:
                    st.write(f"**Recruiter Response Rate:** {signals_sec.get('recruiter_response_rate', 0.0) * 100:.1f}%")
                    st.write(f"**Average Response Time:** {signals_sec.get('avg_response_time_hours', 'N/A')} hours")
                    st.write(f"**Interview Completion Rate:** {signals_sec.get('interview_completion_rate', 0.0) * 100:.1f}%")
                    st.write(f"**Offer Acceptance Rate:** {signals_sec.get('offer_acceptance_rate', 0.0) * 100:.1f}%")

            with tab_trust:
                st.markdown("#### Trust & Consistency Assessment")
                
                st.markdown(f"**Verification Status Check:**")
                v_email = "✅ Email" if signals_sec.get("verified_email") else "❌ Email"
                v_phone = "✅ Phone" if signals_sec.get("verified_phone") else "❌ Phone"
                v_linkedin = "✅ LinkedIn" if signals_sec.get("linkedin_connected") else "❌ LinkedIn"
                st.markdown(f"- {v_email} | {v_phone} | {v_linkedin}")

                st.markdown("**Hard Trust Flags** (None for eligible shortlist candidates):")
                if score_res.hard_flags:
                    for flag in score_res.hard_flags:
                        st.error(flag)
                else:
                    st.success("None")

                st.markdown("**Soft Trust Flags / Consistency Warnings:**")
                if score_res.soft_flags:
                    for flag in score_res.soft_flags:
                        st.warning(flag)
                else:
                    st.success("None")
