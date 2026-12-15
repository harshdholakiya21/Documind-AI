"""Shared pytest fixtures for DocuMind AI unit and API tests."""

import hashlib
from pathlib import Path
import pymupdf
import numpy as np
import pytest

from app.rag.llm import AnswerGenerator
from app.rag.pipeline import RAGPipeline


class DeterministicHashEmbedder:
    """Fast bag-of-words hashed embedder for deterministic offline RAG testing."""

    def __init__(self, dim: int = 64) -> None:
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    def _encode_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self._dim, dtype=np.float32)
        tokens = [t.strip(".,!?:;()[]{}\"'").lower() for t in text.split()]
        for token in tokens:
            if not token:
                continue
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        else:
            vec[0] = 1.0
        return vec

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self._dim), dtype=np.float32)
        return np.vstack([self._encode_one(t) for t in texts]).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self._encode_one(query)


def build_sample_pdf(path: Path, pages_text: list[str]) -> Path:
    """Create a multi-page PDF file using PyMuPDF."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 540, 760), text, fontsize=11)
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture
def fake_embedder() -> DeterministicHashEmbedder:
    return DeterministicHashEmbedder(dim=64)


@pytest.fixture
def sample_ml_pdf(tmp_path: Path) -> Path:
    pages = [
        (
            "Chapter 1: Supervised Learning\n\n"
            "Supervised learning trains models on labeled datasets where each input has a known target output. "
            "Common tasks include classification and regression."
        ),
        (
            "Chapter 2: Gradient Descent\n\n"
            "Gradient descent is an iterative optimization algorithm that minimizes a loss function "
            "by updating parameters in the opposite direction of the gradient."
        ),
        (
            "Chapter 3: Limitations and Hallucinations\n\n"
            "Large language models may hallucinate facts when not grounded in retrieved evidence. "
            "Context window size and stale training cutoffs are key limitations."
        ),
    ]
    return build_sample_pdf(tmp_path / "ml_notes.pdf", pages)


@pytest.fixture
def rag_pipeline(tmp_path: Path, fake_embedder: DeterministicHashEmbedder) -> RAGPipeline:
    return RAGPipeline(
        embedder=fake_embedder,
        indexes_dir=tmp_path / "indexes",
        generator=AnswerGenerator(api_key=""),
        chunk_size=300,
        chunk_overlap=50,
        default_top_k=3,
    )
