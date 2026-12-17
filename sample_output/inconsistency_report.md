# PitchGuard AI Analysis Report

- **File:** `sample_pitch_deck.pdf`
- **Total Pages:** 7
- **Company Name:** NovaPulse AI
- **Extraction Mode:** `local_fallback` (`local-regex-parser`)
- **Metrics Extracted:** 18
- **Items Flagged for Verification:** 12

## Extraction Notes
- GEMINI_API_KEY not configured; using local deterministic fallback.
- Extracted using local deterministic parser (no external LLM call made).

## Extracted Financial & Business Metrics

| Category | Metric | Value | Unit / Currency | Reporting Period | Page | Supporting Text |
|---|---|---|---|---|---:|---|
| `company_name` | Company Name | NovaPulse AI | N/A | Unspecified | 1 | Company: NovaPulse AI |
| `funding_ask` | Funding Ask | $3.0M | USD | Unspecified | 1 | Seed Round: Raising $3.0M at $20M pre-money valuation |
| `valuation` | Valuation | $20M | USD | Unspecified | 1 | Seed Round: Raising $3.0M at $20M pre-money valuation |
| `revenue` | Revenue | $1.8M | USD | FY2025 | 3 | FY2025 Revenue: $1.8M |
| `arr` | Annual Recurring Revenue (ARR) | $2.4M | USD | Q4 2025 | 3 | ARR: $2.4M (Q4 2025) |
| `users_customers` | Users / Customers | 12,000 active users | active users | Unspecified | 3 | 12,000 active users across 180 organizations |
| `growth_rate` | Growth Rate | 180% | % | YoY | 3 | 180% YoY growth in platform adoption |
| `users_customers` | Users / Customers | 420 paying customers | paying customers | annual | 4 | 420 paying customers on annual or monthly plans |
| `mrr` | Monthly Recurring Revenue (MRR) | $165K | USD | 2025 | 4 | MRR: $165K (December 2025) |
| `cac_ltv` | Customer Acquisition Cost (CAC) | $1,200 | USD | Unspecified | 4 | CAC: $1,200 |
| `cac_ltv` | Customer Lifetime Value (LTV) | $14,400 | USD | Unspecified | 4 | LTV: $14,400 |
| `cac_ltv` | CAC Payback Period | 7 months | months | Unspecified | 4 | Payback period: 7 months |
| `revenue` | Revenue | $2.2M | USD | FY2025 | 5 | FY2025 Revenue: $2.2M |
| `arr` | Annual Recurring Revenue (ARR) | $2.9M | USD | LTM | 5 | ARR: $2.9M (LTM) |
| `growth_rate` | Growth Rate | 140% | % | YoY | 5 | YoY growth: 140% in 2025 |
| `funding_ask` | Funding Ask | $4.5M | USD | Unspecified | 6 | Funding Ask: $4.5M Seed Round |
| `valuation` | Valuation | $28M | USD | Unspecified | 6 | Valuation: $28M post-money valuation |
| `revenue` | Revenue | $3.1M | USD | Unspecified | 7 | Revenue: ~$3.1M projected pipeline |

## Inconsistency & Verification Report

> **Note:** Flagged discrepancies indicate items that require founder clarification or supporting documentation. Differences across slides do not imply fraud.

### [HIGH] INC-001: Conflicting Revenue Figures
- **Summary:** Revenue values differ across slides: $1.8M (Page 3, FY2025), $2.2M (Page 5, FY2025), $3.1M (Page 7, period unspecified).
- **Source Pages:** 3, 5, 7
- **Why Verification Is Needed:** Different revenue figures appear across slides and require verification. This may reflect different reporting periods (e.g., LTM vs. full-year), recognized vs. contracted revenue, or an un-updated slide.
- **Referenced Figures:**
  - Page 3: `$1.8M` (FY2025) — "FY2025 Revenue: $1.8M"
  - Page 5: `$2.2M` (FY2025) — "FY2025 Revenue: $2.2M"
  - Page 7: `$3.1M` (Unspecified) — "Revenue: ~$3.1M projected pipeline"

### [MEDIUM] INC-002: Conflicting Revenue Figures
- **Summary:** ARR values differ across slides: $2.4M (Page 3, Q4 2025), $2.9M (Page 5, LTM).
- **Source Pages:** 3, 5
- **Why Verification Is Needed:** ARR figures differ across slides and require verification. Differences may stem from point-in-time run-rate vs. year-end ARR, or inclusion/exclusion of pending renewals.
- **Referenced Figures:**
  - Page 3: `$2.4M` (Q4 2025) — "ARR: $2.4M (Q4 2025)"
  - Page 5: `$2.9M` (LTM) — "ARR: $2.9M (LTM)"

### [MEDIUM] INC-003: Conflicting Revenue Figures
- **Summary:** Annualized MRR ($1,980,000 from $165K/mo on Page 4) differs from stated ARR ($2.4M on Page 3).
- **Source Pages:** 3, 4
- **Why Verification Is Needed:** Annualizing the stated MRR does not match the stated ARR and requires verification. This can occur if MRR and ARR were measured in different months, or if ARR includes annual-only contracts or committed expansion not yet reflected in MRR.
- **Referenced Figures:**
  - Page 4: `$165K` (2025) — "MRR: $165K (December 2025)"
  - Page 3: `$2.4M` (Q4 2025) — "ARR: $2.4M (Q4 2025)"

### [HIGH] INC-004: Conflicting Revenue Figures
- **Summary:** Annualized MRR ($1,980,000 from $165K/mo on Page 4) differs from stated ARR ($2.9M on Page 5).
- **Source Pages:** 4, 5
- **Why Verification Is Needed:** Annualizing the stated MRR does not match the stated ARR and requires verification. This can occur if MRR and ARR were measured in different months, or if ARR includes annual-only contracts or committed expansion not yet reflected in MRR.
- **Referenced Figures:**
  - Page 4: `$165K` (2025) — "MRR: $165K (December 2025)"
  - Page 5: `$2.9M` (LTM) — "ARR: $2.9M (LTM)"

### [HIGH] INC-005: Different User Counts
- **Summary:** User / Customer Count values differ across slides: 12,000 active users (Page 3, period unspecified), 420 paying customers (Page 4, annual).
- **Source Pages:** 3, 4
- **Why Verification Is Needed:** User or customer counts vary across slides and require verification. This may reflect a distinction between total registered users, monthly active users (MAU), and paying customers, or measurements taken at different dates.
- **Referenced Figures:**
  - Page 3: `12,000 active users` (Unspecified) — "12,000 active users across 180 organizations"
  - Page 4: `420 paying customers` (annual) — "420 paying customers on annual or monthly plans"

### [HIGH] INC-006: Inconsistent Growth Percentages
- **Summary:** Growth Rate values differ across slides: 180% (Page 3, YoY), 140% (Page 5, YoY).
- **Source Pages:** 3, 5
- **Why Verification Is Needed:** Growth percentages differ across slides and require verification. Differences may result from comparing YoY vs. MoM growth, revenue growth vs. user growth, or historical vs. projected rates.
- **Referenced Figures:**
  - Page 3: `180%` (YoY) — "180% YoY growth in platform adoption"
  - Page 5: `140%` (YoY) — "YoY growth: 140% in 2025"

### [HIGH] INC-007: Funding Ask Mismatch
- **Summary:** Funding Ask values differ across slides: $3.0M (Page 1, period unspecified), $4.5M (Page 6, period unspecified).
- **Source Pages:** 1, 6
- **Why Verification Is Needed:** The stated funding ask differs across slides and requires verification. This could indicate an un-updated target round size, inclusion of a greenshoe/oversubscription buffer, or a distinction between total round size and remaining allocation.
- **Referenced Figures:**
  - Page 1: `$3.0M` (Unspecified) — "Seed Round: Raising $3.0M at $20M pre-money valuation"
  - Page 6: `$4.5M` (Unspecified) — "Funding Ask: $4.5M Seed Round"

### [MEDIUM] INC-008: Different Reporting Periods
- **Summary:** Revenue metrics reference different or unspecified reporting periods: FY2025, UNSPECIFIED.
- **Source Pages:** 3, 5, 7
- **Why Verification Is Needed:** Comparing figures from different or unspecified reporting periods can create apparent discrepancies. Please verify the exact cut-off dates and time windows for each slide.
- **Referenced Figures:**
  - Page 3: `$1.8M` (FY2025) — "FY2025 Revenue: $1.8M"
  - Page 5: `$2.2M` (FY2025) — "FY2025 Revenue: $2.2M"
  - Page 7: `$3.1M` (Unspecified) — "Revenue: ~$3.1M projected pipeline"

### [MEDIUM] INC-009: Different Reporting Periods
- **Summary:** ARR metrics reference different or unspecified reporting periods: LTM, Q4 2025.
- **Source Pages:** 3, 5
- **Why Verification Is Needed:** Comparing figures from different or unspecified reporting periods can create apparent discrepancies. Please verify the exact cut-off dates and time windows for each slide.
- **Referenced Figures:**
  - Page 3: `$2.4M` (Q4 2025) — "ARR: $2.4M (Q4 2025)"
  - Page 5: `$2.9M` (LTM) — "ARR: $2.9M (LTM)"

### [MEDIUM] INC-010: Different Reporting Periods
- **Summary:** Users / Customers metrics reference different or unspecified reporting periods: ANNUAL, UNSPECIFIED.
- **Source Pages:** 3, 4
- **Why Verification Is Needed:** Comparing figures from different or unspecified reporting periods can create apparent discrepancies. Please verify the exact cut-off dates and time windows for each slide.
- **Referenced Figures:**
  - Page 3: `12,000 active users` (Unspecified) — "12,000 active users across 180 organizations"
  - Page 4: `420 paying customers` (annual) — "420 paying customers on annual or monthly plans"

### [LOW] INC-011: Unsupported or Ambiguous Figures
- **Summary:** Revenue ($3.1M) on Page 7 needs clarification (missing reporting period, uses approximate or forward-looking qualifier).
- **Source Pages:** 7
- **Why Verification Is Needed:** This figure lacks complete context or uses approximate/projected phrasing. Verify the underlying methodology, baseline, and exact reporting window with the founders.
- **Referenced Figures:**
  - Page 7: `$3.1M` (Unspecified) — "Revenue: ~$3.1M projected pipeline"

### [LOW] INC-012: Unsupported or Ambiguous Figures
- **Summary:** Qualitative or unquantified claim on Page 2: "10x faster anomaly detection than legacy monitoring tools."
- **Source Pages:** 2
- **Why Verification Is Needed:** This statement makes a strong performance or market claim without accompanying supporting data in the slide text. Request supporting benchmarks or customer evidence.
- **Referenced Figures:**
  - Page 2: `10x faster anomaly detection than legacy monitoring tools.` (Unspecified) — "10x faster anomaly detection than legacy monitoring tools."
