"""Pydantic schemas for request and response payloads."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---

class UserCreate(BaseModel):
    """Payload for user registration."""

    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)
    invite_code: str | None = Field(default=None, max_length=128)


class UserLogin(BaseModel):
    """Payload for user login."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserResponse(BaseModel):
    """Public user profile returned by API."""

    id: str
    name: str
    email: EmailStr
    created_at: datetime
    gemini_quota_used: int = 0
    gemini_quota_limit: int = 10


class TokenResponse(BaseModel):
    """JWT auth response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Documents ---

class DocumentResponse(BaseModel):
    """Metadata for an indexed PDF document."""

    id: str
    filename: str
    page_count: int
    chunk_count: int
    file_size_bytes: int
    created_at: datetime


class DocumentListResponse(BaseModel):
    """List of uploaded documents."""

    documents: list[DocumentResponse]


# --- RAG & Chat ---

class SourceCitation(BaseModel):
    """Retrieved document chunk attached as evidence to an answer."""

    doc_id: str
    filename: str
    page_number: int
    chunk_index: int
    score: float
    excerpt: str


class ChatAskRequest(BaseModel):
    """Question request sent to the RAG pipeline."""

    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None
    doc_ids: list[str] | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatMessageResponse(BaseModel):
    """Single message in a chat session."""

    id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    sources: list[SourceCitation] = Field(default_factory=list)
    mode: str | None = None
    created_at: datetime


class ChatAskResponse(BaseModel):
    """Response from asking a question against uploaded documents."""

    session_id: str
    session_title: str
    message_id: str
    answer: str
    sources: list[SourceCitation]
    mode: Literal["gemini", "extractive_fallback", "no_context"]
    used_byok: bool = False
    quota_remaining: int | None = None


class ChatSessionSummary(BaseModel):
    """Summary entry for chat history sidebar."""

    id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ChatSessionDetailResponse(BaseModel):
    """Full chat session with all messages."""

    id: str
    title: str
    messages: list[ChatMessageResponse]
    created_at: datetime
    updated_at: datetime
