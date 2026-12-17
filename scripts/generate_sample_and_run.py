"""Generate a clearly labeled fictional startup pitch deck PDF and run PitchGuard AI on it."""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.pipeline import analyze_pitch_deck, report_to_json, report_to_markdown

SAMPLE_SLIDES: list[tuple[str, list[str]]] = [
    (
        "FICTIONAL SAMPLE PITCH DECK FOR TESTING",
        [
            "Company: NovaPulse AI",
            "Autonomous Cloud Cost & Reliability Copilot",
            "Seed Round: Raising $3.0M at $20M pre-money valuation",
            "Contact: founders@novapulse-fictional.example",
        ],
    ),
    (
        "Slide 2 — Problem & Solution",
        [
            "Cloud infrastructure teams waste 30% of spend on idle compute.",
            "NovaPulse AI automates right-sizing and incident remediation.",
            "10x faster anomaly detection than legacy monitoring tools.",
        ],
    ),
    (
        "Slide 3 — Traction & Growth",
        [
            "FY2025 Revenue: $1.8M",
            "ARR: $2.4M (Q4 2025)",
            "12,000 active users across 180 organizations",
            "180% YoY growth in platform adoption",
        ],
    ),
    (
        "Slide 4 — Customer & Unit Economics",
        [
            "420 paying customers on annual or monthly plans",
            "MRR: $165K (December 2025)",
            "CAC: $1,200",
            "LTV: $14,400",
            "Payback period: 7 months",
        ],
    ),
    (
        "Slide 5 — Financial Summary",
        [
            "FY2025 Revenue: $2.2M",
            "ARR: $2.9M (LTM)",
            "YoY growth: 140% in 2025",
            "Gross margin: 82%",
        ],
    ),
    (
        "Slide 6 — Funding Ask & Use of Funds",
        [
            "Funding Ask: $4.5M Seed Round",
            "Valuation: $28M post-money valuation",
            "50% Engineering & AI R&D, 35% Go-To-Market, 15% Operations",
        ],
    ),
    (
        "Slide 7 — Appendix & Pipeline",
        [
            "Revenue: ~$3.1M projected pipeline",
            "Expanding into FinOps and Kubernetes autoscaling in 2026.",
        ],
    ),
]


def create_sample_pdf(output_path: Path) -> Path:
    """Render SAMPLE_SLIDES into a clean multi-page PDF using PyMuPDF."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for idx, (title, bullets) in enumerate(SAMPLE_SLIDES, start=1):
        page = doc.new_page(width=792, height=612)  # Landscape 11x8.5 slide
        page.insert_text((50, 60), title, fontsize=20, fontname="helv")
        page.insert_text(
            (50, 85),
            f"NovaPulse AI (Fictional Sample) — Slide {idx} of {len(SAMPLE_SLIDES)}",
            fontsize=10,
            fontname="helv",
        )
        y = 135
        for bullet in bullets:
            page.insert_text((60, y), bullet, fontsize=13, fontname="helv")
            y += 32
    doc.save(output_path)
    doc.close()
    return output_path


def main() -> None:
    out_dir = ROOT_DIR / "sample_output"
    pdf_path = create_sample_pdf(out_dir / "sample_pitch_deck.pdf")

    report, _doc, rag = analyze_pitch_deck(pdf_path, force_local=False, build_rag=True)

    json_path = out_dir / "extracted_metrics.json"
    md_path = out_dir / "inconsistency_report.md"
    evidence_path = out_dir / "pipeline_evidence.txt"

    json_path.write_text(report_to_json(report), encoding="utf-8")
    md_path.write_text(report_to_markdown(report), encoding="utf-8")

    questions = [
        "What is the funding ask and valuation?",
        "What are the CAC, LTV, and payback metrics?",
        "What revenue and ARR figures are reported?",
    ]
    evidence_lines = [
        f"Sample PDF: {pdf_path}",
        f"Total Pages: {report.total_pages}",
        f"Company: {report.extraction.company_name}",
        f"Extraction Mode: {report.extraction.extraction_mode} ({report.extraction.model_used})",
        f"Metrics Extracted: {len(report.extraction.metrics)}",
        f"Inconsistencies Flagged: {len(report.inconsistencies)}",
        "",
        "--- RAG + FAISS Retrieval Evidence ---",
    ]
    if rag is not None:
        evidence_lines.append(f"Indexed Chunks: {len(rag.chunks)} | Embedding: {rag.embedder.active_provider}")
        for q in questions:
            ans = rag.answer_question(q)
            pages = sorted({s.source_page for s in ans.sources})
            evidence_lines.append(f"\nQ: {q}")
            evidence_lines.append(f"Mode: {ans.answer_mode} | Retrieved Pages: {pages}")
            evidence_lines.append(f"A: {ans.answer}")

    evidence_path.write_text("\n".join(evidence_lines), encoding="utf-8")
    print(f"Generated sample outputs in: {out_dir}")
    print(f"- {pdf_path.name}")
    print(f"- {json_path.name}")
    print(f"- {md_path.name}")
    print(f"- {evidence_path.name}")


if __name__ == "__main__":
    main()
