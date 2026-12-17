"""PDF processing module using PyMuPDF with optional OCR fallback for scanned pages."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Union

import pymupdf as fitz  # PyMuPDF
from PIL import Image

from src.config import get_settings
from src.models import PDFDocument, PageContent

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be opened or is invalid."""


_SPACED_WORD_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z](?: [A-Za-z]){2,})(?![A-Za-z0-9])"
)
_SPACED_HYPHEN_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Z](?: [A-Z])+) - ([A-Z]{2,}|[A-Z](?: [A-Z]){2,})"
)


def _normalize_spaced_text(text: str) -> str:
    """Collapse artificial single-letter spacing (e.g. 'D E V E L O P') from designed PDFs."""
    if not text:
        return text

    cleaned_lines: list[str] = []
    for line in text.splitlines():
        normalized = _SPACED_WORD_RE.sub(lambda m: m.group(1).replace(" ", ""), line)
        normalized = _SPACED_HYPHEN_PREFIX_RE.sub(
            lambda m: f"{m.group(1).replace(' ', '')}-{m.group(2).replace(' ', '')}",
            normalized,
        )
        cleaned_lines.append(normalized)
    return "\n".join(cleaned_lines)


def _try_ocr_page(page: fitz.Page, tesseract_cmd: str | None = None) -> tuple[str, str | None]:
    """Attempt OCR on a PyMuPDF page. Returns (ocr_text, note)."""
    if pytesseract is None:
        return "", "pytesseract is not installed; skipped OCR for low-text page."

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    try:
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        ocr_text = pytesseract.image_to_string(img) or ""
        return ocr_text.strip(), "OCR applied via pytesseract."
    except Exception as exc:
        return "", f"OCR unavailable or failed ({type(exc).__name__}: {exc})."


def extract_pdf_pages(
    source: Union[str, Path, bytes],
    filename: str | None = None,
    enable_ocr: bool = True,
    min_text_threshold: int = 20,
) -> PDFDocument:
    """Extract text page by page from a PDF file path or raw bytes.

    Args:
        source: Path to a PDF file or raw PDF bytes.
        filename: Optional filename override when passing raw bytes.
        enable_ocr: Whether to attempt OCR on pages with minimal embedded text.
        min_text_threshold: Minimum stripped character count before trying OCR.

    Returns:
        PDFDocument with 1-indexed PageContent entries and any warnings.
    """
    settings = get_settings()
    resolved_name = filename or (Path(source).name if isinstance(source, (str, Path)) else "uploaded.pdf")

    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists() or not path.is_file():
            raise PDFProcessingError(f"PDF file not found: {path}")
        raw_bytes = path.read_bytes()
    elif isinstance(source, (bytes, bytearray)):
        raw_bytes = bytes(source)
    else:
        raise PDFProcessingError("Unsupported PDF source type; expected path or bytes.")

    if not raw_bytes or not raw_bytes.lstrip().startswith(b"%PDF"):
        raise PDFProcessingError(
            f"Invalid PDF file '{resolved_name}': missing PDF header or empty file."
        )

    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFProcessingError(
            f"Failed to parse PDF '{resolved_name}': {exc}"
        ) from exc

    try:
        if doc.page_count == 0:
            raise PDFProcessingError(f"PDF '{resolved_name}' contains 0 pages.")

        pages: list[PageContent] = []
        warnings: list[str] = []

        for idx in range(doc.page_count):
            page_num = idx + 1
            page = doc.load_page(idx)
            raw_text = _normalize_spaced_text((page.get_text("text") or "").strip())
            is_ocr = False
            ocr_note: str | None = None

            if enable_ocr and len(raw_text) < min_text_threshold:
                has_images = len(page.get_images(full=False)) > 0
                if has_images or len(raw_text) == 0:
                    ocr_text, note = _try_ocr_page(page, settings.tesseract_cmd)
                    ocr_note = note
                    if ocr_text:
                        raw_text = ocr_text
                        is_ocr = True
                    elif note:
                        warnings.append(f"Page {page_num}: {note}")

            pages.append(
                PageContent(
                    page_number=page_num,
                    text=raw_text,
                    is_scanned_ocr=is_ocr,
                    char_count=len(raw_text),
                    ocr_note=ocr_note,
                )
            )

        if all(p.char_count == 0 for p in pages):
            warnings.append(
                "No extractable text was found on any page. If this is a scanned PDF, ensure Tesseract OCR is installed."
            )

        return PDFDocument(
            filename=resolved_name,
            total_pages=doc.page_count,
            pages=pages,
            warnings=warnings,
        )
    finally:
        doc.close()
