"""Cross-slide inconsistency detection for extracted pitch deck metrics."""

from __future__ import annotations

import re
from typing import Iterable

from src.models import ExtractedMetric, ExtractionResult, InconsistencyFinding, PDFDocument

_AMBIGUOUS_PATTERNS = re.compile(
    r"(~|approx\.?|approximately|around|roughly|projected|forecast|pipeline|run-rate|est\.?|estimated|\b\d+x\b)",
    re.IGNORECASE,
)


def _format_value_entry(m: ExtractedMetric) -> dict:
    return {
        "metric_name": m.metric_name,
        "value": m.value,
        "numeric_value": m.numeric_value,
        "unit_currency": m.unit_currency,
        "reporting_period": m.reporting_period or "Unspecified",
        "source_page": m.source_page,
        "supporting_text": m.supporting_text,
    }


def _relative_spread(values: Iterable[float]) -> float:
    nums = [v for v in values if v is not None]
    if len(nums) < 2:
        return 0.0
    hi = max(nums)
    lo = min(nums)
    if hi == 0:
        return 0.0
    return (hi - lo) / abs(hi)


def _check_numeric_conflicts(
    metrics: list[ExtractedMetric],
    category_label: str,
    finding_category: str,
    explanation_template: str,
    counter: list[int],
    tolerance: float = 0.05,
) -> list[InconsistencyFinding]:
    """Compare numeric values within a metric group across slides."""
    numeric_metrics = [m for m in metrics if m.numeric_value is not None]
    if len(numeric_metrics) < 2:
        return []

    distinct_vals = {round(m.numeric_value, 4) for m in numeric_metrics if m.numeric_value is not None}
    if len(distinct_vals) <= 1:
        return []

    spread = _relative_spread([m.numeric_value for m in numeric_metrics if m.numeric_value is not None])
    if spread <= tolerance:
        return []

    counter[0] += 1
    severity = "HIGH" if spread >= 0.20 else "MEDIUM"
    pages = sorted({m.source_page for m in numeric_metrics})
    values_str = ", ".join(
        f"{m.value} (Page {m.source_page}, {m.reporting_period or 'period unspecified'})"
        for m in numeric_metrics
    )

    return [
        InconsistencyFinding(
            id=f"INC-{counter[0]:03d}",
            category=finding_category,
            severity=severity,
            summary=f"{category_label} values differ across slides: {values_str}.",
            explanation=explanation_template,
            source_pages=pages,
            conflicting_values=[_format_value_entry(m) for m in numeric_metrics],
        )
    ]


def detect_inconsistencies(
    extraction: ExtractionResult,
    document: PDFDocument | None = None,
) -> list[InconsistencyFinding]:
    """Analyze extracted metrics across slides and flag items requiring verification.

    Never labels differences as fraud; instead explains why verification is needed.
    """
    findings: list[InconsistencyFinding] = []
    counter = [0]
    metrics = extraction.metrics

    by_cat: dict[str, list[ExtractedMetric]] = {}
    for m in metrics:
        by_cat.setdefault(m.category, []).append(m)

    # 1. Conflicting revenue figures (revenue, ARR, MRR, and MRR*12 vs ARR)
    rev_metrics = by_cat.get("revenue", [])
    findings.extend(
        _check_numeric_conflicts(
            rev_metrics,
            category_label="Revenue",
            finding_category="Conflicting Revenue Figures",
            explanation_template=(
                "Different revenue figures appear across slides and require verification. "
                "This may reflect different reporting periods (e.g., LTM vs. full-year), "
                "recognized vs. contracted revenue, or an un-updated slide."
            ),
            counter=counter,
        )
    )

    arr_metrics = by_cat.get("arr", [])
    findings.extend(
        _check_numeric_conflicts(
            arr_metrics,
            category_label="ARR",
            finding_category="Conflicting Revenue Figures",
            explanation_template=(
                "ARR figures differ across slides and require verification. "
                "Differences may stem from point-in-time run-rate vs. year-end ARR, "
                "or inclusion/exclusion of pending renewals."
            ),
            counter=counter,
        )
    )

    mrr_metrics = by_cat.get("mrr", [])
    findings.extend(
        _check_numeric_conflicts(
            mrr_metrics,
            category_label="MRR",
            finding_category="Conflicting Revenue Figures",
            explanation_template=(
                "MRR figures differ across slides and require verification. "
                "This could be due to comparing different months or gross vs. net MRR."
            ),
            counter=counter,
        )
    )

    # Check MRR * 12 vs ARR consistency
    if mrr_metrics and arr_metrics:
        for mrr in mrr_metrics:
            for arr in arr_metrics:
                if mrr.numeric_value and arr.numeric_value:
                    annualized = mrr.numeric_value * 12.0
                    spread = _relative_spread([annualized, arr.numeric_value])
                    if spread > 0.10:
                        counter[0] += 1
                        findings.append(
                            InconsistencyFinding(
                                id=f"INC-{counter[0]:03d}",
                                category="Conflicting Revenue Figures",
                                severity="HIGH" if spread >= 0.25 else "MEDIUM",
                                summary=(
                                    f"Annualized MRR (${annualized:,.0f} from {mrr.value}/mo on Page {mrr.source_page}) "
                                    f"differs from stated ARR ({arr.value} on Page {arr.source_page})."
                                ),
                                explanation=(
                                    "Annualizing the stated MRR does not match the stated ARR and requires verification. "
                                    "This can occur if MRR and ARR were measured in different months, or if ARR includes "
                                    "annual-only contracts or committed expansion not yet reflected in MRR."
                                ),
                                source_pages=sorted({mrr.source_page, arr.source_page}),
                                conflicting_values=[_format_value_entry(mrr), _format_value_entry(arr)],
                            )
                        )

    # 2. Different user / customer counts
    user_metrics = by_cat.get("users_customers", [])
    findings.extend(
        _check_numeric_conflicts(
            user_metrics,
            category_label="User / Customer Count",
            finding_category="Different User Counts",
            explanation_template=(
                "User or customer counts vary across slides and require verification. "
                "This may reflect a distinction between total registered users, monthly active users (MAU), "
                "and paying customers, or measurements taken at different dates."
            ),
            counter=counter,
        )
    )

    # 3. Inconsistent growth percentages
    growth_metrics = by_cat.get("growth_rate", [])
    findings.extend(
        _check_numeric_conflicts(
            growth_metrics,
            category_label="Growth Rate",
            finding_category="Inconsistent Growth Percentages",
            explanation_template=(
                "Growth percentages differ across slides and require verification. "
                "Differences may result from comparing YoY vs. MoM growth, revenue growth vs. user growth, "
                "or historical vs. projected rates."
            ),
            counter=counter,
        )
    )

    # 4. Funding ask mismatches
    ask_metrics = by_cat.get("funding_ask", [])
    findings.extend(
        _check_numeric_conflicts(
            ask_metrics,
            category_label="Funding Ask",
            finding_category="Funding Ask Mismatch",
            explanation_template=(
                "The stated funding ask differs across slides and requires verification. "
                "This could indicate an un-updated target round size, inclusion of a greenshoe/oversubscription "
                "buffer, or a distinction between total round size and remaining allocation."
            ),
            counter=counter,
        )
    )

    # 5. Different reporting periods within comparable categories
    for cat_key, cat_label in [
        ("revenue", "Revenue"),
        ("arr", "ARR"),
        ("mrr", "MRR"),
        ("users_customers", "Users / Customers"),
        ("growth_rate", "Growth Rate"),
    ]:
        cat_items = by_cat.get(cat_key, [])
        if len(cat_items) >= 2:
            periods = {
                (m.reporting_period or "Unspecified").strip().upper()
                for m in cat_items
            }
            if len(periods) > 1:
                counter[0] += 1
                findings.append(
                    InconsistencyFinding(
                        id=f"INC-{counter[0]:03d}",
                        category="Different Reporting Periods",
                        severity="MEDIUM",
                        summary=(
                            f"{cat_label} metrics reference different or unspecified reporting periods: "
                            f"{', '.join(sorted(periods))}."
                        ),
                        explanation=(
                            "Comparing figures from different or unspecified reporting periods can create "
                            "apparent discrepancies. Please verify the exact cut-off dates and time windows "
                            "for each slide."
                        ),
                        source_pages=sorted({m.source_page for m in cat_items}),
                        conflicting_values=[_format_value_entry(m) for m in cat_items],
                    )
                )

    # 6. Unsupported or ambiguous figures
    for m in metrics:
        if m.category == "company_name":
            continue
        reasons: list[str] = []
        if m.category in {"revenue", "growth_rate"} and not m.reporting_period:
            reasons.append("missing reporting period")
        if m.numeric_value is not None and not m.unit_currency:
            reasons.append("missing unit/currency")
        if _AMBIGUOUS_PATTERNS.search(m.supporting_text):
            reasons.append("uses approximate or forward-looking qualifier")

        if reasons:
            counter[0] += 1
            findings.append(
                InconsistencyFinding(
                    id=f"INC-{counter[0]:03d}",
                    category="Unsupported or Ambiguous Figures",
                    severity="LOW",
                    summary=(
                        f"{m.metric_name} ({m.value}) on Page {m.source_page} needs clarification "
                        f"({', '.join(reasons)})."
                    ),
                    explanation=(
                        "This figure lacks complete context or uses approximate/projected phrasing. "
                        "Verify the underlying methodology, baseline, and exact reporting window with the founders."
                    ),
                    source_pages=[m.source_page],
                    conflicting_values=[_format_value_entry(m)],
                )
            )

    # Check document-level ambiguous claims if raw document is available
    if document is not None:
        for page in document.pages:
            for line in page.text.splitlines():
                clean = line.strip()
                if not clean:
                    continue
                if re.search(r"\b(10x|100x|guaranteed|infinite|unmatched)\b", clean, re.IGNORECASE) and not any(
                    clean in m.supporting_text for m in metrics
                ):
                    counter[0] += 1
                    findings.append(
                        InconsistencyFinding(
                            id=f"INC-{counter[0]:03d}",
                            category="Unsupported or Ambiguous Figures",
                            severity="LOW",
                            summary=f"Qualitative or unquantified claim on Page {page.page_number}: \"{clean}\"",
                            explanation=(
                                "This statement makes a strong performance or market claim without accompanying "
                                "supporting data in the slide text. Request supporting benchmarks or customer evidence."
                            ),
                            source_pages=[page.page_number],
                            conflicting_values=[
                                {
                                    "metric_name": "Qualitative Claim",
                                    "value": clean,
                                    "source_page": page.page_number,
                                    "supporting_text": clean,
                                }
                            ],
                        )
                    )

    return findings
