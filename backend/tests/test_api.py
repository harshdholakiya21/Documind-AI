"""Integration tests for FastAPI Auth, Documents, and RAG Chat APIs."""

from pathlib import Path
import httpx
from mongomock_motor import AsyncMongoMockClient
import pytest
import pytest_asyncio

from app.api.deps import get_db, get_rag_pipeline
from app.core.config import get_settings
from app.main import create_app
from app.rag.llm import AnswerGenerator
from app.rag.pipeline import RAGPipeline
from tests.conftest import DeterministicHashEmbedder, build_sample_pdf


@pytest_asyncio.fixture
async def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DEMO_ACCESS_CODE", "")
    monkeypatch.setenv("DAILY_GEMINI_QUOTA_PER_USER", "10")
    get_settings.cache_clear()

    mock_client = AsyncMongoMockClient()
    test_db = mock_client["documind_test"]
    test_pipeline = RAGPipeline(
        embedder=DeterministicHashEmbedder(dim=64),
        indexes_dir=storage_dir / "indexes",
        generator=AnswerGenerator(api_key=""),
        chunk_size=300,
        chunk_overlap=50,
        default_top_k=3,
    )

    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db
    app.dependency_overrides[get_rag_pipeline] = lambda: test_pipeline

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_auth_upload_chat_citation_and_user_isolation(
    client: httpx.AsyncClient,
    sample_ml_pdf: Path,
    tmp_path: Path,
):
    # 1. Register User A
    reg_a = await client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "secret123"},
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Duplicate email fails with 409
    dup = await client.post(
        "/api/auth/register",
        json={"name": "Alice2", "email": "alice@example.com", "password": "secret123"},
    )
    assert dup.status_code == 409

    # Login works
    login_a = await client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert login_a.status_code == 200

    # /me returns Alice
    me = await client.get("/api/auth/me", headers=headers_a)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # 2. Reject non-PDF upload
    bad_upload = await client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # 3. Upload valid PDF
    pdf_bytes = sample_ml_pdf.read_bytes()
    up = await client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={"file": ("ml_notes.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    doc = up.json()
    assert doc["filename"] == "ml_notes.pdf"
    assert doc["page_count"] == 3
    assert doc["chunk_count"] >= 3
    doc_id = doc["id"]

    # List & PDF file stream
    listing = await client.get("/api/documents", headers=headers_a)
    assert listing.status_code == 200
    assert len(listing.json()["documents"]) == 1

    pdf_stream = await client.get(f"/api/documents/{doc_id}/file", headers=headers_a)
    assert pdf_stream.status_code == 200
    assert pdf_stream.headers["content-type"].startswith("application/pdf")

    # 4. Ask a question -> grounded answer + citations + session persistence
    ask_1 = await client.post(
        "/api/chat/ask",
        headers=headers_a,
        json={"question": "Explain supervised learning and classification", "doc_ids": [doc_id]},
    )
    assert ask_1.status_code == 200
    body_1 = ask_1.json()
    assert body_1["mode"] == "extractive_fallback"
    assert len(body_1["sources"]) >= 1
    assert body_1["sources"][0]["page_number"] == 1
    session_id = body_1["session_id"]

    # Follow-up in same session
    ask_2 = await client.post(
        "/api/chat/ask",
        headers=headers_a,
        json={"question": "What are the limitations?", "session_id": session_id},
    )
    assert ask_2.status_code == 200
    assert ask_2.json()["session_id"] == session_id

    # Session history check
    sessions = await client.get("/api/chat/sessions", headers=headers_a)
    assert sessions.status_code == 200
    assert len(sessions.json()) == 1
    assert sessions.json()[0]["message_count"] == 4

    detail = await client.get(f"/api/chat/sessions/{session_id}", headers=headers_a)
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4

    # 5. User B cannot access User A's document or session
    reg_b = await client.post(
        "/api/auth/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "secret123"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    assert (await client.get(f"/api/documents/{doc_id}", headers=headers_b)).status_code == 404
    assert (await client.get(f"/api/chat/sessions/{session_id}", headers=headers_b)).status_code == 404

    # 6. Delete document & session cleanly
    assert (await client.delete(f"/api/documents/{doc_id}", headers=headers_a)).status_code == 204
    assert (await client.get("/api/documents", headers=headers_a)).json()["documents"] == []
    assert (await client.delete(f"/api/chat/sessions/{session_id}", headers=headers_a)).status_code == 204
    assert (await client.get("/api/chat/sessions", headers=headers_a)).json() == []


@pytest.mark.asyncio
async def test_live_safeguards_invite_code_quota_and_byok(
    tmp_path: Path,
    sample_ml_pdf: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    storage_dir = tmp_path / "storage_safe"
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "server-secret-key")
    monkeypatch.setenv("DAILY_GEMINI_QUOTA_PER_USER", "2")
    monkeypatch.setenv("DEMO_ACCESS_CODE", "INTERN-2026")
    get_settings.cache_clear()

    seen_keys: list[str] = []

    class FakeModels:
        def __init__(self, key: str) -> None:
            self.key = key

        def generate_content(self, **kwargs):
            seen_keys.append(self.key)

            class Resp:
                text = "Grounded Gemini answer [Source: ml_notes.pdf, p.1]."

            return Resp()

    class FakeClient:
        def __init__(self, key: str) -> None:
            self.models = FakeModels(key)

    generator = AnswerGenerator(api_key="server-secret-key", max_output_tokens=500)
    monkeypatch.setattr(
        generator,
        "_get_client",
        lambda api_key_override=None: FakeClient(api_key_override or generator.api_key),
    )

    mock_client = AsyncMongoMockClient()
    test_db = mock_client["documind_safeguards_test"]
    test_pipeline = RAGPipeline(
        embedder=DeterministicHashEmbedder(dim=64),
        indexes_dir=storage_dir / "indexes",
        generator=generator,
        chunk_size=300,
        chunk_overlap=50,
        default_top_k=3,
    )

    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db
    app.dependency_overrides[get_rag_pipeline] = lambda: test_pipeline

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            health = (await ac.get("/api/health")).json()
            assert health["invite_code_required"] is True
            assert health["daily_gemini_quota"] == 2
            assert health["gemini_configured"] is True

            # 1. Invite code enforced
            bad_reg = await ac.post(
                "/api/auth/register",
                json={"name": "User", "email": "u@example.com", "password": "password123"},
            )
            assert bad_reg.status_code == 403

            wrong_reg = await ac.post(
                "/api/auth/register",
                json={
                    "name": "User",
                    "email": "u@example.com",
                    "password": "password123",
                    "invite_code": "WRONG",
                },
            )
            assert wrong_reg.status_code == 403

            ok_reg = await ac.post(
                "/api/auth/register",
                json={
                    "name": "User",
                    "email": "u@example.com",
                    "password": "password123",
                    "invite_code": "INTERN-2026",
                },
            )
            assert ok_reg.status_code == 201
            headers = {"Authorization": f"Bearer {ok_reg.json()['access_token']}"}

            # 2. Upload PDF
            up = await ac.post(
                "/api/documents/upload",
                headers=headers,
                files={"file": ("ml_notes.pdf", sample_ml_pdf.read_bytes(), "application/pdf")},
            )
            assert up.status_code == 201

            # 3. Quota 1/2 and 2/2 use server Gemini key
            r1 = await ac.post(
                "/api/chat/ask",
                headers=headers,
                json={"question": "Explain supervised learning"},
            )
            assert r1.status_code == 200
            assert r1.json()["mode"] == "gemini"
            assert r1.json()["used_byok"] is False
            assert r1.json()["quota_remaining"] == 1

            r2 = await ac.post(
                "/api/chat/ask",
                headers=headers,
                json={"question": "What is gradient descent?"},
            )
            assert r2.status_code == 200
            assert r2.json()["mode"] == "gemini"
            assert r2.json()["quota_remaining"] == 0

            # 4. Quota exhausted -> automatic extractive fallback (0 server credit consumed)
            r3 = await ac.post(
                "/api/chat/ask",
                headers=headers,
                json={"question": "What are the limitations?"},
            )
            assert r3.status_code == 200
            assert r3.json()["mode"] == "extractive_fallback"
            assert r3.json()["quota_remaining"] == 0
            assert "Quota Reached" in r3.json()["answer"]

            # 5. BYOK header bypasses exhausted server quota with visitor's own key
            r4 = await ac.post(
                "/api/chat/ask",
                headers={**headers, "X-Gemini-Api-Key": "visitor-byok-key"},
                json={"question": "What are the limitations?"},
            )
            assert r4.status_code == 200
            assert r4.json()["mode"] == "gemini"
            assert r4.json()["used_byok"] is True
            assert seen_keys == ["server-secret-key", "server-secret-key", "visitor-byok-key"]
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
