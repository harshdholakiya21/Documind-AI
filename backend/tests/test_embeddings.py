"""Tests for lightweight Gemini, SentenceTransformer, and hash embedders."""

import numpy as np
import pytest

from app.rag.embeddings import (
    GeminiEmbedder,
    LightweightHashEmbedder,
    SentenceTransformerEmbedder,
    create_embedder,
    resolve_embedding_provider,
)


def test_lightweight_hash_embedder_normalized_and_semantic():
    embedder = LightweightHashEmbedder(dimension=128)
    vecs = embedder.embed_texts(
        [
            "Supervised learning trains models on labeled datasets.",
            "Cooking pasta requires boiling salted water.",
        ]
    )
    assert vecs.shape == (2, 128)
    assert vecs.dtype == np.float32
    norms = np.linalg.norm(vecs, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)

    q = embedder.embed_query("supervised learning labeled")
    assert float(vecs[0] @ q) > float(vecs[1] @ q)


def test_gemini_embedder_batches_and_normalizes(monkeypatch: pytest.MonkeyPatch):
    embedder = GeminiEmbedder(
        api_key="fake-gemini-key",
        model_name="gemini-embedding-001",
        dimension=4,
        batch_size=2,
    )

    calls: list[tuple[int, str]] = []

    class FakeModels:
        def embed_content(self, model, contents, config):
            calls.append((len(contents), config.task_type))

            class Emb:
                def __init__(self, vals):
                    self.values = vals

            class Resp:
                def __init__(self, n):
                    self.embeddings = [Emb([3.0, 4.0, 0.0, 0.0]) for _ in range(n)]

            return Resp(len(contents))

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(embedder, "_get_client", lambda: FakeClient())

    vecs = embedder.embed_texts(["a", "b", "c", "d", "e"])
    assert vecs.shape == (5, 4)
    assert calls == [
        (2, "RETRIEVAL_DOCUMENT"),
        (2, "RETRIEVAL_DOCUMENT"),
        (1, "RETRIEVAL_DOCUMENT"),
    ]
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0, atol=1e-5)

    q = embedder.embed_query("hello")
    assert q.shape == (4,)
    assert calls[-1] == (1, "RETRIEVAL_QUERY")


def test_resolve_and_create_embedder():
    assert resolve_embedding_provider("auto", gemini_api_key="AIza123") == "gemini"
    assert resolve_embedding_provider("hash", gemini_api_key="AIza123") == "hash"

    emb_gemini = create_embedder(provider="auto", gemini_api_key="AIza123", dimension=384)
    assert isinstance(emb_gemini, GeminiEmbedder)

    emb_hash = create_embedder(provider="hash", dimension=128)
    assert isinstance(emb_hash, LightweightHashEmbedder)

    emb_st = create_embedder(provider="sentence_transformers")
    assert isinstance(emb_st, SentenceTransformerEmbedder)
