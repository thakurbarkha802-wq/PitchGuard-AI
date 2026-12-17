"""End-to-end PitchGuard AI analysis pipeline and report formatters."""

from __future__ import annotations

from pathlib import Path
from typing import Union

from src.config import Settings, get_settings
from src.extractor import extract_metrics
from src.inconsistency_detector import detect_inconsistencies
from src.models import PDFDocument, PitchGuardReport
from src.pdf_processor import extract_pdf_pages
from src.rag_engine import PitchDeckRAG


def analyze_pitch_deck(
    source: Union[str, Path, bytes],
    filename: str | None = None,
    settings: Settings | None = None,
    force_local: bool = False,
    build_rag: bool = True,
) -> tuple[PitchGuardReport, PDFDocument, PitchDeckRAG | None]:
    """Run the full PitchGuard AI pipeline on a PDF pitch deck."""
    cfg = settings or get_settings()
    document = extract_pdf_pages(source, filename=filename)
    extraction = extract_metrics(document, settings=cfg, force_local=force_local)
    inconsistencies = detect_inconsistencies(extraction, document=document)

    rag: PitchDeckRAG | None = None
    if build_rag:
        rag = PitchDeckRAG(settings=cfg)
        rag.build_index(document)

    report = PitchGuardReport(
        filename=document.filename,
        total_pages=document.total_pages,
        extraction=extraction,
        inconsistencies=inconsistencies,
        document_warnings=document.warnings,
    )
    return report, document, rag


def report_to_json(report: PitchGuardReport) -> str:
    """Serialize a PitchGuardReport to formatted JSON."""
    return report.model_dump_json(indent=2)


def report_to_markdown(report: PitchGuardReport) -> str:
    """Render a PitchGuardReport as a structured Markdown analysis report."""
    lines: list[str] = [
        f"# PitchGuard AI Analysis Report",
        "",
        f"- **File:** `{report.filename}`",
        f"- **Total Pages:** {report.total_pages}",
        f"- **Company Name:** {report.extraction.company_name or 'Not detected'}",
        f"- **Extraction Mode:** `{report.extraction.extraction_mode}` (`{report.extraction.model_used}`)",
        f"- **Metrics Extracted:** {len(report.extraction.metrics)}",
        f"- **Items Flagged for Verification:** {len(report.inconsistencies)}",
        "",
    ]

    if report.extraction.notes:
        lines.append("## Extraction Notes")
        for note in report.extraction.notes:
            lines.append(f"- {note}")
        lines.append("")

    if report.document_warnings:
        lines.append("## Document Warnings")
        for warn in report.document_warnings:
            lines.append(f"- {warn}")
        lines.append("")

    lines.append("## Extracted Financial & Business Metrics")
    lines.append("")
    if not report.extraction.metrics:
        lines.append("_No structured metrics were extracted from this document._")
    else:
        lines.append(
            "| Category | Metric | Value | Unit / Currency | Reporting Period | Page | Supporting Text |"
        )
        lines.append("|---|---|---|---|---|---:|---|")
        for m in report.extraction.metrics:
            val = str(m.value) if m.value is not None else "N/A"
            unit = m.unit_currency or "N/A"
            period = m.reporting_period or "Unspecified"
            quote = m.supporting_text.replace("|", "\\|").replace("\n", " ")
            lines.append(
                f"| `{m.category}` | {m.metric_name} | {val} | {unit} | {period} | {m.source_page} | {quote} |"
            )
    lines.append("")

    lines.append("## Inconsistency & Verification Report")
    lines.append("")
    lines.append(
        "> **Note:** Flagged discrepancies indicate items that require founder clarification "
        "or supporting documentation. Differences across slides do not imply fraud."
    )
    lines.append("")

    if not report.inconsistencies:
        lines.append("_No cross-slide inconsistencies or ambiguous figures were detected._")
    else:
        for inc in report.inconsistencies:
            pages_str = ", ".join(str(p) for p in inc.source_pages) or "N/A"
            lines.append(f"### [{inc.severity}] {inc.id}: {inc.category}")
            lines.append(f"- **Summary:** {inc.summary}")
            lines.append(f"- **Source Pages:** {pages_str}")
            lines.append(f"- **Why Verification Is Needed:** {inc.explanation}")
            if inc.conflicting_values:
                lines.append("- **Referenced Figures:**")
                for cv in inc.conflicting_values:
                    lines.append(
                        f"  - Page {cv.get('source_page', '?')}: `{cv.get('value', 'N/A')}` "
                        f"({cv.get('reporting_period', 'Unspecified')}) — \"{cv.get('supporting_text', '')}\""
                    )
            lines.append("")

    return "\n".join(lines)
