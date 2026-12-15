"""End-to-end Retrieval-Augmented Generation (RAG) orchestrator."""

from pathlib import Path
from typing import Literal

from app.models.schemas import SourceCitation
from app.rag.embeddings import EmbedderProtocol
from app.rag.llm import AnswerGenerator
from app.rag.pdf_processor import process_pdf
from app.rag.vector_store import FAISSVectorStore


class RAGPipeline:
    """Coordinates PDF ingestion, FAISS retrieval, and Gemini grounded QA."""

    def __init__(
        self,
        embedder: EmbedderProtocol,
        indexes_dir: Path | str,
        generator: AnswerGenerator,
        chunk_size: int = 700,
        chunk_overlap: int = 120,
        default_top_k: int = 5,
    ) -> None:
        self.embedder = embedder
        self.indexes_dir = Path(indexes_dir)
        self.indexes_dir.mkdir(parents=True, exist_ok=True)
        self.generator = generator
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.default_top_k = default_top_k

    def _store_for_user(self, user_id: str) -> FAISSVectorStore:
        return FAISSVectorStore(
            index_dir=self.indexes_dir,
            user_id=user_id,
            dimension=self.embedder.dimension,
        )

    def ingest_document(
        self,
        user_id: str,
        doc_id: str,
        filename: str,
        pdf_path: Path | str,
    ) -> tuple[int, int]:
        """Extract text from PDF, compute embeddings, and index chunks in FAISS."""
        total_pages, chunks = process_pdf(
            pdf_path=pdf_path,
            doc_id=doc_id,
            filename=filename,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )
        if not chunks:
            return total_pages, 0

        vectors = self.embedder.embed_texts([c.text for c in chunks])
        store = self._store_for_user(user_id)
        added = store.add_chunks(chunks, vectors)
        return total_pages, added

    def delete_document(self, user_id: str, doc_id: str) -> int:
        """Remove a document's vectors from the user's FAISS store."""
        store = self._store_for_user(user_id)
        return store.delete_document(doc_id)

    def retrieve(
        self,
        user_id: str,
        question: str,
        doc_ids: list[str] | None = None,
        top_k: int | None = None,
    ) -> list[SourceCitation]:
        """Embed question and retrieve top-k matching document chunks."""
        store = self._store_for_user(user_id)
        if store.count_chunks() == 0:
            return []

        query_vec = self.embedder.embed_query(question)
        matches = store.search(
            query_vector=query_vec,
            top_k=top_k or self.default_top_k,
            doc_ids=doc_ids,
        )
        return [
            SourceCitation(
                doc_id=m.doc_id,
                filename=m.filename,
                page_number=m.page_number,
                chunk_index=m.chunk_index,
                score=round(m.score, 4),
                excerpt=m.text,
            )
            for m in matches
        ]

    def answer_question(
        self,
        user_id: str,
        question: str,
        doc_ids: list[str] | None = None,
        top_k: int | None = None,
        history: list[dict[str, str]] | None = None,
        api_key_override: str | None = None,
        force_extractive: bool = False,
        quota_notice: str | None = None,
    ) -> tuple[str, list[SourceCitation], Literal["gemini", "extractive_fallback", "no_context"]]:
        """Retrieve relevant chunks and generate a grounded answer with citations."""
        sources = self.retrieve(
            user_id=user_id,
            question=question,
            doc_ids=doc_ids,
            top_k=top_k,
        )
        answer, mode = self.generator.generate(
            question=question,
            sources=sources,
            history=history,
            api_key_override=api_key_override,
            force_extractive=force_extractive,
            quota_notice=quota_notice,
        )
        return answer, sources, mode
