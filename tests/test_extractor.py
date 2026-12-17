"""Tests for structured metric extraction and local fallback."""

from __future__ import annotations

from src.config import Settings
from src.extractor import extract_metrics
from src.models import PDFDocument, PageContent


def _doc_from_pages(pages: list[str]) -> PDFDocument:
    return PDFDocument(
        filename="test.pdf",
        total_pages=len(pages),
        pages=[
            PageContent(page_number=i + 1, text=t, char_count=len(t))
            for i, t in enumerate(pages)
        ],
    )


def test_local_fallback_extracts_all_metric_categories() -> None:
    doc = _doc_from_pages(
        [
            "Company: OrbitFlow AI\nRaising $3.0M at $20M pre-money valuation",
            (
                "FY2025 Revenue: $1.8M\n"
                "ARR: $2.4M (Q4 2025)\n"
                "MRR: $200K (December 2025)\n"
                "12,000 active users\n"
                "150% YoY growth\n"
                "CAC: $500\n"
                "LTV: $6,000\n"
                "Payback period: 6 months"
            ),
        ]
    )
    settings = Settings(
        gemini_api_key=None,
        gemini_model="gemini-2.5-flash",
        embedding_provider="local_tfidf",
        embedding_model="text-embedding-004",
        tesseract_cmd=None,
    )
    res = extract_metrics(doc, settings=settings)

    assert res.extraction_mode == "local_fallback"
    assert res.company_name == "OrbitFlow AI"

    categories = {m.category for m in res.metrics}
    assert {
        "company_name",
        "funding_ask",
        "valuation",
        "revenue",
        "arr",
        "mrr",
        "users_customers",
        "growth_rate",
        "cac_ltv",
    }.issubset(categories)

    for m in res.metrics:
        assert m.source_page >= 1
        assert m.supporting_text


def test_missing_values_handled_gracefully() -> None:
    doc = _doc_from_pages(
        [
            "Confidential Presentation",
            "Our vision is to transform enterprise workflows through automation.",
        ]
    )
    res = extract_metrics(doc, force_local=True)
    assert res.extraction_mode == "local_fallback"
    financials = [m for m in res.metrics if m.category != "company_name"]
    assert financials == []
