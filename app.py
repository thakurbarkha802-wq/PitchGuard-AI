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

settings = get_settings()

# Initialize session state cleanly
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []
if "pending_question" not in st.session_state:
    st.session_state["pending_question"] = None
if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False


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


def _render_notice(text: str, kind: str = "info", title: str | None = None) -> None:
    """Render a theme-adaptive notice box using CSS variables (never white-on-white)."""
    accent_map = {
        "warning": ("#F59E0B", "⚠️"),
        "info": ("#3B82F6", "ℹ️"),
        "error": ("#EF4444", "⛔"),
        "success": ("#10B981", "✅"),
    }
    border_color, icon = accent_map.get(kind, ("#3B82F6", "ℹ️"))
    title_html = (
        f'<div style="font-size: 0.94rem; font-weight: 600; color: var(--pg-text); margin-bottom: 0.2rem;">'
        f"{icon} {html.escape(title)}</div>"
        if title
        else ""
    )
    body_prefix = "" if title else f"{icon} "
    st.html(
        f"""
        <div style="
            background: var(--pg-card-bg);
            backdrop-filter: blur(var(--pg-card-blur));
            -webkit-backdrop-filter: blur(var(--pg-card-blur));
            border: 1px solid var(--pg-card-border);
            border-left: 4px solid {border_color};
            box-shadow: var(--pg-card-shadow);
            border-radius: 10px;
            padding: 0.85rem 1.1rem;
            margin: 0.4rem 0;
            color: var(--pg-text);
            font-size: 0.9rem;
            line-height: 1.5;
        ">
            {title_html}
            <div style="color: var(--pg-text);">{body_prefix}{html.escape(text)}</div>
        </div>
        """
    )


with st.sidebar:
    st.markdown("### 🛡️ PitchGuard AI")
    st.caption("Automated VC pitch deck verification & due-diligence copilot.")

    dark_mode = st.toggle(
        "Dark Mode",
        key="dark_mode",
        help="Switch between frosted off-white Light theme and obsidian Dark theme.",
    )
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
            <div><span class="pg-muted-label">Extraction:</span> {mode_html}</div>
            <div><span class="pg-muted-label">Embeddings:</span>
                <code class="pg-inline-code">{html.escape(settings.embedding_provider)}</code>
            </div>
        </div>
        """
    )


# Dynamic CSS Theme Variables (Light Frosted Blue default vs Obsidian Dark)
if dark_mode:
    theme_vars = """
    :root {
        --pg-bg: #070B14;
        --pg-sidebar-bg: rgba(17, 24, 39, 0.94);
        --pg-sidebar-border: rgba(255, 255, 255, 0.08);
        --pg-card-bg: rgba(17, 24, 39, 0.72);
        --pg-card-blur: 14px;
        --pg-card-border: rgba(255, 255, 255, 0.08);
        --pg-card-top: rgba(59, 130, 246, 0.52);
        --pg-card-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        --pg-card-hover-border: rgba(56, 189, 248, 0.45);
        --pg-card-hover-shadow: 0 12px 28px -8px rgba(59, 130, 246, 0.24);
        --pg-text: #F9FAFB;
        --pg-text-secondary: #E5E7EB;
        --pg-muted: #9CA3AF;
        --pg-note-bg: rgba(255, 255, 255, 0.03);
        --pg-chip-bg: rgba(255, 255, 255, 0.06);
        --pg-chip-text: #D1D5DB;
        --pg-chip-border: rgba(255, 255, 255, 0.12);
        --pg-brand-grad: linear-gradient(90deg, #F9FAFB 0%, #93C5FD 55%, #6EE7B7 100%);
        --pg-sec-grad: linear-gradient(90deg, #F9FAFB 0%, #93C5FD 100%);
        --pg-orb-1: rgba(59, 130, 246, 0.18);
        --pg-orb-2: rgba(16, 185, 129, 0.12);
        --pg-high-bg: rgba(239, 68, 68, 0.16);
        --pg-high-text: #FCA5A5;
        --pg-high-border: rgba(239, 68, 68, 0.45);
        --pg-med-bg: rgba(245, 158, 11, 0.16);
        --pg-med-text: #FCD34D;
        --pg-med-border: rgba(245, 158, 11, 0.45);
        --pg-low-bg: rgba(59, 130, 246, 0.16);
        --pg-low-text: #93C5FD;
        --pg-low-border: rgba(59, 130, 246, 0.45);
        --pg-gemini-bg: rgba(16, 185, 129, 0.14);
        --pg-gemini-text: #6EE7B7;
        --pg-gemini-border: rgba(16, 185, 129, 0.35);
        --pg-local-bg: rgba(245, 158, 11, 0.14);
        --pg-local-text: #FCD34D;
        --pg-local-border: rgba(245, 158, 11, 0.35);
        --pg-tab-bg: rgba(17, 24, 39, 0.55);
        --pg-tab-active-bg: rgba(59, 130, 246, 0.22);
        --pg-tab-active-text: #93C5FD;
        --pg-dl-bg: rgba(17, 24, 39, 0.8);
        --pg-dl-border: rgba(59, 130, 246, 0.35);
        --pg-dl-text: #F9FAFB;
        --pg-code-color: #93C5FD;
        --pg-surface-elem: rgba(17, 24, 39, 0.72);
        --pg-surface-subtle: rgba(15, 23, 42, 0.92);
    }
    """
    dark_widget_overrides = """
/* Dark Mode Native Widget Overrides (when base="light" in config.toml) */
[data-testid="stFileUploaderDropzone"] {
    background-color: #111827 !important;
    border: 1px dashed rgba(148, 163, 184, 0.35) !important;
    color: #E2E8F0 !important;
}
[data-testid="stFileUploaderDropzone"] * {
    color: #E2E8F0 !important;
}
[data-testid="stFileUploaderDropzone"] button {
    background-color: #1E293B !important;
    color: #F8FAFC !important;
    border: 1px solid rgba(148, 163, 184, 0.3) !important;
}
[data-testid="stFileUploader"] section + div,
[data-testid="stFileUploader"] ul li,
[data-testid="stFileUploaderFile"] {
    background: #1E293B !important;
    color: #F8FAFC !important;
    border: 1px solid rgba(148, 163, 184, 0.3) !important;
    border-radius: 8px !important;
}
[data-testid="stFileUploader"] ul li *,
[data-testid="stFileUploaderFile"] *,
[data-testid="stFileUploaderFileName"],
[data-testid="stFileUploaderFileData"] {
    color: #F8FAFC !important;
    background-color: transparent !important;
}
[data-testid="stFileUploader"] section + div small,
[data-testid="stFileUploaderFile"] small,
[data-testid="stFileUploaderFileData"] small {
    color: #94A3B8 !important;
}

[data-testid="stAlert"],
.stAlert {
    background-color: rgba(30, 41, 59, 0.85) !important;
    border: 1px solid rgba(59, 130, 246, 0.3) !important;
    color: #F1F5F9 !important;
    border-radius: 10px !important;
}
[data-testid="stAlert"] p,
[data-testid="stAlert"] div,
[data-testid="stAlert"] span,
[data-testid="stAlert"] strong,
.stAlert p,
.stAlert div,
.stAlert span,
.stAlert strong {
    color: #F1F5F9 !important;
}

[data-testid="stExpander"] {
    background-color: #111827 !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary:hover,
[data-testid="stExpander"] summary:focus,
[data-testid="stExpander"] summary[aria-expanded="true"] {
    background-color: #1E293B !important;
    color: #F8FAFC !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary * {
    color: #F8FAFC !important;
}
[data-testid="stExpanderDetails"],
[data-testid="stExpander"] [data-testid="stExpanderDetails"] {
    background-color: #0F172A !important;
    color: #E2E8F0 !important;
}
[data-testid="stExpanderDetails"] pre,
[data-testid="stExpanderDetails"] code,
[data-testid="stExpanderDetails"] p,
[data-testid="stExpanderDetails"] div {
    color: #E2E8F0 !important;
}

[data-testid="stChatMessage"] {
    background-color: #111827 !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    color: #F1F5F9 !important;
}
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] div,
[data-testid="stChatMessage"] span,
[data-testid="stChatMessage"] pre,
[data-testid="stChatMessage"] code {
    color: #F1F5F9 !important;
}
[data-testid="stChatInput"],
[data-testid="stChatInput"] > div,
[data-testid="stChatInput"] textarea {
    background-color: #0F172A !important;
    color: #F8FAFC !important;
    border-color: rgba(148, 163, 184, 0.25) !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: #94A3B8 !important;
}

[data-testid="stTextInput"] div[data-baseweb="input"],
[data-testid="stTextInput"] input {
    background-color: #0F172A !important;
    color: #F8FAFC !important;
    border-color: rgba(148, 163, 184, 0.25) !important;
}
[data-testid="stTextInput"] input::placeholder {
    color: #94A3B8 !important;
}

[data-testid="stMultiSelect"] div[data-baseweb="select"] > div {
    background-color: #111827 !important;
    color: #F8FAFC !important;
    border-color: rgba(148, 163, 184, 0.28) !important;
}
[data-testid="stMultiSelect"] span[data-baseweb="tag"] {
    background-color: #1E293B !important;
    color: #F8FAFC !important;
}

[data-testid="stPills"] button {
    background-color: #111827 !important;
    color: #E2E8F0 !important;
    border-color: rgba(148, 163, 184, 0.25) !important;
}

[data-testid="stDownloadButton"] button,
[data-testid="stButton"] button:not([kind="primary"]) {
    background-color: #111827 !important;
    color: #F8FAFC !important;
    border: 1px solid rgba(59, 130, 246, 0.35) !important;
}

[data-testid="stDataFrame"] {
    background-color: #111827 !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
}

[data-testid="stAppViewContainer"] code,
[data-testid="stAppViewContainer"] pre:not(.pg-slide-pre) {
    background: rgba(59, 130, 246, 0.16) !important;
    color: #93C5FD !important;
    border: 1px solid rgba(59, 130, 246, 0.28) !important;
    border-radius: 6px !important;
    padding: 0.1rem 0.4rem !important;
}
"""
else:
    dark_widget_overrides = ""
    theme_vars = """
    :root {
        --pg-bg: #F8FAFC;
        --pg-sidebar-bg: rgba(239, 246, 255, 0.88);
        --pg-sidebar-border: rgba(59, 130, 246, 0.14);
        --pg-card-bg: rgba(255, 255, 255, 0.68);
        --pg-card-blur: 18px;
        --pg-card-border: rgba(59, 130, 246, 0.16);
        --pg-card-top: rgba(37, 99, 235, 0.55);
        --pg-card-shadow: 0 8px 30px rgba(37, 99, 235, 0.06);
        --pg-card-hover-border: rgba(37, 99, 235, 0.42);
        --pg-card-hover-shadow: 0 14px 32px -8px rgba(37, 99, 235, 0.16);
        --pg-text: #0F172A;
        --pg-text-secondary: #1E293B;
        --pg-muted: #475569;
        --pg-note-bg: rgba(239, 246, 255, 0.75);
        --pg-chip-bg: rgba(239, 246, 255, 0.95);
        --pg-chip-text: #1E3A8A;
        --pg-chip-border: rgba(59, 130, 246, 0.24);
        --pg-brand-grad: linear-gradient(90deg, #0F172A 0%, #1D4ED8 55%, #0284C7 100%);
        --pg-sec-grad: linear-gradient(90deg, #0F172A 0%, #2563EB 100%);
        --pg-orb-1: rgba(96, 165, 250, 0.22);
        --pg-orb-2: rgba(147, 197, 253, 0.28);
        --pg-high-bg: #FEE2E2;
        --pg-high-text: #B91C1C;
        --pg-high-border: rgba(220, 38, 38, 0.28);
        --pg-med-bg: #FEF3C7;
        --pg-med-text: #B45309;
        --pg-med-border: rgba(217, 119, 6, 0.28);
        --pg-low-bg: #DBEAFE;
        --pg-low-text: #1D4ED8;
        --pg-low-border: rgba(37, 99, 235, 0.28);
        --pg-gemini-bg: #D1FAE5;
        --pg-gemini-text: #047857;
        --pg-gemini-border: rgba(5, 150, 105, 0.28);
        --pg-local-bg: #FEF3C7;
        --pg-local-text: #B45309;
        --pg-local-border: rgba(217, 119, 6, 0.28);
        --pg-tab-bg: rgba(239, 246, 255, 0.85);
        --pg-tab-active-bg: rgba(37, 99, 235, 0.14);
        --pg-tab-active-text: #1D4ED8;
        --pg-dl-bg: rgba(255, 255, 255, 0.84);
        --pg-dl-border: rgba(37, 99, 235, 0.28);
        --pg-dl-text: #0F172A;
        --pg-code-color: #1D4ED8;
        --pg-surface-elem: rgba(255, 255, 255, 0.72);
        --pg-surface-subtle: rgba(241, 245, 249, 0.85);
    }
    """

st.html(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

{theme_vars}

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}}

#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
[data-testid="stDeployButton"] {{ display: none; }}

/* Keep header transparent & intact so sidebar toggle works and headings never clip */
header[data-testid="stHeader"] {{
    background: transparent !important;
    height: 3rem !important;
}}

/* App Canvas with Frosted Blurred Ambient Orbs */
[data-testid="stAppViewContainer"] {{
    background-color: var(--pg-bg) !important;
    color: var(--pg-text) !important;
    position: relative;
}}
[data-testid="stAppViewContainer"]::before {{
    content: "";
    position: fixed;
    top: -12%;
    left: 12%;
    width: 48vw;
    height: 48vw;
    max-width: 680px;
    max-height: 680px;
    border-radius: 50%;
    background: radial-gradient(circle, var(--pg-orb-1) 0%, transparent 70%);
    filter: blur(70px);
    animation: ambientDrift 18s ease-in-out infinite;
    pointer-events: none;
    z-index: 0;
}}
[data-testid="stAppViewContainer"]::after {{
    content: "";
    position: fixed;
    bottom: -15%;
    right: 6%;
    width: 44vw;
    height: 44vw;
    max-width: 620px;
    max-height: 620px;
    border-radius: 50%;
    background: radial-gradient(circle, var(--pg-orb-2) 0%, transparent 70%);
    filter: blur(70px);
    animation: ambientDrift 22s ease-in-out infinite reverse;
    pointer-events: none;
    z-index: 0;
}}

/* Sidebar Theme */
[data-testid="stSidebar"] {{
    background-color: var(--pg-sidebar-bg) !important;
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border-right: 1px solid var(--pg-sidebar-border) !important;
}}
[data-testid="stSidebar"] * {{
    color: var(--pg-text);
}}

/* Native Streamlit Text & Widget Contrast */
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] .stMarkdown,
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3 {{
    color: var(--pg-text);
}}
[data-testid="stCaptionContainer"] p {{
    color: var(--pg-muted) !important;
}}
[data-testid="stExpander"] {{
    background: var(--pg-surface-elem) !important;
    border: 1px solid var(--pg-card-border) !important;
    border-radius: 10px !important;
}}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {{
    color: var(--pg-text) !important;
}}
[data-testid="stChatMessage"] {{
    background: var(--pg-surface-elem) !important;
    border: 1px solid var(--pg-card-border) !important;
    border-radius: 12px !important;
    backdrop-filter: blur(12px);
}}

.block-container {{
    padding-top: 2.75rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px;
    position: relative;
    z-index: 1;
}}

/* Animations */
@keyframes ambientDrift {{
    0%   {{ transform: translate(-4%, -4%) scale(1); }}
    50%  {{ transform: translate(5%, 4%) scale(1.07); }}
    100% {{ transform: translate(-4%, -4%) scale(1); }}
}}

@keyframes fadeInUp {{
    from {{
        opacity: 0;
        transform: translateY(12px);
    }}
    to {{
        opacity: 1;
        transform: translateY(0);
    }}
}}

@keyframes pulseDot {{
    0%, 100% {{ transform: scale(1); opacity: 1; }}
    50%      {{ transform: scale(1.35); opacity: 0.6; }}
}}

/* Hero & Custom Section Header */
.pg-hero {{
    position: relative;
    overflow: hidden;
    background: var(--pg-card-bg);
    backdrop-filter: blur(var(--pg-card-blur));
    -webkit-backdrop-filter: blur(var(--pg-card-blur));
    border: 1px solid var(--pg-card-border);
    border-top: 2px solid var(--pg-card-top);
    box-shadow: var(--pg-card-shadow);
    border-radius: 14px;
    padding: 2rem 2.25rem;
    margin-bottom: 1.5rem;
    animation: fadeInUp 0.4s cubic-bezier(0.4, 0, 0.2, 1) both;
}}
.pg-brand-title {{
    font-size: 1.95rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    margin: 0 0 0.5rem 0;
    background: var(--pg-brand-grad);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}
.pg-hero-sub {{
    font-size: 0.98rem;
    color: var(--pg-muted);
    margin: 0;
    line-height: 1.6;
}}

.pg-section-header {{
    position: relative;
    overflow: hidden;
    background: var(--pg-card-bg);
    backdrop-filter: blur(var(--pg-card-blur));
    -webkit-backdrop-filter: blur(var(--pg-card-blur));
    border: 1px solid var(--pg-card-border);
    box-shadow: var(--pg-card-shadow);
    border-radius: 12px;
    padding: 1rem 1.35rem;
    margin-bottom: 1.15rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.75rem;
}}
.pg-section-title {{
    font-size: 1.3rem;
    font-weight: 700;
    letter-spacing: -0.015em;
    background: var(--pg-sec-grad);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}
.pg-section-meta {{
    font-size: 0.84rem;
    color: var(--pg-muted);
}}

/* Glassmorphic KPI, Feature & Inconsistency Cards */
.pg-kpi-card, .pg-feature-card, .pg-card {{
    background: var(--pg-card-bg);
    backdrop-filter: blur(var(--pg-card-blur));
    -webkit-backdrop-filter: blur(var(--pg-card-blur));
    border: 1px solid var(--pg-card-border);
    border-top: 2px solid var(--pg-card-top);
    box-shadow: var(--pg-card-shadow);
    border-radius: 12px;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}}
.pg-kpi-card:hover, .pg-feature-card:hover, .pg-card:hover {{
    transform: translateY(-3px);
    border-color: var(--pg-card-hover-border);
    box-shadow: var(--pg-card-hover-shadow);
}}

.pg-kpi-card {{
    padding: 1rem 1.15rem;
    animation: fadeInUp 0.42s cubic-bezier(0.4, 0, 0.2, 1) both;
}}
.pg-delay-1 {{ animation-delay: 0.05s; }}
.pg-delay-2 {{ animation-delay: 0.10s; }}
.pg-delay-3 {{ animation-delay: 0.15s; }}
.pg-delay-4 {{ animation-delay: 0.20s; }}

.pg-feature-card {{
    padding: 1.25rem 1.35rem;
    height: 100%;
    animation: fadeInUp 0.42s cubic-bezier(0.4, 0, 0.2, 1) both;
}}
.pg-feature-title {{
    font-size: 1.02rem;
    font-weight: 600;
    color: var(--pg-text);
    margin: 0 0 0.45rem 0;
}}
.pg-feature-desc {{
    font-size: 0.89rem;
    color: var(--pg-muted);
    margin: 0;
    line-height: 1.55;
}}

.pg-kpi-label {{
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--pg-muted);
    margin-bottom: 0.35rem;
}}
.pg-kpi-value {{
    font-size: 1.45rem;
    font-weight: 700;
    color: var(--pg-text);
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.pg-kpi-sub {{
    font-size: 0.79rem;
    color: var(--pg-muted);
    margin-top: 0.28rem;
}}

/* Inconsistency Cards */
.pg-card {{
    padding: 1.15rem 1.3rem;
    margin-bottom: 0.95rem;
    animation: fadeInUp 0.4s cubic-bezier(0.4, 0, 0.2, 1) both;
}}

.pg-badge {{
    display: inline-block;
    padding: 0.18rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.73rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    vertical-align: middle;
}}
.pg-badge-HIGH {{
    background: var(--pg-high-bg);
    color: var(--pg-high-text);
    border: 1px solid var(--pg-high-border);
}}
.pg-badge-MEDIUM {{
    background: var(--pg-med-bg);
    color: var(--pg-med-text);
    border: 1px solid var(--pg-med-border);
}}
.pg-badge-LOW {{
    background: var(--pg-low-bg);
    color: var(--pg-low-text);
    border: 1px solid var(--pg-low-border);
}}

.pg-page-chip {{
    display: inline-block;
    padding: 0.14rem 0.55rem;
    margin-right: 0.35rem;
    margin-top: 0.25rem;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 600;
    background: var(--pg-chip-bg);
    color: var(--pg-chip-text);
    border: 1px solid var(--pg-chip-border);
}}

.pg-inc-header {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    flex-wrap: wrap;
    margin-bottom: 0.5rem;
}}
.pg-inc-title {{
    font-size: 1.02rem;
    font-weight: 600;
    color: var(--pg-text);
}}
.pg-inc-summary {{
    font-size: 0.93rem;
    color: var(--pg-text-secondary);
    margin: 0.4rem 0 0.55rem 0;
    line-height: 1.55;
}}
.pg-inc-note {{
    font-size: 0.85rem;
    color: var(--pg-muted);
    background: var(--pg-note-bg);
    border-left: 3px solid #2563EB;
    padding: 0.55rem 0.8rem;
    border-radius: 0 6px 6px 0;
    margin-top: 0.6rem;
    line-height: 1.45;
}}
.pg-val-list {{
    margin: 0.55rem 0 0.2rem 1.15rem;
    padding: 0;
    font-size: 0.86rem;
    color: var(--pg-text-secondary);
}}
.pg-val-list code {{
    color: var(--pg-code-color);
    font-weight: 600;
}}
.pg-muted-label {{
    color: var(--pg-muted);
    font-size: 0.8rem;
}}
.pg-inline-code {{
    font-size: 0.8rem;
    color: var(--pg-code-color);
}}

/* Sidebar Live Status Pill + Pulsing Dot */
.pg-status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.22rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
}}
.pg-status-gemini {{
    background: var(--pg-gemini-bg);
    color: var(--pg-gemini-text);
    border: 1px solid var(--pg-gemini-border);
}}
.pg-status-local {{
    background: var(--pg-local-bg);
    color: var(--pg-local-text);
    border: 1px solid var(--pg-local-border);
}}
.pg-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    animation: pulseDot 2s ease-in-out infinite;
}}
.pg-dot-green {{ background: #10B981; box-shadow: 0 0 6px #10B981; }}
.pg-dot-amber {{ background: #F59E0B; box-shadow: 0 0 6px #F59E0B; }}

/* Pill-styled Tabs & Polished Download Buttons */
.stTabs [data-baseweb="tab-list"] {{
    gap: 0.45rem;
    background: var(--pg-tab-bg);
    padding: 0.35rem;
    border-radius: 12px;
    border: 1px solid var(--pg-card-border);
    backdrop-filter: blur(12px);
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 8px;
    padding: 0.45rem 0.95rem;
    font-weight: 500;
    color: var(--pg-muted);
    transition: all 0.2s ease;
}}
.stTabs [aria-selected="true"] {{
    background: var(--pg-tab-active-bg) !important;
    color: var(--pg-tab-active-text) !important;
    font-weight: 600;
}}

[data-testid="stDownloadButton"] button {{
    border: 1px solid var(--pg-dl-border) !important;
    background: var(--pg-dl-bg) !important;
    color: var(--pg-dl-text) !important;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
}}
[data-testid="stDownloadButton"] button:hover {{
    transform: translateY(-2px);
    border-color: var(--pg-card-hover-border) !important;
    box-shadow: var(--pg-card-hover-shadow) !important;
}}

/* Primary Button Contrast in Both Light & Dark Modes */
button[kind="primary"],
[data-testid="stBaseButton-primary"] {{
    background-color: #2563EB !important;
    border: 1px solid #1D4ED8 !important;
    color: #FFFFFF !important;
}}
button[kind="primary"] *,
[data-testid="stBaseButton-primary"] * {{
    color: #FFFFFF !important;
}}
button[kind="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover {{
    background-color: #1D4ED8 !important;
    border-color: #1E40AF !important;
}}

{dark_widget_overrides}
</style>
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
    _render_notice(upload_validation_error, kind="warning", title="Invalid Upload")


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
    st.html(
        """
        <div class="pg-delay-4" style="
            background: var(--pg-card-bg);
            backdrop-filter: blur(var(--pg-card-blur));
            -webkit-backdrop-filter: blur(var(--pg-card-blur));
            border: 1px solid var(--pg-card-border);
            border-left: 4px solid #2563EB;
            box-shadow: var(--pg-card-shadow);
            border-radius: 12px;
            padding: 1.05rem 1.3rem;
            animation: fadeInUp 0.42s cubic-bezier(0.4, 0, 0.2, 1) both;
        ">
            <div style="font-size: 0.98rem; font-weight: 600; color: var(--pg-text); margin-bottom: 0.25rem;">
                Ready to analyze
            </div>
            <div style="font-size: 0.9rem; color: var(--pg-muted); line-height: 1.5;">
                Upload a PDF pitch deck in the left sidebar or click
                <strong style="color: var(--pg-text);">Load Sample Deck (NovaPulse AI)</strong> to begin.
            </div>
        </div>
        """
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
        _render_notice(
            "The uploaded PDF could not be parsed. Please ensure it is a valid, uncorrupted PDF document.",
            kind="error",
            title="PDF Processing Error",
        )
        st.stop()
    except Exception:
        _render_notice(
            "An unexpected error occurred while analyzing this document. Please try again or switch to local fallback mode.",
            kind="error",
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
        <div class="pg-section-meta">Document: <code class="pg-inline-code">{file_display}</code> · {report.total_pages} slides</div>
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
        st.html(
            """
            <div style="
                background: var(--pg-card-bg);
                backdrop-filter: blur(var(--pg-card-blur));
                -webkit-backdrop-filter: blur(var(--pg-card-blur));
                border: 1px solid rgba(16, 185, 129, 0.35);
                border-left: 4px solid #10B981;
                box-shadow: var(--pg-card-shadow);
                border-radius: 12px;
                padding: 1.05rem 1.3rem;
                margin-top: 0.35rem;
                animation: fadeInUp 0.4s cubic-bezier(0.4, 0, 0.2, 1) both;
            ">
                <div style="font-size: 0.98rem; font-weight: 600; color: var(--pg-text); margin-bottom: 0.25rem;">
                    ✅ No inconsistencies detected
                </div>
                <div style="font-size: 0.9rem; color: var(--pg-muted); line-height: 1.5;">
                    All extracted financial and business metrics appear consistent across slides.
                </div>
            </div>
            """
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
            _render_notice("No findings match the selected severity filter.", kind="info")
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
                            f"<strong>Page {pg}</strong> · "
                            f"<code>{val}</code> "
                            f'<span class="pg-muted-label">({period})</span> — '
                            f'"{quote}"'
                            f"</li>"
                        )
                    values_rows = (
                        '<ul class="pg-val-list">'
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
        _render_notice("No structured metrics were extracted from this PDF.", kind="warning")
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
            _render_notice("No metrics match the current search and category filters.", kind="info")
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
        _render_notice("No text chunks were indexed in FAISS for this document.", kind="warning")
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
                f'<div style="margin-top:0.35rem;"><span class="pg-muted-label">Sources:</span> {chips}</div>'
            )
            with st.expander("Inspect retrieved slide excerpts"):
                for src in sources:
                    st.markdown(
                        f"**Page {int(src.source_page)}** · Chunk #{int(src.chunk_id)} · Similarity `{src.score:.4f}`"
                    )
                    st.html(
                        f'<pre class="pg-slide-pre" style="background: var(--pg-surface-subtle); color: var(--pg-text); '
                        f'white-space: pre-wrap; font-family: ui-monospace, monospace; padding: 0.85rem 1rem; '
                        f'border-radius: 10px; border: 1px solid var(--pg-card-border); margin: 0.35rem 0 0.75rem 0;">'
                        f'{html.escape(src.text)}</pre>'
                    )

        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                if msg["role"] == "user":
                    st.text(msg["content"])
                else:
                    st.markdown(msg["content"])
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

            with st.spinner("Searching pitch deck slides..."):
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
            st.html(
                f'<div style="background: var(--pg-card-bg); border: 1px solid var(--pg-card-border); '
                f'border-left: 3px solid #10B981; border-radius: 8px; padding: 0.5rem 0.85rem; '
                f'margin: 0.35rem 0; font-size: 0.85rem; color: var(--pg-text);">'
                f'<strong>Answered:</strong> {html.escape(active_question)}</div>'
            )
            st.toast("Answer ready below", icon="✅")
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
        _render_notice(warn, kind="warning")

    for page in document.pages:
        ocr_badge = " · [OCR]" if page.is_scanned_ocr else ""
        with st.expander(
            f"Page {page.page_number}{ocr_badge} ({page.char_count} chars)"
        ):
            if page.ocr_note:
                st.caption(page.ocr_note)
            safe_text = html.escape(page.text or "(No text extracted)")
            st.html(
                f'<pre class="pg-slide-pre" style="background: var(--pg-surface-subtle); color: var(--pg-text); '
                f'white-space: pre-wrap; font-family: ui-monospace, monospace; padding: 1rem; '
                f'border-radius: 10px; border: 1px solid var(--pg-card-border); margin: 0;">'
                f'{safe_text}</pre>'
            )
