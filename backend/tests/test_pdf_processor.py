"""Tests for PyMuPDF extraction and overlapping text chunking."""

from pathlib import Path
import pytest

from app.rag.pdf_processor import chunk_text, extract_pages_from_pdf, process_pdf
from tests.conftest import build_sample_pdf


def test_chunk_text_with_overlap_preserves_content():
    text = "Sentence one about machine learning. " * 20
    chunks = chunk_text(text, chunk_size=150, chunk_overlap=30)
    assert len(chunks) > 1
    assert all(len(c) <= 150 for c in chunks)
    # Adjacent chunks should share overlapping ending/starting words
    assert chunks[0][-20:].strip() in chunks[1] or chunks[1][:20].strip() in chunks[0]


def test_chunk_text_rejects_invalid_params():
    with pytest.raises(ValueError):
        chunk_text("hello", chunk_size=0, chunk_overlap=0)
    with pytest.raises(ValueError):
        chunk_text("hello", chunk_size=100, chunk_overlap=100)


def test_extract_and_process_pdf_preserves_page_numbers(sample_ml_pdf: Path):
    total_pages, pages = extract_pages_from_pdf(sample_ml_pdf)
    assert total_pages == 3
    assert [p.page_number for p in pages] == [1, 2, 3]
    assert "Supervised learning" in pages[0].text
    assert "Gradient descent" in pages[1].text

    doc_pages, chunks = process_pdf(
        pdf_path=sample_ml_pdf,
        doc_id="doc-1",
        filename="ml_notes.pdf",
        chunk_size=160,
        chunk_overlap=30,
    )
    assert doc_pages == 3
    assert len(chunks) >= 3
    assert {c.page_number for c in chunks} == {1, 2, 3}
    assert all(c.doc_id == "doc-1" and c.filename == "ml_notes.pdf" for c in chunks)


def test_extract_skips_blank_pages(tmp_path: Path):
    pdf_path = build_sample_pdf(
        tmp_path / "with_blank.pdf",
        ["Page one content", "   ", "Page three content"],
    )
    total_pages, pages = extract_pages_from_pdf(pdf_path)
    assert total_pages == 3
    assert [p.page_number for p in pages] == [1, 3]
