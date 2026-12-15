"""FAISS vector database with cosine similarity search and disk persistence."""

from dataclasses import dataclass
import json
from pathlib import Path
import threading
import faiss
import numpy as np

from app.rag.pdf_processor import TextChunk


@dataclass(frozen=True)
class SearchResult:
    """Single vector search match with similarity score and chunk metadata."""

    chunk_id: str
    doc_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str
    score: float


class FAISSVectorStore:
    """Per-user FAISS IndexFlatIP (cosine similarity) store persisted on disk."""

    _locks_guard = threading.Lock()
    _path_locks: dict[str, threading.RLock] = {}

    def __init__(self, index_dir: Path | str, user_id: str, dimension: int) -> None:
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.user_id = user_id
        self.dimension = dimension
        self.index_path = self.index_dir / f"{user_id}.faiss"
        self.meta_path = self.index_dir / f"{user_id}.meta.json"
        self._lock = self._get_lock(str(self.index_path.resolve()))
        self._index: faiss.IndexFlatIP | None = None
        self._metadata: list[dict] = []
        self._load()

    @classmethod
    def _get_lock(cls, key: str) -> threading.RLock:
        with cls._locks_guard:
            if key not in cls._path_locks:
                cls._path_locks[key] = threading.RLock()
            return cls._path_locks[key]

    def _load(self) -> None:
        with self._lock:
            if self.index_path.exists() and self.meta_path.exists():
                self._index = faiss.read_index(str(self.index_path))
                with self.meta_path.open("r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
                if self._index.d != self.dimension:
                    raise ValueError(
                        f"FAISS index dimension mismatch ({self._index.d} != {self.dimension})"
                    )
            else:
                self._index = faiss.IndexFlatIP(self.dimension)
                self._metadata = []

    def _save(self) -> None:
        assert self._index is not None
        if len(self._metadata) == 0:
            if self.index_path.exists():
                self.index_path.unlink()
            if self.meta_path.exists():
                self.meta_path.unlink()
            return
        faiss.write_index(self._index, str(self.index_path))
        with self.meta_path.open("w", encoding="utf-8") as f:
            json.dump(self._metadata, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        arr = np.ascontiguousarray(arr)
        faiss.normalize_L2(arr)
        return arr

    def count_chunks(self) -> int:
        """Return total indexed chunks for this user."""
        with self._lock:
            return len(self._metadata)

    def add_chunks(self, chunks: list[TextChunk], vectors: np.ndarray) -> int:
        """Add document chunks and their embeddings to the FAISS index."""
        if not chunks:
            return 0
        norm_vecs = self._normalize(vectors)
        if norm_vecs.shape[0] != len(chunks):
            raise ValueError("Number of vectors must match number of chunks.")
        if norm_vecs.shape[1] != self.dimension:
            raise ValueError(
                f"Vector dimension {norm_vecs.shape[1]} does not match {self.dimension}."
            )

        with self._lock:
            assert self._index is not None
            self._index.add(norm_vecs)
            for chunk in chunks:
                self._metadata.append(
                    {
                        "chunk_id": chunk.chunk_id,
                        "doc_id": chunk.doc_id,
                        "filename": chunk.filename,
                        "page_number": chunk.page_number,
                        "chunk_index": chunk.chunk_index,
                        "text": chunk.text,
                    }
                )
            self._save()
            return len(chunks)

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
        doc_ids: list[str] | None = None,
    ) -> list[SearchResult]:
        """Search top-k chunks by cosine similarity, optionally filtered by doc_ids."""
        with self._lock:
            assert self._index is not None
            total = self._index.ntotal
            if total == 0 or top_k <= 0:
                return []

            q = self._normalize(query_vector)
            allowed = set(doc_ids) if doc_ids else None
            # When filtering by specific documents, search all vectors so matching docs aren't missed
            k = total if allowed is not None else min(top_k, total)

            scores, indices = self._index.search(q, k)
            results: list[SearchResult] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self._metadata):
                    continue
                meta = self._metadata[idx]
                if allowed is not None and meta["doc_id"] not in allowed:
                    continue
                results.append(
                    SearchResult(
                        chunk_id=meta["chunk_id"],
                        doc_id=meta["doc_id"],
                        filename=meta["filename"],
                        page_number=int(meta["page_number"]),
                        chunk_index=int(meta["chunk_index"]),
                        text=meta["text"],
                        score=float(max(min(score, 1.0), -1.0)),
                    )
                )
                if len(results) >= top_k:
                    break
            return results

    def delete_document(self, doc_id: str) -> int:
        """Remove all vectors belonging to doc_id and rebuild the user's index."""
        with self._lock:
            assert self._index is not None
            if not self._metadata:
                return 0

            keep_indices: list[int] = []
            keep_meta: list[dict] = []
            removed = 0

            for i, meta in enumerate(self._metadata):
                if meta["doc_id"] == doc_id:
                    removed += 1
                else:
                    keep_indices.append(i)
                    keep_meta.append(meta)

            if removed == 0:
                return 0

            new_index = faiss.IndexFlatIP(self.dimension)
            if keep_indices:
                vectors = np.vstack([self._index.reconstruct(i) for i in keep_indices]).astype(
                    np.float32
                )
                new_index.add(vectors)

            self._index = new_index
            self._metadata = keep_meta
            self._save()
            return removed
