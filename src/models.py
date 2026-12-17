"""Structured data models for PitchGuard AI."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class PageContent(BaseModel):
    """Extracted text and metadata for a single PDF page."""

    page_number: int = Field(..., ge=1, description="1-indexed page number.")
    text: str = Field(default="", description="Extracted text content.")
    is_scanned_ocr: bool = Field(
        default=False, description="True if OCR was used for this page."
    )
    char_count: int = Field(default=0, ge=0)
    ocr_note: str | None = Field(default=None)


class PDFDocument(BaseModel):
    """Parsed PDF document preserving page-level text and references."""

    filename: str
    total_pages: int = Field(..., ge=1)
    pages: list[PageContent]
    warnings: list[str] = Field(default_factory=list)


class ExtractedMetric(BaseModel):
    """A single financial or business metric extracted from a pitch deck."""

    category: str = Field(
        ...,
        description=(
            "Canonical category: company_name, revenue, mrr, arr, "
            "users_customers, funding_ask, valuation, growth_rate, cac_ltv"
        ),
    )
    metric_name: str = Field(..., description="Human-readable metric label.")
    value: str | float | int | None = Field(
        default=None, description="Extracted value as stated or parsed."
    )
    numeric_value: float | None = Field(
        default=None,
        description="Normalized numeric value for cross-slide comparison.",
    )
    unit_currency: str | None = Field(
        default=None, description="Unit or currency, e.g., USD, %, users."
    )
    reporting_period: str | None = Field(
        default=None, description="Reporting period, e.g., FY2025, Q4 2025, Monthly."
    )
    source_page: int = Field(..., ge=1, description="1-indexed source slide/page.")
    supporting_text: str = Field(
        ..., description="Exact supporting text snippet from the slide."
    )
    confidence: Literal["high", "medium", "low"] = Field(default="medium")


class ExtractionResult(BaseModel):
    """Structured extraction output for the full pitch deck."""

    company_name: str | None = Field(default=None)
    extraction_mode: Literal["gemini_api", "local_fallback"]
    model_used: str
    metrics: list[ExtractedMetric] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class InconsistencyFinding(BaseModel):
    """A cross-slide inconsistency or verification flag."""

    id: str
    category: str
    severity: Literal["HIGH", "MEDIUM", "LOW"]
    summary: str
    explanation: str
    source_pages: list[int] = Field(default_factory=list)
    conflicting_values: list[dict[str, Any]] = Field(default_factory=list)


class RetrievedChunk(BaseModel):
    """A document chunk retrieved from FAISS."""

    chunk_id: int
    source_page: int
    text: str
    score: float


class RAGAnswer(BaseModel):
    """Answer returned by the RAG Q&A engine."""

    question: str
    answer: str
    answer_mode: Literal["gemini_api", "local_extractive"]
    sources: list[RetrievedChunk] = Field(default_factory=list)


class PitchGuardReport(BaseModel):
    """Complete PitchGuard AI analysis report."""

    filename: str
    total_pages: int
    extraction: ExtractionResult
    inconsistencies: list[InconsistencyFinding] = Field(default_factory=list)
    document_warnings: list[str] = Field(default_factory=list)
