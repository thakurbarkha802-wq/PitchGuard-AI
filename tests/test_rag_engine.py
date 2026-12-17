"""Tests for RAG chunking and FAISS similarity retrieval."""

from __future__ import annotations

from src.models import PDFDocument, PageContent
from src.rag_engine import PitchDeckRAG, chunk_document


def _sample_doc() -> PDFDocument:
    pages = [
        PageContent(
            page_number=1,
            text="Company: NovaPulse AI. Raising $3.0M Seed Round at $20M pre-money valuation.",
            char_count=79,
        ),
        PageContent(
            page_number=2,
            text="Traction: FY2025 Revenue is $1.8M with 12,000 active users and 180% YoY growth.",
            char_count=80,
        ),
        PageContent(
            page_number=3,
            text="Unit Economics: CAC is $1,200, LTV is $14,400, and payback period is 7 months.",
            char_count=79,
        ),
    ]
    return PDFDocument(filename="sample.pdf", total_pages=3, pages=pages)


def test_chunk_document_preserves_page_numbers() -> None:
    doc = _sample_doc()
    chunks = chunk_document(doc, chunk_size=50, chunk_overlap=10)
    assert len(chunks) > 3
    assert {c.source_page for c in chunks} == {1, 2, 3}


def test_faiss_retrieval_returns_relevant_page_and_answer() -> None:
    doc = _sample_doc()
    rag = PitchDeckRAG()
    count = rag.build_index(doc)
    assert count == 3

    results = rag.retrieve("What is the CAC, LTV, and payback period?", top_k=2)
    assert len(results) == 2
    assert results[0].source_page == 3
    assert "CAC" in results[0].text

    ans = rag.answer_question("What is the funding ask and valuation?", force_local=True)
    assert ans.answer_mode == "local_extractive"
    assert any(s.source_page == 1 for s in ans.sources)
    assert "Page 1" in ans.answer
