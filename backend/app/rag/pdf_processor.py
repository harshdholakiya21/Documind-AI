"""PDF text extraction and overlapping chunking using PyMuPDF."""

from dataclasses import dataclass
from pathlib import Path
import re
import pymupdf


@dataclass(frozen=True)
class ExtractedPage:
    """Text extracted from a single PDF page (1-indexed)."""

    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    """A text chunk linked to its source document and page."""

    chunk_id: str
    doc_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str


def _clean_page_text(raw_text: str) -> str:
    """Normalize PDF whitespace while keeping paragraph breaks intact."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse spaces/tabs within lines
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    # Collapse 3+ consecutive newlines to paragraph break
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pages_from_pdf(pdf_path: Path | str) -> tuple[int, list[ExtractedPage]]:
    """Extract cleaned text from every non-empty page of a PDF file."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {path}")

    pages: list[ExtractedPage] = []
    with pymupdf.open(str(path)) as doc:
        total_pages = len(doc)
        for idx, page in enumerate(doc, start=1):
            cleaned = _clean_page_text(page.get_text("text"))
            if cleaned:
                pages.append(ExtractedPage(page_number=idx, text=cleaned))

    return total_pages, pages


def chunk_text(text: str, chunk_size: int = 700, chunk_overlap: int = 120) -> list[str]:
    """Split text into overlapping chunks preferring paragraph/sentence boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    n = len(cleaned)
    start = 0

    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            window = cleaned[start:end]
            # Prefer paragraph, then sentence, then space boundary in the second half of the window
            min_cut = max(chunk_size // 2, 1)
            cut = -1
            for sep in ("\n\n", ". ", "? ", "! ", "\n", " "):
                pos = window.rfind(sep, min_cut)
                if pos != -1:
                    cut = pos + len(sep)
                    break
            if cut > 0:
                end = start + cut

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= n:
            break

        next_start = max(end - chunk_overlap, start + 1)
        start = next_start

    return chunks


def process_pdf(
    pdf_path: Path | str,
    doc_id: str,
    filename: str,
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> tuple[int, list[TextChunk]]:
    """Extract PDF pages and produce page-attributed TextChunk objects."""
    total_pages, pages = extract_pages_from_pdf(pdf_path)
    all_chunks: list[TextChunk] = []
    running_index = 0

    for page in pages:
        page_chunks = chunk_text(page.text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for piece in page_chunks:
            chunk_id = f"{doc_id}_c{running_index}"
            all_chunks.append(
                TextChunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    filename=filename,
                    page_number=page.page_number,
                    chunk_index=running_index,
                    text=piece,
                )
            )
            running_index += 1

    return total_pages, all_chunks
