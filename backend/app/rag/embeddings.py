"""Text embedding providers: Gemini API (lightweight), Sentence Transformers, and NumPy fallback."""

import hashlib
import importlib.util
import threading
from typing import Literal, Protocol
import numpy as np


class EmbedderProtocol(Protocol):
    """Interface for dense text embedders."""

    @property
    def dimension(self) -> int: ...

    def embed_texts(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, query: str) -> np.ndarray: ...


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize each row of a 2D float32 array safely."""
    arr = np.asarray(matrix, dtype=np.float32)
    if arr.size == 0:
        return arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms > 0, norms, 1.0)
    return (arr / norms).astype(np.float32)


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
                    if hasattr(self._model, "get_embedding_dimension"):
                        self._dim = self._model.get_embedding_dimension()
                    else:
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
        return self.embed_texts([query])[0]


class GeminiEmbedder:
    """Lightweight cloud embedder using Gemini API (no PyTorch/RAM overhead on Render)."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-embedding-001",
        dimension: int = 384,
        batch_size: int = 50,
    ) -> None:
        self.api_key = api_key.strip()
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiEmbedder.")
        self.model_name = model_name
        self._dim = dimension
        self.batch_size = batch_size
        self._client = None
        self._lock = threading.Lock()

    def _get_client(self):
        if self._client is None:
            with self._lock:
                if self._client is None:
                    from google import genai

                    self._client = genai.Client(api_key=self.api_key)
        return self._client

    @property
    def dimension(self) -> int:
        return self._dim

    def _embed_batch(self, texts: list[str], task_type: str) -> np.ndarray:
        from google.genai import types

        client = self._get_client()
        all_rows: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            response = client.models.embed_content(
                model=self.model_name,
                contents=batch,
                config=types.EmbedContentConfig(
                    output_dimensionality=self._dim,
                    task_type=task_type,
                ),
            )
            all_rows.extend(emb.values for emb in response.embeddings)

        return _l2_normalize_rows(np.asarray(all_rows, dtype=np.float32))

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Encode document chunks with RETRIEVAL_DOCUMENT task optimization."""
        if not texts:
            return np.empty((0, self._dim), dtype=np.float32)
        return self._embed_batch(texts, task_type="RETRIEVAL_DOCUMENT")

    def embed_query(self, query: str) -> np.ndarray:
        """Encode a query with RETRIEVAL_QUERY task optimization."""
        return self._embed_batch([query], task_type="RETRIEVAL_QUERY")[0]


class LightweightHashEmbedder:
    """Zero-dependency NumPy token + character trigram embedder for low-RAM fallback."""

    def __init__(self, dimension: int = 384) -> None:
        self._dim = dimension

    @property
    def dimension(self) -> int:
        return self._dim

    def _encode_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self._dim, dtype=np.float32)
        words = [w.strip(".,!?:;()[]{}\"'`").lower() for w in text.split()]
        features: list[tuple[str, float]] = []
        for w in words:
            if not w:
                continue
            features.append((f"w:{w}", 2.0))
            if len(w) >= 3:
                for i in range(len(w) - 2):
                    features.append((f"g:{w[i:i+3]}", 0.5))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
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


def resolve_embedding_provider(
    provider: Literal["auto", "gemini", "sentence_transformers", "hash"],
    gemini_api_key: str = "",
) -> Literal["gemini", "sentence_transformers", "hash"]:
    """Resolve effective embedding provider without eagerly importing heavy ML libraries."""
    if provider != "auto":
        return provider
    if gemini_api_key.strip():
        return "gemini"
    if importlib.util.find_spec("sentence_transformers") is not None:
        return "sentence_transformers"
    return "hash"


def create_embedder(
    provider: Literal["auto", "gemini", "sentence_transformers", "hash"] = "auto",
    gemini_api_key: str = "",
    gemini_embedding_model: str = "gemini-embedding-001",
    st_model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    dimension: int = 384,
) -> EmbedderProtocol:
    """Construct the configured embedder."""
    effective = resolve_embedding_provider(provider, gemini_api_key=gemini_api_key)
    if effective == "gemini":
        return GeminiEmbedder(
            api_key=gemini_api_key,
            model_name=gemini_embedding_model,
            dimension=dimension,
        )
    if effective == "sentence_transformers":
        return SentenceTransformerEmbedder(model_name=st_model_name)
    return LightweightHashEmbedder(dimension=dimension)
