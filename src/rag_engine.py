"""RAG + FAISS vector retrieval and Q&A engine for pitch decks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import faiss
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from src.config import Settings, get_settings
from src.models import PDFDocument, RAGAnswer, RetrievedChunk


@dataclass
class DocumentChunk:
    """A text chunk with its 1-indexed source page."""

    chunk_id: int
    source_page: int
    text: str


def chunk_document(
    document: PDFDocument,
    chunk_size: int = 500,
    chunk_overlap: int = 100,
) -> list[DocumentChunk]:
    """Split each page's text into overlapping chunks, preserving source_page."""
    chunks: list[DocumentChunk] = []
    chunk_id = 0

    for page in document.pages:
        text = page.text.strip()
        if not text:
            continue

        if len(text) <= chunk_size:
            chunks.append(
                DocumentChunk(chunk_id=chunk_id, source_page=page.page_number, text=text)
            )
            chunk_id += 1
            continue

        start = 0
        step = max(1, chunk_size - chunk_overlap)
        while start < len(text):
            end = min(len(text), start + chunk_size)
            slice_text = text[start:end].strip()
            if slice_text:
                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        source_page=page.page_number,
                        text=slice_text,
                    )
                )
                chunk_id += 1
            if end >= len(text):
                break
            start += step

    return chunks


class EmbeddingBackend:
    """Configurable embedding generator with offline deterministic fallback."""

    def __init__(self, settings: Settings | None = None, dim: int = 512) -> None:
        self.settings = settings or get_settings()
        self.dim = dim
        self.provider = self.settings.embedding_provider
        self._vectorizer = HashingVectorizer(
            n_features=self.dim,
            alternate_sign=False,
            norm="l2",
            ngram_range=(1, 2),
            analyzer="word",
            stop_words="english",
        )
        self._st_model = None
        self.active_provider: str = "local_hashing"

    def embed(self, texts: list[str]) -> np.ndarray:
        """Generate L2-normalized float32 embeddings for a list of texts."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        if self.provider == "gemini" and self.settings.has_gemini_key:
            try:
                from google import genai

                client = genai.Client(api_key=self.settings.gemini_api_key)
                resp = client.models.embed_content(
                    model=self.settings.embedding_model,
                    contents=texts,
                )
                vectors = np.array([e.values for e in resp.embeddings], dtype=np.float32)
                faiss.normalize_L2(vectors)
                self.active_provider = f"gemini:{self.settings.embedding_model}"
                return vectors
            except Exception:
                pass

        if self.provider == "sentence_transformers":
            try:
                if self._st_model is None:
                    from sentence_transformers import SentenceTransformer

                    self._st_model = SentenceTransformer(self.settings.embedding_model)
                vectors = np.asarray(
                    self._st_model.encode(texts, normalize_embeddings=True),
                    dtype=np.float32,
                )
                self.active_provider = f"sentence_transformers:{self.settings.embedding_model}"
                return vectors
            except Exception:
                pass

        # Deterministic offline fallback using HashingVectorizer (word 1-2 grams)
        matrix = self._vectorizer.transform(texts).toarray().astype(np.float32)
        faiss.normalize_L2(matrix)
        self.active_provider = "local_hashing"
        return matrix


class PitchDeckRAG:
    """FAISS-backed retrieval and question-answering over a pitch deck."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.embedder = EmbeddingBackend(settings=self.settings)
        self.chunks: list[DocumentChunk] = []
        self.index: faiss.IndexFlatIP | None = None

    def build_index(self, document: PDFDocument) -> int:
        """Chunk the document, compute embeddings, and populate a FAISS index."""
        self.chunks = chunk_document(
            document,
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
        )
        if not self.chunks:
            self.index = None
            return 0

        texts = [c.text for c in self.chunks]
        vectors = self.embedder.embed(texts)
        dim = vectors.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(vectors)
        return len(self.chunks)

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """Return top-k most similar chunks with source page references."""
        if self.index is None or not self.chunks or not query.strip():
            return []

        k = min(top_k or self.settings.top_k_retrieval, len(self.chunks))
        q_vec = self.embedder.embed([query])
        scores, indices = self.index.search(q_vec, k)

        results: list[RetrievedChunk] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    source_page=chunk.source_page,
                    text=chunk.text,
                    score=round(float(score), 4),
                )
            )
        return results

    def answer_question(
        self,
        question: str,
        top_k: int | None = None,
        force_local: bool = False,
    ) -> RAGAnswer:
        """Answer a question about the pitch deck using retrieved FAISS context."""
        sources = self.retrieve(question, top_k=top_k)
        if not sources:
            return RAGAnswer(
                question=question,
                answer="No relevant text was found in the pitch deck to answer this question.",
                answer_mode="local_extractive",
                sources=[],
            )

        context_block = "\n\n".join(
            f"[Page {s.source_page}] {s.text}" for s in sources
        )

        if not force_local and self.settings.has_gemini_key:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self.settings.gemini_api_key)
                prompt = (
                    "Answer the user's question using ONLY the pitch deck excerpts below. "
                    "Always cite page numbers like (Page X). If the excerpts do not contain "
                    "the answer, state that clearly.\n\n"
                    f"Excerpts:\n{context_block}\n\nQuestion: {question}"
                )
                resp = client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.1),
                )
                if resp.text and resp.text.strip():
                    return RAGAnswer(
                        question=question,
                        answer=resp.text.strip(),
                        answer_mode="gemini_api",
                        sources=sources,
                    )
            except Exception:
                pass

        # Local extractive fallback
        best = sources[:2]
        snippets = "\n".join(
            f"- **Page {s.source_page}** (score {s.score:.2f}): {s.text[:280].replace(chr(10), ' ')}"
            for s in best
        )
        answer_text = (
            "Based on the most relevant slides retrieved from the pitch deck:\n\n"
            f"{snippets}"
        )
        return RAGAnswer(
            question=question,
            answer=answer_text,
            answer_mode="local_extractive",
            sources=sources,
        )
