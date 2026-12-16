# MindVault AI

**Your Knowledge. Connected. Understood.**

> **Live Website:** [https://frontend-production-18755e10.up.railway.app](https://frontend-production-18755e10.up.railway.app)  
> **API Docs:** [https://backend-production-bfa1144f.up.railway.app/docs](https://backend-production-bfa1144f.up.railway.app/docs)

MindVault AI is a full-stack, AI-powered Personal Knowledge Management (PKM) platform built with **Next.js (TypeScript + Tailwind CSS)**, **FastAPI (Python)**, **SQLAlchemy + Alembic**, **PostgreSQL + pgvector**, and **Sentence Transformers**.

---

## Live Deployment

- **Web Application (Frontend):** https://frontend-production-18755e10.up.railway.app
- **Backend API:** https://backend-production-bfa1144f.up.railway.app
- **API Documentation (Swagger):** https://backend-production-bfa1144f.up.railway.app/docs
- **Health Check:** https://backend-production-bfa1144f.up.railway.app/health

---

## Key Capabilities

- **Document Ingestion Engine**: Drag-and-drop multi-file upload supporting **PDF** (PyMuPDF + OCR fallback), **DOCX** (`python-docx`), **TXT**, **Markdown**, **CSV**, and **PNG/JPG** (RapidOCR). Includes SHA-256 duplicate detection, file signature & size validation, overlapping sentence-aware chunking with page preservation, and async background indexing (`uploaded` → `processing` → `indexed` / `failed`) with retry support.
- **Grounded AI Knowledge Assistant (RAG)**: Hybrid semantic + full-text retrieval, reranking, SSE token streaming, clickable page/document source citations, conversation history, follow-up questions, and explicit insufficiency reporting (zero fabricated citations).
- **Advanced Semantic & Hybrid Search**: Combines `pgvector` cosine similarity (or NumPy cosine similarity in local SQLite dev mode) with full-text ranking, synonym expansion, metadata filters (format, collection, tags, relevance threshold), highlighted passages, and search history.
- **Automatic Knowledge Organization & Knowledge Graph**: Extracts topics, concepts, keywords, summaries, and AI-suggested tags while keeping all metadata user-editable. Visualizes verified document-concept links alongside clearly labeled AI-suggested cross-concept relationships via an interactive **React Flow** Knowledge Graph.
- **AI Study & Productivity Workspace**:
  - **Summarizer** (`short`, `detailed`, `takeaways`)
  - **Structured Notes Generator** (headings, bullets, definitions, highlighted concepts)
  - **Flashcard Studio** (generate, flip, edit, review tracking, mastery score)
  - **Quiz Studio** (MCQ + short-answer generation with automated grading & explanations)
  - **Document Comparison** (semantic similarity, shared concepts, differences, potential conflicts)
- **Authentication, Security & Real Analytics**: JWT authentication with server-side token revocation on logout, bcrypt password hashing, password reset workflow, sliding-window rate limiting, strict per-user data isolation, and real-time Recharts analytics backed by PostgreSQL/SQLite data.

---

## Project Structure

```text
mindvault-ai/
├── frontend/                  # Next.js App Router + TypeScript + Tailwind CSS
│   └── src/
│       ├── app/               # Dashboard, Documents, AI Assistant, Search, Graph, Knowledge, Collections, Bookmarks, Analytics, Settings
│       ├── components/        # AppShell, UploadModal, StatusBadge
│       ├── context/           # AuthContext, ThemeContext
│       ├── services/          # Typed REST + SSE + XHR upload API client
│       └── types/             # TypeScript API schemas
├── backend/                   # FastAPI REST API + AI/ML services
│   ├── app/
│   │   ├── api/               # Auth, Documents, Collections, Bookmarks, Search, Knowledge, AI, Analytics routes
│   │   ├── ai/                # Embeddings, LLM client, NLP, Hybrid Search, RAG, Study Tools
│   │   ├── core/              # Settings, bcrypt/JWT security, sliding-window rate limiter, JSON logging
│   │   ├── database/          # SQLAlchemy engine, pooling, cross-dialect EmbeddingVector type
│   │   ├── document_processing/ # Extraction (PDF/DOCX/TXT/MD/CSV/OCR) & overlapping chunker
│   │   ├── models/            # Normalized relational + vector schema
│   │   ├── schemas/           # Pydantic v2 validation schemas
│   │   ├── services/          # Storage abstraction, activity logging, knowledge graph builder
│   │   └── workers/           # Async background ingestion pipeline
│   └── tests/                 # Pytest unit & API integration tests
├── migrations/                # Alembic migrations (including pgvector HNSW + FTS GIN indexes)
├── docker/                    # Backend & Frontend production Dockerfiles
├── docker-compose.yml         # PostgreSQL (pgvector:pg16) + Backend + Frontend stack
├── render.yaml                # Render Blueprint deployment config
└── .env.example               # Environment variables template
```

---

## Local Installation & Setup

### 1. Configure Environment Variables
Copy `.env.example` to `backend/.env` (or `.env`) and customize secrets and LLM settings:
```bash
cp .env.example backend/.env
```
- **LLM Integration**: Set `LLM_PROVIDER` (`openai`, `anthropic`, `gemini`, or `openai_compatible`) and `LLM_API_KEY` to enable full generative LLM synthesis. When `LLM_API_KEY` is omitted, MindVault AI automatically operates in grounded extractive synthesis mode using retrieved document chunks and embeddings—never fabricating answers.
- **Database**: Defaults to `sqlite:///./mindvault.db` for zero-setup local development; set `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/mindvault` for PostgreSQL + `pgvector`.

### 2. Backend Setup
```bash
cd mindvault-ai/backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
API docs are available interactively at `http://localhost:8000/docs`.

### 3. Frontend Setup
```bash
cd mindvault-ai/frontend
cp .env.example .env.local
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Running Automated Tests

### Backend (`pytest`)
```bash
cd mindvault-ai/backend
pytest -v
```
Covers authentication, token revocation, password reset, per-user isolation, document validation, PDF/DOCX/CSV/OCR extraction, overlapping chunking, embeddings, hybrid search, grounded RAG citations, knowledge graph generation, study tools, and analytics.

### Frontend (`vitest` & Next.js build)
```bash
cd mindvault-ai/frontend
npm run typecheck
npm run test
npm run build
```

---

## Docker Deployment (PostgreSQL + pgvector)

Run the full production stack locally with Docker Compose:
```bash
cd mindvault-ai
docker compose up --build
```
This launches:
- `postgres` (`pgvector/pgvector:pg16` with `vector` extension, HNSW vector index, and GIN full-text index)
- `backend` (runs `alembic upgrade head` automatically, then serves FastAPI on port `8000`)
- `frontend` (Next.js standalone production server on port `3000`)

---

## Cloud Deployment Guide

### Frontend → Vercel
1. Import `mindvault-ai/frontend` into Vercel.
2. Set environment variable `NEXT_PUBLIC_API_URL=https://your-backend-domain.onrender.com`.
3. Deploy (`npm run build`).

### Backend & Managed PostgreSQL (pgvector) → Render / Railway
1. Provision a managed PostgreSQL database with `pgvector` enabled (Neon, Supabase, Railway Postgres, or Render Postgres).
2. Deploy the backend using `docker/backend.Dockerfile` (or the included `render.yaml`).
3. Configure environment variables:
   - `APP_ENV=production`
   - `SECRET_KEY=<64-char random secret>`
   - `DATABASE_URL=postgresql+psycopg://...`
   - `CORS_ORIGINS=https://your-vercel-app.vercel.app`
   - `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`

---

## Core REST API Endpoints

| Category | Method & Path | Description |
| --- | --- | --- |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` | Register, obtain JWT, revoke session token |
| **Profile & Reset** | `GET/PUT /api/auth/me`, `POST /api/auth/password-reset/request`, `POST /api/auth/password-reset/confirm` | Profile management & password reset |
| **Documents** | `POST /api/documents/upload`, `GET /api/documents`, `GET/PUT/DELETE /api/documents/{id}` | Multi-file upload, indexing status, metadata editing |
| **Search** | `POST /api/search/semantic`, `POST /api/search/hybrid`, `GET/DELETE /api/search/history` | Vector, full-text, and hybrid search with filters |
| **Knowledge Graph** | `GET /api/knowledge/graph`, `GET /api/knowledge/related/{id}` | Graph nodes/edges & cross-document similarity |
| **AI Assistant** | `POST /api/ai/chat`, `POST /api/ai/chat/stream`, `GET/DELETE /api/ai/conversations` | Grounded RAG with citations & SSE streaming |
| **Study Tools** | `POST /api/ai/summarize`, `/generate-notes`, `/generate-flashcards`, `/generate-quiz`, `/compare` | AI study & comparison workspace |
| **Collections & Bookmarks** | `GET/POST/PUT/DELETE /api/collections`, `GET/POST/DELETE /api/bookmarks` | Knowledge organization & pinning |
| **Analytics** | `GET /api/analytics/overview`, `GET /api/analytics/activity` | Real database-backed metrics & activity logs |
