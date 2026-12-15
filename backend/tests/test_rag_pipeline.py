"""Tests for end-to-end RAG ingestion, retrieval, and grounded prompting."""

from pathlib import Path

from app.rag.llm import build_rag_prompt
from app.rag.pipeline import RAGPipeline


def test_rag_pipeline_ingest_retrieve_and_extractive_answer(
    rag_pipeline: RAGPipeline,
    sample_ml_pdf: Path,
):
    pages, chunks = rag_pipeline.ingest_document(
        user_id="u1",
        doc_id="doc-ml",
        filename="ml_notes.pdf",
        pdf_path=sample_ml_pdf,
    )
    assert pages == 3
    assert chunks >= 3

    answer, sources, mode = rag_pipeline.answer_question(
        user_id="u1",
        question="What is gradient descent and how does it minimize loss?",
    )
    assert mode == "extractive_fallback"
    assert len(sources) >= 1
    assert sources[0].page_number == 2
    assert "gradient descent" in sources[0].excerpt.lower()
    assert "[Source: ml_notes.pdf, p.2]" in answer


def test_rag_pipeline_no_context_when_user_has_no_docs(rag_pipeline: RAGPipeline):
    answer, sources, mode = rag_pipeline.answer_question(
        user_id="empty-user",
        question="Explain supervised learning",
    )
    assert mode == "no_context"
    assert sources == []
    assert "could not find" in answer.lower()


def test_build_rag_prompt_includes_citations_and_history(
    rag_pipeline: RAGPipeline,
    sample_ml_pdf: Path,
):
    rag_pipeline.ingest_document("u2", "doc-ml", "ml_notes.pdf", sample_ml_pdf)
    sources = rag_pipeline.retrieve("u2", "limitations hallucinations")
    prompt = build_rag_prompt(
        question="What are the limitations?",
        sources=sources,
        history=[{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
    )
    assert "ml_notes.pdf" in prompt
    assert "Recent Conversation:" in prompt
    assert "User Question: What are the limitations?" in prompt
