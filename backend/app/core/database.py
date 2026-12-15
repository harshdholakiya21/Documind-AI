"""Async MongoDB connection management using Motor."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.core.config import get_settings


class MongoManager:
    """Holds the Motor client and active database reference."""

    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


mongo_manager = MongoManager()


async def connect_to_mongo() -> AsyncIOMotorDatabase:
    """Connect to MongoDB, verify connectivity, and ensure indexes."""
    settings = get_settings()
    client = AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=5000,
    )
    await client.admin.command("ping")
    db = client[settings.MONGODB_DB_NAME]
    mongo_manager.client = client
    mongo_manager.db = db
    await ensure_indexes(db)
    return db


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create required MongoDB indexes if they do not exist."""
    await db["users"].create_index([("email", ASCENDING)], unique=True)
    await db["documents"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await db["chat_sessions"].create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
    await db["chat_messages"].create_index([("session_id", ASCENDING), ("created_at", ASCENDING)])


async def close_mongo_connection() -> None:
    """Close the Motor client cleanly."""
    if mongo_manager.client is not None:
        mongo_manager.client.close()
        mongo_manager.client = None
        mongo_manager.db = None


def get_database() -> AsyncIOMotorDatabase:
    """Return the active MongoDB database instance."""
    if mongo_manager.db is None:
        raise RuntimeError("MongoDB database is not initialized.")
    return mongo_manager.db
