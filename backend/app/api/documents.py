"""Document upload, listing, PDF preview, and deletion routes."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import get_current_user, get_db, get_rag_pipeline
from app.core.config import get_settings
from app.models.schemas import DocumentListResponse, DocumentResponse
from app.rag.pipeline import RAGPipeline

router = APIRouter(prefix="/api/documents", tags=["Documents"])

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


def _serialize_document(doc: dict) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc["_id"]),
        filename=doc["filename"],
        page_count=doc["page_count"],
        chunk_count=doc["chunk_count"],
        file_size_bytes=doc["file_size_bytes"],
        created_at=doc["created_at"],
    )


async def _get_owned_document(
    doc_id: str,
    user_id: str,
    db: AsyncIOMotorDatabase,
) -> dict:
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    doc = await db["documents"].find_one({"_id": ObjectId(doc_id), "user_id": user_id})
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return doc


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
    pipeline: RAGPipeline = Depends(get_rag_pipeline),
):
    """Upload a PDF document, extract & chunk pages, embed, and store in FAISS + MongoDB."""
    filename = Path(file.filename or "document.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF exceeds the 25 MB upload limit.",
        )

    settings = get_settings()
    user_id = str(current_user["_id"])
    doc_oid = ObjectId()
    doc_id = str(doc_oid)

    user_upload_dir = settings.uploads_path / user_id
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = user_upload_dir / f"{doc_id}.pdf"
    pdf_path.write_bytes(content)

    try:
        page_count, chunk_count = await asyncio.to_thread(
            pipeline.ingest_document,
            user_id,
            doc_id,
            filename,
            pdf_path,
        )
    except Exception as exc:
        if pdf_path.exists():
            pdf_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process PDF: {exc}",
        ) from exc

    if chunk_count == 0:
        if pdf_path.exists():
            pdf_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No selectable text could be extracted from this PDF.",
        )

    doc_record = {
        "_id": doc_oid,
        "user_id": user_id,
        "filename": filename,
        "file_path": str(pdf_path),
        "page_count": page_count,
        "chunk_count": chunk_count,
        "file_size_bytes": len(content),
        "created_at": datetime.now(timezone.utc),
    }
    await db["documents"].insert_one(doc_record)
    return _serialize_document(doc_record)


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """List all uploaded PDF documents for the current user."""
    user_id = str(current_user["_id"])
    cursor = db["documents"].find({"user_id": user_id}).sort("created_at", -1)
    docs = await cursor.to_list(length=200)
    return DocumentListResponse(documents=[_serialize_document(d) for d in docs])


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_document(
    doc_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Return metadata for a single uploaded document."""
    doc = await _get_owned_document(doc_id, str(current_user["_id"]), db)
    return _serialize_document(doc)


@router.get("/{doc_id}/file")
async def get_document_file(
    doc_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Serve the raw PDF bytes for inline viewing in the source inspector."""
    doc = await _get_owned_document(doc_id, str(current_user["_id"]), db)
    pdf_path = Path(doc["file_path"])
    if not pdf_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored PDF file is missing on disk.",
        )
    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{doc["filename"]}"'},
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
    pipeline: RAGPipeline = Depends(get_rag_pipeline),
):
    """Delete a document from MongoDB, disk storage, and the user's FAISS index."""
    user_id = str(current_user["_id"])
    doc = await _get_owned_document(doc_id, user_id, db)

    await asyncio.to_thread(pipeline.delete_document, user_id, doc_id)
    pdf_path = Path(doc["file_path"])
    if pdf_path.exists():
        pdf_path.unlink()

    await db["documents"].delete_one({"_id": doc["_id"], "user_id": user_id})
    return None
