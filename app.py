"""Streamlit dashboard for PitchGuard AI."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

from src.config import get_settings
from src.pdf_processor import PDFProcessingError
from src.pipeline import analyze_pitch_deck, report_to_json, report_to_markdown

SAMPLE_PDF_PATH = Path(__file__).parent / "sample_output" / "sample_pitch_deck.pdf"

st.set_page_config(
    page_title="PitchGuard AI | Startup Pitch Deck Analyzer",
    page_icon="🛡️",
    layout="wide",
)

st.title("🛡️ PitchGuard AI")
st.caption(
    "AI-powered startup pitch deck analyzer for structured metric extraction, "
    "cross-slide consistency verification, and FAISS-backed Q&A."
)

settings = get_settings()

with st.sidebar:
    st.header("1. Upload Pitch Deck")
    uploaded_file = st.file_uploader("Choose a PDF pitch deck", type=["pdf"])
    use_sample = st.button(
        "Load Fictional Sample Deck",
        help="Loads the built-in fictional NovaPulse AI pitch deck with deliberate inconsistencies.",
        disabled=not SAMPLE_PDF_PATH.exists(),
    )

    st.divider()
    st.header("2. Extraction Settings")
    force_local = st.checkbox(
        "Force local deterministic fallback",
        value=not settings.has_gemini_key,
        help="Uses local regex/context extraction instead of calling Google Gemini API.",
    )
    if settings.has_gemini_key and not force_local:
        st.success(f"Gemini API configured (`{settings.gemini_model}`)")
    else:
        st.info("Running in local fallback mode (no external API call).")

    st.caption(f"Embedding backend: `{settings.embedding_provider}`")


if uploaded_file is not None:
    pdf_bytes = uploaded_file.getvalue()
    pdf_name = uploaded_file.name
    st.session_state["active_pdf"] = (pdf_name, pdf_bytes, force_local)
elif use_sample and SAMPLE_PDF_PATH.exists():
    pdf_bytes = SAMPLE_PDF_PATH.read_bytes()
    pdf_name = SAMPLE_PDF_PATH.name
    st.session_state["active_pdf"] = (pdf_name, pdf_bytes, force_local)

if "active_pdf" not in st.session_state:
    st.info(
        "Upload a startup pitch deck PDF in the sidebar — or click **Load Fictional Sample Deck** "
        "to test PitchGuard AI immediately."
    )
    st.stop()

active_name, active_bytes, active_force_local = st.session_state["active_pdf"]

try:
    with st.spinner(f"Analyzing `{active_name}`..."):
        report, document, rag = analyze_pitch_deck(
            active_bytes,
            filename=active_name,
            settings=settings,
            force_local=active_force_local,
            build_rag=True,
        )
except PDFProcessingError as exc:
    st.error(f"Could not process PDF: {exc}")
    st.stop()

# Top-level KPIs
high_cnt = sum(1 for i in report.inconsistencies if i.severity == "HIGH")
med_cnt = sum(1 for i in report.inconsistencies if i.severity == "MEDIUM")
low_cnt = sum(1 for i in report.inconsistencies if i.severity == "LOW")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Company", report.extraction.company_name or "Not detected")
col2.metric("Pages", report.total_pages)
col3.metric("Metrics Extracted", len(report.extraction.metrics))
col4.metric("High / Medium Flags", f"{high_cnt} / {med_cnt}")
col5.metric("Low / Ambiguous Flags", low_cnt)

# Download buttons
dl_col1, dl_col2 = st.columns(2)
with dl_col1:
    st.download_button(
        label="⬇️ Download JSON Report",
        data=report_to_json(report),
        file_name=f"{Path(active_name).stem}_metrics.json",
        mime="application/json",
        use_container_width=True,
    )
with dl_col2:
    st.download_button(
        label="⬇️ Download Analysis Report (Markdown)",
        data=report_to_markdown(report),
        file_name=f"{Path(active_name).stem}_analysis.md",
        mime="text/markdown",
        use_container_width=True,
    )

tab_metrics, tab_inc, tab_rag, tab_pages = st.tabs(
    [
        "📊 Extracted Metrics",
        "⚠️ Inconsistency Report",
        "🔍 Ask the Deck (RAG + FAISS)",
        "📄 Page-by-Page Text",
    ]
)

with tab_metrics:
    st.subheader("Structured Financial & Business Metrics")
    if report.extraction.notes:
        for note in report.extraction.notes:
            st.caption(f"ℹ️ {note}")

    if not report.extraction.metrics:
        st.warning("No structured metrics were extracted from this PDF.")
    else:
        rows = [
            {
                "Category": m.category,
                "Metric": m.metric_name,
                "Value": m.value,
                "Unit / Currency": m.unit_currency or "—",
                "Reporting Period": m.reporting_period or "Unspecified",
                "Page": m.source_page,
                "Supporting Text": m.supporting_text,
            }
            for m in report.extraction.metrics
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

with tab_inc:
    st.subheader("Cross-Slide Inconsistency & Verification Report")
    st.info(
        "Flagged items highlight differences or missing context across slides that require "
        "verification with the founders. Differences do not imply fraud."
    )
    if not report.inconsistencies:
        st.success("No cross-slide inconsistencies or ambiguous figures were detected.")
    else:
        severity_badge = {"HIGH": "🔴 HIGH", "MEDIUM": "🟠 MEDIUM", "LOW": "🟡 LOW"}
        for inc in report.inconsistencies:
            badge = severity_badge.get(inc.severity, inc.severity)
            pages_str = ", ".join(str(p) for p in inc.source_pages)
            with st.expander(
                f"{badge} | {inc.id} — {inc.category} (Pages: {pages_str})",
                expanded=(inc.severity == "HIGH"),
            ):
                st.markdown(f"**Summary:** {inc.summary}")
                st.markdown(f"**Why verification is needed:** {inc.explanation}")
                if inc.conflicting_values:
                    st.markdown("**Referenced Values:**")
                    st.dataframe(
                        pd.DataFrame(inc.conflicting_values),
                        use_container_width=True,
                        hide_index=True,
                    )

with tab_rag:
    st.subheader("Ask Questions About This Pitch Deck (FAISS Retrieval)")
    if rag is None or not rag.chunks:
        st.warning("No text chunks were indexed for retrieval.")
    else:
        st.caption(
            f"Indexed **{len(rag.chunks)}** chunks into FAISS using `{rag.embedder.active_provider}`."
        )
        question = st.text_input(
            "Ask a question",
            placeholder="e.g., What is the funding ask and how will the funds be used?",
        )
        if question.strip():
            ans = rag.answer_question(question, force_local=active_force_local)
            st.markdown("### Answer")
            st.markdown(ans.answer)
            st.caption(f"Answer mode: `{ans.answer_mode}`")
            st.markdown("### Retrieved Source Chunks")
            for src in ans.sources:
                with st.expander(
                    f"Page {src.source_page} (Chunk #{src.chunk_id} | Similarity: {src.score:.4f})"
                ):
                    st.text(src.text)

with tab_pages:
    st.subheader("Extracted Page-by-Page Text")
    for warn in report.document_warnings:
        st.warning(warn)
    for page in document.pages:
        ocr_label = " [OCR]" if page.is_scanned_ocr else ""
        with st.expander(f"Page {page.page_number}{ocr_label} ({page.char_count} chars)"):
            if page.ocr_note:
                st.caption(page.ocr_note)
            st.text(page.text or "(No text extracted)")
