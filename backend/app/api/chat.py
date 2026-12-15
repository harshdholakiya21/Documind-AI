"""RAG Question Answering and chat history routes."""

import asyncio
from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends, Header, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from app.api.deps import get_current_user, get_db, get_rag_pipeline
from app.core.config import get_settings
from app.models.schemas import (
    ChatAskRequest,
    ChatAskResponse,
    ChatMessageResponse,
    ChatSessionDetailResponse,
    ChatSessionSummary,
    SourceCitation,
)
from app.rag.llm import LLMGenerationError
from app.rag.pipeline import RAGPipeline

router = APIRouter(prefix="/api/chat", tags=["Chat"])


def _get_today_quota_used(user_doc: dict, today: str) -> int:
    if user_doc.get("gemini_quota_date") == today:
        return int(user_doc.get("gemini_quota_used", 0))
    return 0


async def _reserve_daily_quota(
    db: AsyncIOMotorDatabase,
    user_id: ObjectId,
    today: str,
    limit: int,
) -> tuple[bool, int]:
    """Atomically reserve 1 server Gemini call for today; returns (allowed, remaining)."""
    if limit <= 0:
        return False, 0

    # First handle rollover from a previous UTC day (or missing field)
    rolled = await db["users"].find_one_and_update(
        {
            "_id": user_id,
            "gemini_quota_date": {"$ne": today},
        },
        {"$set": {"gemini_quota_date": today, "gemini_quota_used": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if rolled is not None:
        return True, max(limit - int(rolled.get("gemini_quota_used", 1)), 0)

    # Same day: increment only if under daily limit
    updated = await db["users"].find_one_and_update(
        {
            "_id": user_id,
            "gemini_quota_date": today,
            "gemini_quota_used": {"$lt": limit},
        },
        {"$inc": {"gemini_quota_used": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if updated is not None:
        return True, max(limit - int(updated.get("gemini_quota_used", 0)), 0)

    return False, 0


async def _refund_daily_quota(
    db: AsyncIOMotorDatabase,
    user_id: ObjectId,
    today: str,
) -> None:
    await db["users"].update_one(
        {
            "_id": user_id,
            "gemini_quota_date": today,
            "gemini_quota_used": {"$gt": 0},
        },
        {"$inc": {"gemini_quota_used": -1}},
    )


def _derive_session_title(question: str) -> str:
    clean = " ".join(question.strip().split())
    return clean[:57] + "..." if len(clean) > 60 else clean


def _serialize_message(msg: dict) -> ChatMessageResponse:
    sources = [SourceCitation(**s) for s in msg.get("sources", [])]
    return ChatMessageResponse(
        id=str(msg["_id"]),
        session_id=msg["session_id"],
        role=msg["role"],
        content=msg["content"],
        sources=sources,
        mode=msg.get("mode"),
        created_at=msg["created_at"],
    )


async def _get_owned_session(
    session_id: str,
    user_id: str,
    db: AsyncIOMotorDatabase,
) -> dict:
    if not ObjectId.is_valid(session_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    session = await db["chat_sessions"].find_one(
        {"_id": ObjectId(session_id), "user_id": user_id}
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found.")
    return session


@router.post("/ask", response_model=ChatAskResponse)
async def ask_question(
    payload: ChatAskRequest,
    x_gemini_api_key: str | None = Header(default=None, alias="X-Gemini-Api-Key"),
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
    pipeline: RAGPipeline = Depends(get_rag_pipeline),
):
    """Run RAG retrieval + Gemini generation for a user question and persist chat history."""
    settings = get_settings()
    user_id = str(current_user["_id"])
    question = payload.question.strip()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be empty.",
        )

    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    byok_key = (x_gemini_api_key or "").strip()
    used_byok = bool(byok_key)
    limit = settings.DAILY_GEMINI_QUOTA_PER_USER

    quota_reserved = False
    force_extractive = False
    quota_notice: str | None = None
    quota_remaining: int | None = max(limit - _get_today_quota_used(current_user, today), 0)

    if not used_byok and pipeline.generator.api_key:
        allowed, remaining = await _reserve_daily_quota(
            db, current_user["_id"], today, limit
        )
        quota_remaining = remaining
        if allowed:
            quota_reserved = True
        else:
            force_extractive = True
            quota_notice = (
                "**Daily Server Gemini Quota Reached** *(showing free Extractive RAG evidence — "
                "add your own Gemini API key in the top bar for unlimited synthesis)*:"
            )

    if payload.session_id:
        session = await _get_owned_session(payload.session_id, user_id, db)
        session_id = str(session["_id"])
        session_title = session["title"]
    else:
        session_oid = ObjectId()
        session_id = str(session_oid)
        session_title = _derive_session_title(question)
        session = {
            "_id": session_oid,
            "user_id": user_id,
            "title": session_title,
            "message_count": 0,
            "created_at": now,
            "updated_at": now,
        }
        await db["chat_sessions"].insert_one(session)

    # Fetch recent turns for conversational continuity
    history_cursor = (
        db["chat_messages"]
        .find({"session_id": session_id, "user_id": user_id})
        .sort("created_at", -1)
        .limit(6)
    )
    recent_docs = await history_cursor.to_list(length=6)
    recent_docs.reverse()
    history = [{"role": m["role"], "content": m["content"]} for m in recent_docs]

    try:
        answer, sources, mode = await asyncio.to_thread(
            pipeline.answer_question,
            user_id,
            question,
            payload.doc_ids,
            payload.top_k,
            history,
            byok_key or None,
            force_extractive,
            quota_notice,
        )
    except LLMGenerationError as exc:
        if quota_reserved:
            await _refund_daily_quota(db, current_user["_id"], today)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    # Refund quota if no document context existed so empty queries don't consume Gemini quota
    if quota_reserved and mode != "gemini":
        await _refund_daily_quota(db, current_user["_id"], today)
        quota_remaining = min((quota_remaining or 0) + 1, limit)

    user_msg_doc = {
        "_id": ObjectId(),
        "session_id": session_id,
        "user_id": user_id,
        "role": "user",
        "content": question,
        "sources": [],
        "mode": None,
        "created_at": datetime.now(timezone.utc),
    }
    assistant_msg_oid = ObjectId()
    assistant_msg_doc = {
        "_id": assistant_msg_oid,
        "session_id": session_id,
        "user_id": user_id,
        "role": "assistant",
        "content": answer,
        "sources": [s.model_dump() for s in sources],
        "mode": mode,
        "created_at": datetime.now(timezone.utc),
    }
    await db["chat_messages"].insert_many([user_msg_doc, assistant_msg_doc])
    await db["chat_sessions"].update_one(
        {"_id": ObjectId(session_id)},
        {
            "$set": {"updated_at": datetime.now(timezone.utc)},
            "$inc": {"message_count": 2},
        },
    )

    return ChatAskResponse(
        session_id=session_id,
        session_title=session_title,
        message_id=str(assistant_msg_oid),
        answer=answer,
        sources=sources,
        mode=mode,
        used_byok=used_byok and mode == "gemini",
        quota_remaining=quota_remaining,
    )


@router.get("/sessions", response_model=list[ChatSessionSummary])
async def list_sessions(
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """List chat sessions for the current user."""
    user_id = str(current_user["_id"])
    cursor = db["chat_sessions"].find({"user_id": user_id}).sort("updated_at", -1)
    sessions = await cursor.to_list(length=100)
    return [
        ChatSessionSummary(
            id=str(s["_id"]),
            title=s["title"],
            message_count=s.get("message_count", 0),
            created_at=s["created_at"],
            updated_at=s["updated_at"],
        )
        for s in sessions
    ]


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailResponse)
async def get_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Fetch a chat session and all of its messages."""
    user_id = str(current_user["_id"])
    session = await _get_owned_session(session_id, user_id, db)
    cursor = db["chat_messages"].find(
        {"session_id": session_id, "user_id": user_id}
    ).sort("created_at", 1)
    messages = await cursor.to_list(length=500)
    return ChatSessionDetailResponse(
        id=str(session["_id"]),
        title=session["title"],
        messages=[_serialize_message(m) for m in messages],
        created_at=session["created_at"],
        updated_at=session["updated_at"],
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Delete a chat session and all of its messages."""
    user_id = str(current_user["_id"])
    session = await _get_owned_session(session_id, user_id, db)
    await db["chat_messages"].delete_many({"session_id": session_id, "user_id": user_id})
    await db["chat_sessions"].delete_one({"_id": session["_id"], "user_id": user_id})
    return None
