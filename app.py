"""Streamlit dashboard for PitchGuard AI — VC & Fintech Due-Diligence UI."""

from __future__ import annotations

import hashlib
import html
from pathlib import Path

import pandas as pd
import streamlit as st

from src.config import get_settings
from src.pdf_processor import PDFProcessingError
from src.pipeline import analyze_pitch_deck, report_to_json, report_to_markdown

SAMPLE_PDF_PATH = Path(__file__).parent / "sample_output" / "sample_pitch_deck.pdf"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB limit

st.set_page_config(
    page_title="PitchGuard AI | VC Pitch Deck Due Diligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Lightweight CSS-only obsidian glassmorphism, motion graphics & clipping fix
st.html(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
[data-testid="stDeployButton"] { display: none; }

/* Keep header transparent & intact so sidebar toggle works and headings never clip */
header[data-testid="stHeader"] {
    background: transparent !important;
    height: 3rem !important;
}

.block-container {
    padding-top: 2.75rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px;
}

/* Animations */
@keyframes ambientDrift {
    0%   { transform: translate(-6%, -6%) scale(1); opacity: 0.7; }
    50%  { transform: translate(6%, 4%) scale(1.08); opacity: 0.95; }
    100% { transform: translate(-6%, -6%) scale(1); opacity: 0.7; }
}

@keyframes fadeInUp {
    from {
        opacity: 0;
        transform: translateY(12px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@keyframes pulseDot {
    0%, 100% { transform: scale(1); opacity: 1; }
    50%      { transform: scale(1.35); opacity: 0.6; }
}

/* Hero & Page Header with subtle animated ambient glow */
.pg-hero {
    position: relative;
    overflow: hidden;
    background: rgba(17, 24, 39, 0.72);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-top: 2px solid rgba(59, 130, 246, 0.65);
    border-radius: 14px;
    padding: 2rem 2.25rem;
    margin-bottom: 1.5rem;
    animation: fadeInUp 0.4s cubic-bezier(0.4, 0, 0.2, 1) both;
}
.pg-hero::before {
    content: "";
    position: absolute;
    inset: -40%;
    background: radial-gradient(circle at 30% 40%, rgba(59, 130, 246, 0.16), transparent 52%),
                radial-gradient(circle at 75% 60%, rgba(16, 185, 129, 0.12), transparent 50%);
    animation: ambientDrift 14s ease-in-out infinite;
    pointer-events: none;
    z-index: 0;
}
.pg-hero > * {
    position: relative;
    z-index: 1;
}

.pg-brand-title {
    font-size: 1.95rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    margin: 0 0 0.5rem 0;
    background: linear-gradient(90deg, #F9FAFB 0%, #93C5FD 55%, #6EE7B7 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.pg-hero-sub {
    font-size: 0.98rem;
    color: #9CA3AF;
    margin: 0;
    line-height: 1.6;
}

/* Custom section header (avoids Markdown # anchor jump & clipping) */
.pg-section-header {
    position: relative;
    overflow: hidden;
    background: rgba(17, 24, 39, 0.68);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 1rem 1.35rem;
    margin-bottom: 1.15rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.75rem;
}
.pg-section-header::before {
    content: "";
    position: absolute;
    inset: -50%;
    background: radial-gradient(circle at 20% 50%, rgba(59, 130, 246, 0.14), transparent 55%);
    animation: ambientDrift 16s ease-in-out infinite;
    pointer-events: none;
}
.pg-section-title {
    position: relative;
    z-index: 1;
    font-size: 1.3rem;
    font-weight: 700;
    letter-spacing: -0.015em;
    background: linear-gradient(90deg, #F9FAFB 0%, #93C5FD 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.pg-section-meta {
    position: relative;
    z-index: 1;
    font-size: 0.84rem;
    color: #9CA3AF;
}

/* Glassmorphic KPI & Feature Cards */
.pg-kpi-card, .pg-feature-card, .pg-card {
    background: rgba(17, 24, 39, 0.72);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-top: 2px solid rgba(59, 130, 246, 0.42);
    border-radius: 12px;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}
.pg-kpi-card:hover, .pg-feature-card:hover, .pg-card:hover {
    transform: translateY(-3px);
    border-color: rgba(56, 189, 248, 0.45);
    box-shadow: 0 12px 28px -8px rgba(59, 130, 246, 0.22);
}

.pg-kpi-card {
    padding: 1rem 1.15rem;
    animation: fadeInUp 0.42s cubic-bezier(0.4, 0, 0.2, 1) both;
}
.pg-delay-1 { animation-delay: 0.05s; }
.pg-delay-2 { animation-delay: 0.10s; }
.pg-delay-3 { animation-delay: 0.15s; }
.pg-delay-4 { animation-delay: 0.20s; }

.pg-feature-card {
    padding: 1.25rem 1.35rem;
    height: 100%;
    animation: fadeInUp 0.42s cubic-bezier(0.4, 0, 0.2, 1) both;
}
.pg-feature-title {
    font-size: 1.02rem;
    font-weight: 600;
    color: #F9FAFB;
    margin: 0 0 0.45rem 0;
}
.pg-feature-desc {
    font-size: 0.89rem;
    color: #9CA3AF;
    margin: 0;
    line-height: 1.55;
}

.pg-kpi-label {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #9CA3AF;
    margin-bottom: 0.35rem;
}
.pg-kpi-value {
    font-size: 1.45rem;
    font-weight: 700;
    color: #F9FAFB;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.pg-kpi-sub {
    font-size: 0.79rem;
    color: #9CA3AF;
    margin-top: 0.28rem;
}

/* Inconsistency Cards */
.pg-card {
    padding: 1.15rem 1.3rem;
    margin-bottom: 0.95rem;
    animation: fadeInUp 0.4s cubic-bezier(0.4, 0, 0.2, 1) both;
}

.pg-badge {
    display: inline-block;
    padding: 0.18rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.73rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    vertical-align: middle;
}
.pg-badge-HIGH {
    background: rgba(239, 68, 68, 0.16);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.45);
}
.pg-badge-MEDIUM {
    background: rgba(245, 158, 11, 0.16);
    color: #FCD34D;
    border: 1px solid rgba(245, 158, 11, 0.45);
}
.pg-badge-LOW {
    background: rgba(59, 130, 246, 0.16);
    color: #93C5FD;
    border: 1px solid rgba(59, 130, 246, 0.45);
}

.pg-page-chip {
    display: inline-block;
    padding: 0.14rem 0.55rem;
    margin-right: 0.35rem;
    margin-top: 0.25rem;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 600;
    background: rgba(255, 255, 255, 0.06);
    color: #D1D5DB;
    border: 1px solid rgba(255, 255, 255, 0.1);
}

.pg-inc-header {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    flex-wrap: wrap;
    margin-bottom: 0.5rem;
}
.pg-inc-title {
    font-size: 1.02rem;
    font-weight: 600;
    color: #F9FAFB;
}
.pg-inc-summary {
    font-size: 0.93rem;
    color: #E5E7EB;
    margin: 0.4rem 0 0.55rem 0;
    line-height: 1.55;
}
.pg-inc-note {
    font-size: 0.85rem;
    color: #9CA3AF;
    background: rgba(255, 255, 255, 0.03);
    border-left: 3px solid #3B82F6;
    padding: 0.55rem 0.8rem;
    border-radius: 0 6px 6px 0;
    margin-top: 0.6rem;
    line-height: 1.45;
}

/* Sidebar Live Status Pill + Pulsing Dot */
.pg-status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.22rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
}
.pg-status-gemini {
    background: rgba(16, 185, 129, 0.14);
    color: #6EE7B7;
    border: 1px solid rgba(16, 185, 129, 0.35);
}
.pg-status-local {
    background: rgba(245, 158, 11, 0.14);
    color: #FCD34D;
    border: 1px solid rgba(245, 158, 11, 0.35);
}
.pg-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    animation: pulseDot 2s ease-in-out infinite;
}
.pg-dot-green { background: #10B981; box-shadow: 0 0 6px #10B981; }
.pg-dot-amber { background: #F59E0B; box-shadow: 0 0 6px #F59E0B; }

/* Pill-styled Tabs & Polished Download Buttons */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem;
    background: rgba(17, 24, 39, 0.55);
    padding: 0.35rem;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.07);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    padding: 0.45rem 0.95rem;
    font-weight: 500;
    transition: all 0.2s ease;
}
.stTabs [aria-selected="true"] {
    background: rgba(59, 130, 246, 0.2) !important;
    color: #93C5FD !important;
}

[data-testid="stDownloadButton"] button {
    border: 1px solid rgba(59, 130, 246, 0.35) !important;
    background: rgba(17, 24, 39, 0.8) !important;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
}
[data-testid="stDownloadButton"] button:hover {
    transform: translateY(-2px);
    border-color: rgba(56, 189, 248, 0.65) !important;
    box-shadow: 0 8px 20px -6px rgba(59, 130, 246, 0.3) !important;
}
</style>
"""
)

settings = get_settings()

# Initialize session state cleanly
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []
if "pending_question" not in st.session_state:
    st.session_state["pending_question"] = None


def _validate_pdf_upload(name: str, raw_bytes: bytes) -> str | None:
    """Validate upload size (<= 20 MB) and PDF magic header. Returns error message or None."""
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        return (
            f"File `{name}` exceeds the 20 MB upload limit "
            f"({len(raw_bytes) / (1024 * 1024):.1f} MB). Please upload a smaller PDF."
        )
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        return f"File `{name}` is not a valid PDF (missing `%PDF-` header)."
    return None


def _set_active_pdf(name: str, raw_bytes: bytes, force_local_flag: bool) -> None:
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    new_key = (name, digest, force_local_flag)
    if st.session_state.get("active_key") != new_key:
        st.session_state["active_key"] = new_key
        st.session_state["active_pdf"] = (name, raw_bytes, force_local_flag)
        st.session_state["chat_history"] = []
        st.session_state["pending_question"] = None
        st.session_state.pop("analysis_bundle", None)


with st.sidebar:
    st.markdown("### 🛡️ PitchGuard AI")
    st.caption("Automated VC pitch deck verification & due-diligence copilot.")
    st.divider()

    uploaded_file = st.file_uploader(
        "Upload pitch deck (PDF, max 20 MB)",
        type=["pdf"],
        help="Upload a startup pitch deck PDF to extract metrics and detect cross-slide discrepancies.",
    )
    use_sample = st.button(
        "Load Sample Deck (NovaPulse AI)",
        type="primary",
        width="stretch",
        icon=":material/description:",
        disabled=not SAMPLE_PDF_PATH.exists(),
        help="Loads the built-in fictional NovaPulse AI deck with deliberate metric discrepancies.",
    )

    st.divider()
    force_local = st.toggle(
        "Force local deterministic fallback",
        value=not settings.has_gemini_key,
        help="Uses local regex & context parsing instead of calling the Google Gemini API.",
    )

    if settings.has_gemini_key and not force_local:
        mode_html = (
            '<span class="pg-status-pill pg-status-gemini">'
            '<span class="pg-dot pg-dot-green"></span>'
            f"Gemini API · {html.escape(settings.gemini_model)}"
            "</span>"
        )
    else:
        mode_html = (
            '<span class="pg-status-pill pg-status-local">'
            '<span class="pg-dot pg-dot-amber"></span>'
            "Local Fallback"
            "</span>"
        )

    st.markdown("**Runtime Status**")
    st.html(
        f"""
        <div style="display:flex; flex-direction:column; gap:0.45rem; margin-top:0.25rem;">
            <div><span style="color:#9CA3AF; font-size:0.8rem;">Extraction:</span> {mode_html}</div>
            <div><span style="color:#9CA3AF; font-size:0.8rem;">Embeddings:</span>
                <code style="font-size:0.8rem; color:#E5E7EB;">{html.escape(settings.embedding_provider)}</code>
            </div>
        </div>
        """
    )

upload_validation_error: str | None = None
if uploaded_file is not None:
    raw_upload = uploaded_file.getvalue()
    upload_validation_error = _validate_pdf_upload(uploaded_file.name, raw_upload)
    if upload_validation_error is None:
        _set_active_pdf(uploaded_file.name, raw_upload, force_local)
elif use_sample and SAMPLE_PDF_PATH.exists():
    _set_active_pdf(SAMPLE_PDF_PATH.name, SAMPLE_PDF_PATH.read_bytes(), force_local)
elif "active_pdf" in st.session_state:
    prev_name, prev_bytes, prev_force = st.session_state["active_pdf"]
    if prev_force != force_local:
        _set_active_pdf(prev_name, prev_bytes, force_local)

if upload_validation_error:
    st.warning(upload_validation_error, title="Invalid Upload")


# Landing State (no deck loaded yet)
if "active_pdf" not in st.session_state:
    st.html(
        """
        <div class="pg-hero">
            <div class="pg-brand-title">🛡️ PitchGuard AI — Startup Pitch Deck Analyzer</div>
            <p class="pg-hero-sub">
                Accelerate first-pass investment due diligence. Upload a startup pitch deck PDF to extract
                structured financial metrics, surface cross-slide discrepancies with page citations, and
                interrogate the deck using FAISS-backed RAG.
            </p>
        </div>
        """
    )

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        st.html(
            """
            <div class="pg-feature-card pg-delay-1">
                <div class="pg-feature-title">1. Structured Metric Extraction</div>
                <p class="pg-feature-desc">
                    Parses revenue, ARR/MRR, user counts, growth rates, funding ask, valuation, and CAC/LTV
                    with exact supporting quotes and source page numbers.
                </p>
            </div>
            """
        )
    with c2:
        st.html(
            """
            <div class="pg-feature-card pg-delay-2">
                <div class="pg-feature-title">2. Cross-Slide Verification</div>
                <p class="pg-feature-desc">
                    Flags conflicting figures, annualized MRR vs. ARR gaps, reporting-period mismatches, and
                    ambiguous claims with severity labels and verification context.
                </p>
            </div>
            """
        )
    with c3:
        st.html(
            """
            <div class="pg-feature-card pg-delay-3">
                <div class="pg-feature-title">3. Grounded RAG Q&amp;A</div>
                <p class="pg-feature-desc">
                    Indexes every slide into FAISS for similarity retrieval so analysts can ask follow-up
                    questions and inspect exact page citations.
                </p>
            </div>
            """
        )

    st.write("")
    st.info(
        "Upload a PDF pitch deck in the left sidebar or click **Load Sample Deck (NovaPulse AI)** to begin.",
        title="Ready to analyze",
    )
    st.stop()


# Run / retrieve cached analysis for active PDF
active_name, active_bytes, active_force_local = st.session_state["active_pdf"]

if "analysis_bundle" not in st.session_state:
    try:
        with st.spinner(f"Analyzing `{active_name}`..."):
            st.session_state["analysis_bundle"] = analyze_pitch_deck(
                active_bytes,
                filename=active_name,
                settings=settings,
                force_local=active_force_local,
                build_rag=True,
            )
    except PDFProcessingError:
        st.error(
            "The uploaded PDF could not be parsed. Please ensure it is a valid, uncorrupted PDF document.",
            title="PDF Processing Error",
        )
        st.stop()
    except Exception:
        st.error(
            "An unexpected error occurred while analyzing this document. Please try again or switch to local fallback mode.",
            title="Analysis Error",
        )
        st.stop()

report, document, rag = st.session_state["analysis_bundle"]

# Top Section Header (custom div, no Markdown # anchor jump)
high_cnt = sum(1 for i in report.inconsistencies if i.severity == "HIGH")
med_cnt = sum(1 for i in report.inconsistencies if i.severity == "MEDIUM")
low_cnt = sum(1 for i in report.inconsistencies if i.severity == "LOW")
total_flags = len(report.inconsistencies)
company_display = html.escape(report.extraction.company_name or "Not detected")
file_display = html.escape(report.filename)
mode_display = html.escape(report.extraction.extraction_mode)

st.html(
    f"""
    <div class="pg-section-header">
        <div class="pg-section-title">🛡️ Due Diligence Summary — {company_display}</div>
        <div class="pg-section-meta">Document: <code>{file_display}</code> · {report.total_pages} slides</div>
    </div>
    """
)

# Top KPI Strip (4 staggered glassmorphic cards)
k1, k2, k3, k4 = st.columns(4, gap="medium")
with k1:
    st.html(
        f"""
        <div class="pg-kpi-card pg-delay-1">
            <div class="pg-kpi-label">Company Name</div>
            <div class="pg-kpi-value" title="{company_display}">{company_display}</div>
            <div class="pg-kpi-sub">Source: {file_display}</div>
        </div>
        """
    )
with k2:
    st.html(
        f"""
        <div class="pg-kpi-card pg-delay-2">
            <div class="pg-kpi-label">Metrics Extracted</div>
            <div class="pg-kpi-value">{len(report.extraction.metrics)}</div>
            <div class="pg-kpi-sub">Mode: {mode_display}</div>
        </div>
        """
    )
with k3:
    st.html(
        f"""
        <div class="pg-kpi-card pg-delay-3">
            <div class="pg-kpi-label">Flags Detected</div>
            <div class="pg-kpi-value">{total_flags}</div>
            <div class="pg-kpi-sub">{high_cnt} HIGH · {med_cnt} MED · {low_cnt} LOW</div>
        </div>
        """
    )
with k4:
    st.html(
        f"""
        <div class="pg-kpi-card pg-delay-4">
            <div class="pg-kpi-label">Pages Analyzed</div>
            <div class="pg-kpi-value">{report.total_pages}</div>
            <div class="pg-kpi-sub">FAISS chunks: {len(rag.chunks) if rag else 0}</div>
        </div>
        """
    )

st.write("")

# Tabbed Main Workspace
tab_inc, tab_metrics, tab_rag, tab_viewer = st.tabs(
    [
        "⚠️ Inconsistency Report",
        "📊 Extracted Metrics",
        "💬 Ask PitchGuard (RAG Q&A)",
        "📄 Slide Viewer & Export",
    ]
)

# --- Tab 1: Inconsistency Report ---
with tab_inc:
    st.caption(
        "Flagged discrepancies highlight differences or missing context across slides that require "
        "founder clarification. Differences do not imply fraud."
    )

    if not report.inconsistencies:
        st.success(
            "All extracted financial and business metrics appear consistent across slides.",
            title="No inconsistencies detected",
        )
    else:
        selected_severities = st.pills(
            "Filter by severity",
            options=["HIGH", "MEDIUM", "LOW"],
            default=["HIGH", "MEDIUM", "LOW"],
            selection_mode="multi",
        )
        active_severities = set(selected_severities or [])
        filtered_inc = [
            inc for inc in report.inconsistencies if inc.severity in active_severities
        ]

        if not filtered_inc:
            st.info("No findings match the selected severity filter.")
        else:
            for idx, inc in enumerate(filtered_inc):
                sev = html.escape(inc.severity)
                inc_id = html.escape(inc.id)
                cat = html.escape(inc.category)
                summary = html.escape(inc.summary)
                explanation = html.escape(inc.explanation)
                delay_cls = f"pg-delay-{(idx % 4) + 1}"
                chips_html = "".join(
                    f'<span class="pg-page-chip">Page {int(p)}</span>'
                    for p in inc.source_pages
                )
                values_rows = ""
                if inc.conflicting_values:
                    items_html = []
                    for cv in inc.conflicting_values:
                        pg = html.escape(str(cv.get("source_page", "?")))
                        val = html.escape(str(cv.get("value", "N/A")))
                        period = html.escape(str(cv.get("reporting_period", "Unspecified")))
                        quote = html.escape(str(cv.get("supporting_text", "")))
                        items_html.append(
                            f'<li style="margin-bottom:0.25rem;">'
                            f'<strong style="color:#E5E7EB;">Page {pg}</strong> · '
                            f'<code style="color:#93C5FD;">{val}</code> '
                            f'<span style="color:#9CA3AF;">({period})</span> — '
                            f'<span style="color:#D1D5DB;">"{quote}"</span>'
                            f"</li>"
                        )
                    values_rows = (
                        '<ul style="margin:0.55rem 0 0.2rem 1.15rem; padding:0; font-size:0.86rem;">'
                        + "".join(items_html)
                        + "</ul>"
                    )

                st.html(
                    f"""
                    <div class="pg-card {delay_cls}">
                        <div class="pg-inc-header">
                            <span class="pg-badge pg-badge-{sev}">{sev}</span>
                            <span class="pg-inc-title">{inc_id} · {cat}</span>
                        </div>
                        <div>{chips_html}</div>
                        <div class="pg-inc-summary">{summary}</div>
                        {values_rows}
                        <div class="pg-inc-note">
                            <strong>Why verification is needed:</strong> {explanation}
                        </div>
                    </div>
                    """
                )

# --- Tab 2: Extracted Metrics ---
with tab_metrics:
    if report.extraction.notes:
        for note in report.extraction.notes:
            st.caption(f"ℹ️ {html.escape(note)}")

    if not report.extraction.metrics:
        st.warning("No structured metrics were extracted from this PDF.")
    else:
        all_categories = sorted({m.category for m in report.extraction.metrics})
        f1, f2 = st.columns([2, 2], vertical_alignment="bottom")
        with f1:
            search_query = st.text_input(
                "Search metrics or supporting text",
                placeholder="Filter by value, quote, or metric name...",
            )
        with f2:
            selected_cats = st.multiselect(
                "Filter by category",
                options=all_categories,
                default=all_categories,
            )

        q_lower = search_query.strip().lower()
        filtered_metrics = [
            m
            for m in report.extraction.metrics
            if m.category in selected_cats
            and (
                not q_lower
                or q_lower in m.metric_name.lower()
                or q_lower in str(m.value or "").lower()
                or q_lower in m.supporting_text.lower()
                or q_lower in (m.reporting_period or "").lower()
            )
        ]

        if not filtered_metrics:
            st.info("No metrics match the current search and category filters.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "Metric": m.metric_name,
                        "Value": str(m.value) if m.value is not None else "N/A",
                        "Unit/Currency": m.unit_currency or "—",
                        "Period": m.reporting_period or "Unspecified",
                        "Page": m.source_page,
                        "Supporting Text": m.supporting_text,
                    }
                    for m in filtered_metrics
                ]
            )
            st.dataframe(df, width="stretch", hide_index=True)

# --- Tab 3: Ask PitchGuard (RAG Q&A) ---
with tab_rag:
    if rag is None or not rag.chunks:
        st.warning("No text chunks were indexed in FAISS for this document.")
    else:
        st.caption(
            f"Indexed **{len(rag.chunks)}** slide chunks into FAISS (`{html.escape(rag.embedder.active_provider)}`)."
        )

        starter_questions = [
            "What is the funding ask?",
            "Are there revenue conflicts?",
            "What are the user numbers?",
        ]
        b1, b2, b3 = st.columns(3)
        for idx, (col, sq) in enumerate(zip([b1, b2, b3], starter_questions)):
            with col:
                if st.button(sq, key=f"starter_q_{idx}", width="stretch"):
                    st.session_state["pending_question"] = sq

        def _render_sources(sources: list) -> None:
            if not sources:
                return
            pages = sorted({int(s.source_page) for s in sources})
            chips = "".join(
                f'<span class="pg-page-chip">Page {p}</span>' for p in pages
            )
            st.html(
                f'<div style="margin-top:0.35rem;"><span style="color:#9CA3AF; font-size:0.8rem;">Sources:</span> {chips}</div>'
            )
            with st.expander("Inspect retrieved slide excerpts"):
                for src in sources:
                    st.markdown(
                        f"**Page {int(src.source_page)}** · Chunk #{int(src.chunk_id)} · Similarity `{src.score:.4f}`"
                    )
                    st.text(src.text)

        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                st.text(msg["content"]) if msg["role"] == "user" else st.markdown(msg["content"])
                if msg["role"] == "assistant" and msg.get("sources"):
                    _render_sources(msg["sources"])

        user_prompt = st.chat_input("Ask a question about this pitch deck...")
        active_question = user_prompt or st.session_state.pop("pending_question", None)

        if active_question:
            st.session_state["chat_history"].append(
                {"role": "user", "content": active_question}
            )
            with st.chat_message("user"):
                st.text(active_question)

            ans = rag.answer_question(
                active_question, force_local=active_force_local
            )
            st.session_state["chat_history"].append(
                {
                    "role": "assistant",
                    "content": ans.answer,
                    "sources": ans.sources,
                    "mode": ans.answer_mode,
                }
            )
            with st.chat_message("assistant"):
                st.markdown(ans.answer)
                _render_sources(ans.sources)

# --- Tab 4: Slide Viewer & Export ---
with tab_viewer:
    st.subheader("Export Due-Diligence Reports")
    dl1, dl2 = st.columns(2, gap="medium")
    with dl1:
        st.download_button(
            label="Download JSON Metrics Report",
            data=report_to_json(report),
            file_name=f"{Path(active_name).stem}_metrics.json",
            mime="application/json",
            icon=":material/download:",
            width="stretch",
        )
    with dl2:
        st.download_button(
            label="Download Markdown Analysis Report",
            data=report_to_markdown(report),
            file_name=f"{Path(active_name).stem}_analysis.md",
            mime="text/markdown",
            icon=":material/description:",
            width="stretch",
        )

    st.divider()
    st.subheader("Page-by-Page Extracted Slide Text")
    for warn in report.document_warnings:
        st.warning(warn)

    for page in document.pages:
        ocr_badge = " · [OCR]" if page.is_scanned_ocr else ""
        with st.expander(
            f"Page {page.page_number}{ocr_badge} ({page.char_count} chars)"
        ):
            if page.ocr_note:
                st.caption(page.ocr_note)
            st.text(page.text or "(No text extracted)")
