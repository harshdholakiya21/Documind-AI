"""FastAPI application entrypoint for DocuMind AI."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, chat, documents
from app.core.config import get_settings
from app.core.database import close_mongo_connection, connect_to_mongo


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MongoDB connection and runtime storage directories."""
    settings = get_settings()
    settings.uploads_path.mkdir(parents=True, exist_ok=True)
    settings.indexes_path.mkdir(parents=True, exist_ok=True)
    await connect_to_mongo()
    try:
        yield
    finally:
        await close_mongo_connection()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.APP_NAME,
        description="Intelligent Document Research & Question Answering System using custom RAG, FAISS, Sentence Transformers, and Gemini.",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/api/health", tags=["Health"])
    async def health_check():
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
            "invite_code_required": bool(settings.DEMO_ACCESS_CODE.strip()),
            "daily_gemini_quota": settings.DAILY_GEMINI_QUOTA_PER_USER,
            "embedding_model": settings.EMBEDDING_MODEL,
        }

    application.include_router(auth.router)
    application.include_router(documents.router)
    application.include_router(chat.router)
    return application


app = create_app()
