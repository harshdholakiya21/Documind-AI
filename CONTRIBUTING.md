# Contributing to DocuMind AI

Contributions are welcome! Follow these steps to test and submit changes cleanly.

## Local Development Setup

1. **Backend (Python 3.11+):**
   ```powershell
   cd backend
   uv venv .venv --python 3.11
   uv pip install --python .venv\Scripts\python.exe -r requirements.txt
   copy .env.example .env
   ```
   Fill in `MONGODB_URI`, `JWT_SECRET_KEY`, and optionally `GEMINI_API_KEY` in `backend/.env`.

2. **Frontend (Node.js 20+):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

## Before Committing

Run both verification checks:

```powershell
# Backend unit & API tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build
cd ..\frontend
npm run build
```

## Commit Style

Use concise, descriptive commit messages:

- `feat: ...` for new features
- `fix: ...` for bug fixes
- `docs: ...` for documentation updates
- `test: ...` for test improvements

Never commit `backend/.env` or runtime storage files under `backend/storage/`.
