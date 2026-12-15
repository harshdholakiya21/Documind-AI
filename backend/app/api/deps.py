"""FastAPI dependencies for database, RAG pipeline, and authenticated user."""

from functools import lru_cache
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.database import get_database
from app.core.security import decode_access_token
from app.rag.embeddings import create_embedder
from app.rag.llm import AnswerGenerator
from app.rag.pipeline import RAGPipeline

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> AsyncIOMotorDatabase:
    """Return active MongoDB database."""
    return get_database()


@lru_cache
def get_rag_pipeline() -> RAGPipeline:
    """Return singleton RAGPipeline configured from application settings."""
    settings = get_settings()
    settings.uploads_path.mkdir(parents=True, exist_ok=True)
    settings.indexes_path.mkdir(parents=True, exist_ok=True)
    embedder = create_embedder(
        provider=settings.EMBEDDING_PROVIDER,
        gemini_api_key=settings.GEMINI_API_KEY,
        gemini_embedding_model=settings.GEMINI_EMBEDDING_MODEL,
        st_model_name=settings.EMBEDDING_MODEL,
        dimension=settings.EMBEDDING_DIM,
    )
    generator = AnswerGenerator(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
    )
    return RAGPipeline(
        embedder=embedder,
        indexes_dir=settings.indexes_path,
        generator=generator,
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        default_top_k=settings.TOP_K,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Validate bearer JWT and return the authenticated MongoDB user document."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id or not ObjectId.is_valid(user_id):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    user = await db["users"].find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return user
