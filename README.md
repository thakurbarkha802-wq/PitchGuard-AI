# PitchGuard AI

**AI-powered startup pitch deck analyzer** that extracts structured financial and business metrics from PDF pitch decks, flags cross-slide inconsistencies for due-diligence verification, and provides a FAISS-backed RAG Q&A interface.

---

## Problem Statement

Investors, analysts, and accelerators review dozens of startup pitch decks each week. Critical metrics—revenue, ARR/MRR, user counts, growth rates, funding asks, valuations, and unit economics—are often scattered across slides with varying reporting periods or un-updated figures. Manually cross-checking every slide is slow and error-prone.

**PitchGuard AI** automates first-pass pitch deck due diligence by:
1. Extracting text page by page while preserving slide/page references.
2. Structuring key financial and business metrics into normalized JSON with exact supporting quotes.
3. Comparing metrics across slides to flag discrepancies, reporting-period mismatches, and ambiguous claims—explaining *why* each item needs verification without making accusatory claims.
4. Indexing the deck into FAISS so analysts can ask natural-language questions with page-level citations.

---

## Architecture

```
PDF Pitch Deck
      │
      ▼
[1. PDF Processor] (src/pdf_processor.py)
  • PyMuPDF page-by-page extraction (1-indexed)
  • Optional pytesseract OCR fallback for low-text/scanned pages
      │
      ├──────────────────────────────────────────┐
      ▼                                          ▼
[2. Metric Extractor] (src/extractor.py)    [4. RAG + FAISS Engine] (src/rag_engine.py)
  • Google Gemini API (structured JSON)       • Overlapping page-aware chunking
  • Deterministic local regex/context         • Configurable embeddings
    fallback when API key is unavailable        (local_tfidf / gemini / sentence_transformers)
      │                                       • FAISS IndexFlatIP similarity search
      ▼                                          │
[3. Inconsistency Detector]                      │
  (src/inconsistency_detector.py)                │
  • Revenue / ARR / MRR & MRR*12 vs ARR          │
  • User vs customer count differences           │
  • Growth rate & funding ask mismatches         │
  • Reporting period & ambiguity checks          │
      │                                          │
      └──────────────────┬───────────────────────┘
                         ▼
               [5. Streamlit Dashboard] (app.py)
                 • Metrics table, severity-labeled flags,
                   RAG Q&A, JSON & Markdown report downloads
```

---

## Tech Stack

- **PDF Processing:** PyMuPDF (`fitz`), Pillow, `pytesseract` (optional OCR)
- **LLM & Extraction:** Google Gemini API (`google-genai`), Pydantic v2, deterministic local regex fallback
- **Vector Search & RAG:** FAISS (`faiss-cpu`), NumPy, scikit-learn (`HashingVectorizer`)
- **Frontend:** Streamlit, Pandas
- **Testing:** `pytest`

---

## Installation

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt
```

*(Optional)* For scanned PDF OCR support, install [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) on your system and set `TESSERACT_CMD` in `.env` if it is not on your `PATH`.

---

## Environment Variables

Copy `.env.example` to `.env` and configure as needed:

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(unset)* | Google Gemini API key. If unset, PitchGuard AI automatically uses the local deterministic fallback. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model used for structured extraction and RAG Q&A. |
| `EMBEDDING_PROVIDER` | `local_tfidf` | Embedding backend for FAISS (`local_tfidf`, `gemini`, or `sentence_transformers`). |
| `EMBEDDING_MODEL` | `text-embedding-004` | Embedding model name when using `gemini` or `sentence_transformers`. |
| `TESSERACT_CMD` | *(unset)* | Optional path to `tesseract.exe` on Windows for OCR fallback. |

> **Security:** Never commit `.env` or API keys. `.gitignore` excludes `.env` and key files.

---

## Execution Instructions

### 1. Run the Streamlit Dashboard
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Upload any PDF pitch deck in the sidebar, or click **Load Fictional Sample Deck** to inspect the built-in sample.

### 2. Generate Sample Pitch Deck & Run Pipeline CLI
```powershell
.\.venv\Scripts\python.exe scripts/generate_sample_and_run.py
```

### 3. Run the Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Sample Output

A clearly labeled fictional pitch deck (**NovaPulse AI**) with deliberate cross-slide inconsistencies is included in `sample_output/`:
- `sample_output/sample_pitch_deck.pdf` — 7-slide fictional startup deck
- `sample_output/extracted_metrics.json` — Structured metrics JSON with values, units, reporting periods, page numbers, and exact supporting text
- `sample_output/inconsistency_report.md` — Markdown verification report with `HIGH` / `MEDIUM` / `LOW` severity flags
- `sample_output/pipeline_evidence.txt` — CLI execution summary and FAISS RAG retrieval evidence

---

## Limitations

- **Scanned PDFs:** OCR fallback requires the external Tesseract binary; image-only PDFs without Tesseract installed will emit a warning and yield empty text.
- **Local Fallback Scope:** When `GEMINI_API_KEY` is not provided, extraction relies on deterministic regex and keyword heuristics, which may miss highly unconventional phrasing or complex tables compared to an LLM.
- **Verification Scope:** Inconsistency flags identify numerical or period discrepancies across slides for human review; they do not audit external financial statements or imply fraud.
