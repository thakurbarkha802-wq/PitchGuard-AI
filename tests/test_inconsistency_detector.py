"""Tests for cross-slide inconsistency detection."""

from __future__ import annotations

from src.inconsistency_detector import detect_inconsistencies
from src.models import ExtractedMetric, ExtractionResult


def _make_metric(
    category: str,
    metric_name: str,
    value: str,
    numeric_value: float,
    unit_currency: str | None,
    reporting_period: str | None,
    source_page: int,
    supporting_text: str,
) -> ExtractedMetric:
    return ExtractedMetric(
        category=category,
        metric_name=metric_name,
        value=value,
        numeric_value=numeric_value,
        unit_currency=unit_currency,
        reporting_period=reporting_period,
        source_page=source_page,
        supporting_text=supporting_text,
    )


def test_detects_conflicting_metrics_and_never_labels_fraud() -> None:
    extraction = ExtractionResult(
        company_name="TestCo",
        extraction_mode="local_fallback",
        model_used="local-regex-parser",
        metrics=[
            _make_metric("revenue", "Revenue", "$1.8M", 1_800_000, "USD", "FY2025", 3, "FY2025 Revenue: $1.8M"),
            _make_metric("revenue", "Revenue", "$2.4M", 2_400_000, "USD", "LTM", 5, "LTM Revenue: $2.4M"),
            _make_metric("arr", "ARR", "$2.4M", 2_400_000, "USD", "Q4 2025", 3, "ARR: $2.4M"),
            _make_metric("mrr", "MRR", "$150K", 150_000, "USD", "Monthly", 4, "MRR: $150K"),
            _make_metric("users_customers", "Users / Customers", "12,000 active users", 12_000, "active users", None, 3, "12,000 active users"),
            _make_metric("users_customers", "Users / Customers", "450 paying customers", 450, "paying customers", None, 4, "450 paying customers"),
            _make_metric("growth_rate", "Growth Rate", "180%", 180.0, "%", "YoY", 3, "180% YoY growth"),
            _make_metric("growth_rate", "Growth Rate", "120%", 120.0, "%", "YoY", 5, "120% YoY growth"),
            _make_metric("funding_ask", "Funding Ask", "$3.0M", 3_000_000, "USD", None, 1, "Raising $3.0M"),
            _make_metric("funding_ask", "Funding Ask", "$4.5M", 4_500_000, "USD", None, 6, "Funding Ask: $4.5M"),
            _make_metric("revenue", "Revenue", "~$3.1M", 3_100_000, "USD", None, 7, "Revenue: ~$3.1M projected"),
        ],
    )

    findings = detect_inconsistencies(extraction)
    categories = {f.category for f in findings}

    assert "Conflicting Revenue Figures" in categories
    assert "Different User Counts" in categories
    assert "Inconsistent Growth Percentages" in categories
    assert "Funding Ask Mismatch" in categories
    assert "Different Reporting Periods" in categories
    assert "Unsupported or Ambiguous Figures" in categories

    for f in findings:
        combined = f"{f.summary} {f.explanation}".lower()
        assert "fraud" not in combined
        assert f.severity in {"HIGH", "MEDIUM", "LOW"}
        assert f.source_pages


def test_consistent_metrics_produce_no_conflict_flags() -> None:
    extraction = ExtractionResult(
        company_name="CleanCo",
        extraction_mode="local_fallback",
        model_used="local-regex-parser",
        metrics=[
            _make_metric("revenue", "Revenue", "$2.4M", 2_400_000, "USD", "FY2025", 2, "FY2025 Revenue: $2.4M"),
            _make_metric("arr", "ARR", "$2.4M", 2_400_000, "USD", "FY2025", 3, "ARR: $2.4M (FY2025)"),
            _make_metric("mrr", "MRR", "$200K", 200_000, "USD", "Monthly", 4, "MRR: $200K"),
            _make_metric("funding_ask", "Funding Ask", "$3.0M", 3_000_000, "USD", None, 1, "Raising $3.0M"),
        ],
    )
    findings = detect_inconsistencies(extraction)
    assert findings == []
