"""Tests for PDF processing with PyMuPDF and error handling."""

from __future__ import annotations

import pymupdf as fitz
import pytest

from src.pdf_processor import PDFProcessingError, extract_pdf_pages


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((50, 72), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def test_extract_valid_multipage_pdf_preserves_page_numbers() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "Company: Acme Cloud\nRaising $2.5M Seed",
            "FY2025 Revenue: $1.2M\n10,000 active users",
        ]
    )
    doc = extract_pdf_pages(pdf_bytes, filename="acme.pdf", enable_ocr=False)

    assert doc.filename == "acme.pdf"
    assert doc.total_pages == 2
    assert len(doc.pages) == 2
    assert doc.pages[0].page_number == 1
    assert "Acme Cloud" in doc.pages[0].text
    assert doc.pages[1].page_number == 2
    assert "$1.2M" in doc.pages[1].text


def test_invalid_pdf_bytes_raises_error() -> None:
    with pytest.raises(PDFProcessingError, match="Invalid PDF"):
        extract_pdf_pages(b"not a pdf at all", filename="bad.pdf")


def test_empty_pdf_bytes_raises_error() -> None:
    with pytest.raises(PDFProcessingError, match="Invalid PDF"):
        extract_pdf_pages(b"", filename="empty.pdf")


def test_corrupted_pdf_header_raises_error() -> None:
    with pytest.raises(PDFProcessingError, match="Failed to parse PDF"):
        extract_pdf_pages(b"%PDF-1.7\ncorrupted-binary-stream", filename="corrupt.pdf")


def test_missing_file_path_raises_error() -> None:
    with pytest.raises(PDFProcessingError, match="not found"):
        extract_pdf_pages("non_existent_deck_12345.pdf")


def test_blank_page_triggers_ocr_warning_when_unavailable() -> None:
    pdf_bytes = _make_pdf_bytes([""])
    doc = extract_pdf_pages(pdf_bytes, filename="blank.pdf", enable_ocr=True)
    assert doc.total_pages == 1
    assert doc.pages[0].page_number == 1
    assert doc.warnings


def test_spaced_out_designed_pdf_text_is_normalized() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "A I - P O W E R E D\nD E V E L O P\nR E Q U I R E M E N T S :\n"
            "We are raising $3.0M for a new enterprise platform."
        ]
    )
    doc = extract_pdf_pages(pdf_bytes, filename="designed.pdf", enable_ocr=False)
    text = doc.pages[0].text

    assert "AI-POWERED" in text
    assert "DEVELOP" in text
    assert "REQUIREMENTS" in text
    assert "We are raising $3.0M for a new enterprise platform." in text
