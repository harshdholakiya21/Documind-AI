# DocuMind AI

**Your documents. Your knowledge. One intelligent assistant.**

DocuMind AI is an Intelligent Document Research & Question Answering System built with a custom Retrieval-Augmented Generation (RAG) pipeline (without LangChain), FastAPI, MongoDB, React + Vite + Tailwind CSS, and an interactive Jupyter Notebook lab.

---

## Architecture

```text
User (React + Vite + Tailwind CSS)
  │
  ▼
FastAPI Backend (/api/auth, /api/documents, /api/chat)
  ├── MongoDB (Motor) ──► Users, Document Metadata, Chat Sessions & Messages
  ├── PyMuPDF         ──► Page-indexed PDF text extraction & overlapping chunking
  ├── SentenceTransf. ──► L2-normalized embeddings (all-MiniLM-L6-v2)
  ├── FAISS           ──► Per-user IndexFlatIP cosine similarity vector store
  └── Google Gemini   ──► Grounded synthesis with inline [Source: file, p.X] citations
                          (plus extractive grounded fallback when GEMINI_API_KEY is unset)
```

---

## Project Structure

```text
Documind AI/
├── backend/
│   ├── app/
│   │   ├── api/            # Auth, Document upload/preview/delete, RAG Chat routes
│   │   ├── core/           # Pydantic Settings, bcrypt/JWT security, MongoDB Motor client
│   │   ├── models/         # Pydantic v2 schemas
│   │   ├── rag/            # Custom RAG: pdf_processor, embeddings, vector_store, llm, pipeline
│   │   └── main.py         # FastAPI entrypoint
│   ├── tests/              # Pytest unit & FastAPI integration suite
│   ├── .env.example
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/               # React + Vite + Tailwind CSS v4 3-pane research workspace
└── notebooks/
    └── documind_rag_lab.ipynb   # Step-by-step interactive RAG Jupyter Notebook
```

---

## Quick Start

### 1. Backend Setup (Python 3.11+)

```powershell
cd backend
cp .env.example .env
# Edit backend/.env with your MONGODB_URI, JWT_SECRET_KEY, and GEMINI_API_KEY
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

> Make sure MongoDB is running locally (`mongodb://localhost:27017`) or set `MONGODB_URI` to your MongoDB Atlas connection string.

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Run the Jupyter Notebook RAG Lab

```powershell
cd backend
.\.venv\Scripts\jupyter.exe notebook ..\notebooks\documind_rag_lab.ipynb
```

### 4. Run Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Live Deployment Safeguards (Credit Protection)

When hosting DocuMind AI publicly, three safeguards protect your Gemini API credits:

1. **BYOK (Bring Your Own Key):** Visitors can click **Use Own API Key** in the chat top bar to supply their own Gemini key (stored only in browser `localStorage` and sent via `X-Gemini-Api-Key`, never persisted on the server).
2. **Per-User Daily Quota & Output Token Cap:** Configure `DAILY_GEMINI_QUOTA_PER_USER` (default `10`) and `GEMINI_MAX_OUTPUT_TOKENS` (default `700`) in `backend/.env`. Once a user reaches the daily server quota, DocuMind automatically falls back to free **Extractive RAG Mode** unless they supply a BYOK key.
3. **Optional Demo Invite Code:** Set `DEMO_ACCESS_CODE` in `backend/.env` to require an invite code during account registration.

---

## Fast Render Free-Tier Deployment

- **Lightweight Production Dependencies:** [backend/requirements-prod.txt](backend/requirements-prod.txt) excludes `torch` and `sentence-transformers` so Render installs quickly and fits within 512 MB RAM. With `EMBEDDING_PROVIDER=auto` and `GEMINI_API_KEY` set, DocuMind uses `gemini-embedding-001` (`384` dims) with zero PyTorch overhead (and falls back cleanly to a pure-NumPy hash embedder if no key is set).
- **Cold-Start Protection:** The React client pre-warms `/api/health` on load, retries transient `502`/`503`/`504` wake-up responses, and shows a wake-up status banner. You can optionally add a free UptimeRobot/cron ping to `https://<your-render-url>/api/health` every 10–14 minutes to prevent sleep during demos.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, test/build checks, and commit guidelines.
