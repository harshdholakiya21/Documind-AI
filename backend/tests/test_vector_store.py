"""Tests for FAISS IndexFlatIP cosine similarity store and deletion."""

from pathlib import Path
import numpy as np

from app.rag.pdf_processor import TextChunk
from app.rag.vector_store import FAISSVectorStore


def test_faiss_add_search_persist_and_delete(tmp_path: Path):
    index_dir = tmp_path / "indexes"
    store = FAISSVectorStore(index_dir=index_dir, user_id="user-1", dimension=4)

    chunks = [
        TextChunk("d1_c0", "doc-1", "a.pdf", 1, 0, "Supervised learning uses labels"),
        TextChunk("d1_c1", "doc-1", "a.pdf", 2, 1, "Gradient descent minimizes loss"),
        TextChunk("d2_c0", "doc-2", "b.pdf", 1, 0, "Neural networks have layers"),
    ]
    vectors = np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ],
        dtype=np.float32,
    )

    added = store.add_chunks(chunks, vectors)
    assert added == 3
    assert store.count_chunks() == 3

    # Reload from disk to confirm persistence
    reloaded = FAISSVectorStore(index_dir=index_dir, user_id="user-1", dimension=4)
    assert reloaded.count_chunks() == 3

    # Query aligned with vector 1 ("Gradient descent")
    hits = reloaded.search(np.array([0.05, 0.99, 0.0, 0.0], dtype=np.float32), top_k=2)
    assert len(hits) == 2
    assert hits[0].chunk_id == "d1_c1"
    assert hits[0].score > 0.99

    # Filter by doc_ids=["doc-2"]
    filtered = reloaded.search(
        np.array([0.0, 0.5, 0.5, 0.0], dtype=np.float32),
        top_k=2,
        doc_ids=["doc-2"],
    )
    assert len(filtered) == 1
    assert filtered[0].doc_id == "doc-2"

    # Delete doc-1 and confirm only doc-2 remains
    removed = reloaded.delete_document("doc-1")
    assert removed == 2
    assert reloaded.count_chunks() == 1
    remaining_hits = reloaded.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), top_k=5)
    assert len(remaining_hits) == 1
    assert remaining_hits[0].doc_id == "doc-2"
