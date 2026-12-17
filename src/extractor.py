"""Structured metric extraction using Google Gemini API with local deterministic fallback."""

from __future__ import annotations

import json
import re
from typing import Any

from src.config import Settings, get_settings
from src.models import ExtractedMetric, ExtractionResult, PDFDocument

_CURRENCY_SYMBOLS = {
    "$": "USD",
    "USD": "USD",
    "€": "EUR",
    "EUR": "EUR",
    "£": "GBP",
    "GBP": "GBP",
    "₹": "INR",
    "INR": "INR",
}

_MULTIPLIERS = {
    "k": 1_000.0,
    "thousand": 1_000.0,
    "m": 1_000_000.0,
    "mn": 1_000_000.0,
    "million": 1_000_000.0,
    "b": 1_000_000_000.0,
    "bn": 1_000_000_000.0,
    "billion": 1_000_000_000.0,
}

_PERIOD_PATTERN = re.compile(
    r"\b(FY\s*20\d{2}|Q[1-4]\s*20\d{2}|LTM|TTM|YTD|YoY|MoM|Annual(?:ly)?|Monthly|20\d{2})\b",
    re.IGNORECASE,
)

_MONEY_PATTERN = re.compile(
    r"(?P<curr>[$€£₹]|USD|EUR|GBP|INR)?\s*"
    r"(?P<num>\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*"
    r"(?P<mult>billion|bn|b|million|mn|m|thousand|k)?\b",
    re.IGNORECASE,
)

_COUNT_PATTERN = re.compile(
    r"(?P<num>\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*"
    r"(?P<mult>million|mn|m|thousand|k)?\s*"
    r"(?P<label>active\s+users|monthly\s+active\s+users|mau|dau|paying\s+customers|enterprise\s+customers|customers|users|clients|accounts)\b",
    re.IGNORECASE,
)


def _normalize_number(num_str: str, mult_str: str | None) -> float | None:
    try:
        base = float(num_str.replace(",", ""))
    except ValueError:
        return None
    if mult_str:
        factor = _MULTIPLIERS.get(mult_str.lower(), 1.0)
        base *= factor
    return base


def _extract_period(text: str) -> str | None:
    match = _PERIOD_PATTERN.search(text)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def _detect_currency(curr: str | None, text: str) -> str:
    if curr:
        return _CURRENCY_SYMBOLS.get(curr.upper(), _CURRENCY_SYMBOLS.get(curr, curr.upper()))
    for sym, code in _CURRENCY_SYMBOLS.items():
        if sym in text:
            return code
    return "USD"


def _find_money_in_line(line: str, keyword_pattern: str | None = None) -> tuple[str, float, str] | None:
    """Return (display_value, numeric_value, currency) for the strongest money match in a line.

    If keyword_pattern is provided, prefers the money match closest to the keyword.
    """
    matches: list[tuple[int, str, float, str]] = []
    for match in _MONEY_PATTERN.finditer(line):
        curr = match.group("curr")
        mult = match.group("mult")
        num_str = match.group("num")
        # Require either currency symbol/code or scale suffix to avoid matching plain years like 2025
        if not curr and not mult:
            continue
        numeric = _normalize_number(num_str, mult)
        if numeric is None:
            continue
        currency = _detect_currency(curr, line)
        display = match.group(0).strip()
        matches.append((match.start(), display, numeric, currency))

    if not matches:
        return None
    if keyword_pattern and len(matches) > 1:
        kw_match = re.search(keyword_pattern, line, re.IGNORECASE)
        if kw_match:
            kw_pos = kw_match.start()
            best = min(matches, key=lambda m: abs(m[0] - kw_pos))
            return best[1], best[2], best[3]
    _, display, numeric, currency = matches[0]
    return display, numeric, currency


def _extract_company_name(document: PDFDocument) -> tuple[str | None, int, str]:
    """Infer company name from the first page or explicit labels."""
    for page in document.pages:
        lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
        for line in lines:
            m = re.match(r"^(?:company(?:\s+name)?|startup)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
            if m:
                name = m.group(1).strip()
                return name, page.page_number, line
        if page.page_number == 1 and lines:
            for line in lines[:5]:
                cleaned = re.sub(
                    r"\b(fictional\s+sample\s+pitch\s+deck|pitch\s+deck|investor\s+deck|confidential|seed\s+round|series\s+[a-z])\b",
                    "",
                    line,
                    flags=re.IGNORECASE,
                ).strip(" -:|–—")
                if 2 <= len(cleaned) <= 60 and not re.search(r"\d{4}", cleaned):
                    return cleaned, 1, line
    return None, 1, ""


def extract_metrics_local(document: PDFDocument, notes: list[str] | None = None) -> ExtractionResult:
    """Deterministic local fallback extractor using regex and slide context."""
    metrics: list[ExtractedMetric] = []
    seen_keys: set[tuple[str, int, str]] = set()

    company_name, comp_page, comp_text = _extract_company_name(document)
    if company_name:
        metrics.append(
            ExtractedMetric(
                category="company_name",
                metric_name="Company Name",
                value=company_name,
                numeric_value=None,
                unit_currency=None,
                reporting_period=None,
                source_page=comp_page,
                supporting_text=comp_text,
                confidence="high",
            )
        )

    def add_metric(metric: ExtractedMetric) -> None:
        key = (metric.category, metric.source_page, metric.supporting_text)
        if key not in seen_keys:
            seen_keys.add(key)
            metrics.append(metric)

    for page in document.pages:
        lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
        for line in lines:
            lower = line.lower()
            period = _extract_period(line)

            # 1. MRR / ARR
            if re.search(r"\bmrr\b|monthly\s+recurring\s+revenue", lower):
                money = _find_money_in_line(line)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="mrr",
                            metric_name="Monthly Recurring Revenue (MRR)",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period or "Monthly",
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            if re.search(r"\barr\b|annual\s+recurring\s+revenue", lower):
                money = _find_money_in_line(line)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="arr",
                            metric_name="Annual Recurring Revenue (ARR)",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period or "Annual",
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 2. General Revenue (excluding pure MRR/ARR-only mentions unless "revenue" is standalone)
            if "revenue" in lower and not re.search(r"\b(mrr|arr|monthly\s+recurring\s+revenue|annual\s+recurring\s+revenue)\b", lower):
                money = _find_money_in_line(line)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="revenue",
                            metric_name="Revenue",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 3. Users / Customers
            for cmatch in _COUNT_PATTERN.finditer(line):
                num = _normalize_number(cmatch.group("num"), cmatch.group("mult"))
                if num is not None:
                    label = cmatch.group("label").strip()
                    add_metric(
                        ExtractedMetric(
                            category="users_customers",
                            metric_name="Users / Customers",
                            value=cmatch.group(0).strip(),
                            numeric_value=num,
                            unit_currency=label.lower(),
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 4. Funding Ask
            ask_kw = r"\b(funding\s+ask|raising|seek(?:ing)?|target\s+raise|seed\s+round|series\s+[a-z]|round\s+size|use\s+of\s+funds)\b"
            if re.search(ask_kw, lower):
                money = _find_money_in_line(line, keyword_pattern=ask_kw)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="funding_ask",
                            metric_name="Funding Ask",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 5. Valuation
            val_kw = r"\b(valuation|pre-money|post-money|valuation\s+cap)\b"
            if re.search(val_kw, lower):
                money = _find_money_in_line(line, keyword_pattern=val_kw)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="valuation",
                            metric_name="Valuation",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 6. Growth Rate
            if re.search(r"\b(growth|grew|growing|cagr|yoy|mom)\b", lower):
                pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", line)
                if pct_match:
                    pct_val = float(pct_match.group(1))
                    add_metric(
                        ExtractedMetric(
                            category="growth_rate",
                            metric_name="Growth Rate",
                            value=f"{pct_val:g}%",
                            numeric_value=pct_val,
                            unit_currency="%",
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )

            # 7. Customer Acquisition Metrics (CAC, LTV, Payback)
            if re.search(r"\bcac\b|customer\s+acquisition\s+cost", lower):
                money = _find_money_in_line(line)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="cac_ltv",
                            metric_name="Customer Acquisition Cost (CAC)",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )
            if re.search(r"\bltv\b|lifetime\s+value", lower):
                money = _find_money_in_line(line)
                if money:
                    disp, num, curr = money
                    add_metric(
                        ExtractedMetric(
                            category="cac_ltv",
                            metric_name="Customer Lifetime Value (LTV)",
                            value=disp,
                            numeric_value=num,
                            unit_currency=curr,
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="high",
                        )
                    )
            if re.search(r"\bpayback\b", lower):
                pb_match = re.search(r"(\d+(?:\.\d+)?)\s*(months?|mos?)", lower)
                if pb_match:
                    months = float(pb_match.group(1))
                    add_metric(
                        ExtractedMetric(
                            category="cac_ltv",
                            metric_name="CAC Payback Period",
                            value=f"{months:g} months",
                            numeric_value=months,
                            unit_currency="months",
                            reporting_period=period,
                            source_page=page.page_number,
                            supporting_text=line,
                            confidence="medium",
                        )
                    )

    result_notes = list(notes or [])
    result_notes.append(
        "Extracted using local deterministic parser (no external LLM call made)."
    )
    return ExtractionResult(
        company_name=company_name,
        extraction_mode="local_fallback",
        model_used="local-regex-parser",
        metrics=metrics,
        notes=result_notes,
    )


def _build_gemini_prompt(document: PDFDocument) -> str:
    pages_text = "\n\n".join(
        f"[Page {p.page_number}]\n{p.text}" for p in document.pages if p.text.strip()
    )
    return f"""You are a financial due-diligence analyst extracting structured metrics from a startup pitch deck.
Extract ONLY metrics explicitly present in the text below. Do NOT invent or extrapolate numbers.

Return valid JSON matching this exact structure:
{{
  "company_name": "string or null",
  "metrics": [
    {{
      "category": "one of: company_name, revenue, mrr, arr, users_customers, funding_ask, valuation, growth_rate, cac_ltv",
      "metric_name": "human-readable metric name",
      "value": "value as stated",
      "numeric_value": 12345.0,
      "unit_currency": "USD, EUR, %, users, customers, months, or null",
      "reporting_period": "e.g., FY2025, Q4 2025, LTM, Monthly, Annual, or null",
      "source_page": 1,
      "supporting_text": "exact quote from that page",
      "confidence": "high | medium | low"
    }}
  ]
}}

Pitch Deck Content:
{pages_text}
"""


def extract_metrics(
    document: PDFDocument,
    settings: Settings | None = None,
    force_local: bool = False,
) -> ExtractionResult:
    """Extract structured metrics using Gemini API if configured, else local fallback."""
    cfg = settings or get_settings()

    if force_local or not cfg.has_gemini_key:
        reason = (
            "Local fallback explicitly requested."
            if force_local
            else "GEMINI_API_KEY not configured; using local deterministic fallback."
        )
        return extract_metrics_local(document, notes=[reason])

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=cfg.gemini_api_key)
        prompt = _build_gemini_prompt(document)
        response = client.models.generate_content(
            model=cfg.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        raw_json = response.text or "{}"
        parsed: dict[str, Any] = json.loads(raw_json)
        raw_metrics = parsed.get("metrics", [])
        metrics = [ExtractedMetric(**m) for m in raw_metrics]
        return ExtractionResult(
            company_name=parsed.get("company_name"),
            extraction_mode="gemini_api",
            model_used=cfg.gemini_model,
            metrics=metrics,
            notes=[f"Extracted via Google Gemini API ({cfg.gemini_model})."],
        )
    except Exception as exc:
        fallback_note = (
            f"Gemini API call failed ({type(exc).__name__}: {exc}); "
            "fell back to local deterministic parser."
        )
        return extract_metrics_local(document, notes=[fallback_note])
