"""Authentication routes: register, login, and current profile."""

from datetime import datetime, timezone
import hmac
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.api.deps import get_current_user, get_db
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.schemas import TokenResponse, UserCreate, UserLogin, UserResponse

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user_doc: dict) -> UserResponse:
    settings = get_settings()
    today = datetime.now(timezone.utc).date().isoformat()
    quota_used = (
        int(user_doc.get("gemini_quota_used", 0))
        if user_doc.get("gemini_quota_date") == today
        else 0
    )
    return UserResponse(
        id=str(user_doc["_id"]),
        name=user_doc["name"],
        email=user_doc["email"],
        created_at=user_doc["created_at"],
        gemini_quota_used=quota_used,
        gemini_quota_limit=settings.DAILY_GEMINI_QUOTA_PER_USER,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncIOMotorDatabase = Depends(get_db)):
    """Create a new user account and return a JWT access token."""
    settings = get_settings()
    expected_code = settings.DEMO_ACCESS_CODE.strip()
    if expected_code:
        provided_code = (payload.invite_code or "").strip()
        if not hmac.compare_digest(provided_code, expected_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing demo invite code.",
            )

    normalized_email = payload.email.strip().lower()
    existing = await db["users"].find_one({"email": normalized_email})
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    doc = {
        "name": payload.name.strip(),
        "email": normalized_email,
        "password_hash": hash_password(payload.password),
        "gemini_quota_date": now.date().isoformat(),
        "gemini_quota_used": 0,
        "created_at": now,
    }
    try:
        result = await db["users"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    doc["_id"] = result.inserted_id
    token = create_access_token(subject=str(result.inserted_id))
    return TokenResponse(access_token=token, user=_serialize_user(doc))


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncIOMotorDatabase = Depends(get_db)):
    """Authenticate an existing user and issue a JWT access token."""
    normalized_email = payload.email.strip().lower()
    user = await db["users"].find_one({"email": normalized_email})
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(subject=str(user["_id"]))
    return TokenResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return _serialize_user(current_user)
