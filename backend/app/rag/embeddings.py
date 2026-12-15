"""Text embedding generation using Sentence Transformers."""

from typing import Protocol
import threading
import numpy as np


class EmbedderProtocol(Protocol):
    """Interface for dense text embedders."""

    @property
    def dimension(self) -> int: ...

    def embed_texts(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, query: str) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """Lazy-loaded SentenceTransformer wrapper producing L2-normalized float32 embeddings."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None
        self._dim: int | None = None
        self._lock = threading.Lock()

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    self._model = SentenceTransformer(self.model_name)
                    self._dim = self._model.get_sentence_embedding_dimension()
        return self._model

    @property
    def dimension(self) -> int:
        if self._dim is None:
            self._get_model()
        assert self._dim is not None
        return int(self._dim)

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Encode a list of documents/chunks into normalized float32 vectors."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        model = self._get_model()
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Encode a single search query into a normalized 1D float32 vector."""
        vectors = self.embed_texts([query])
        return vectors[0]
