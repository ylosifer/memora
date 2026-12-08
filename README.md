# Memora — Conflict-Aware Temporal Memory Engine for AI Agents

> *"An AI memory that evolves, remembers context, resolves contradictions, and knows what is true now."*

Memora is an end-to-end temporal memory engine and SaaS observability dashboard for AI agents. Unlike flat vector stores or raw chat logs, Memora extracts structured facts, detects updates vs. contradictions vs. contextual coexistence, preserves full historical lineage in SQLite, tracks source provenance, visualizes relationships through a live NetworkX + React Flow knowledge graph, and answers questions strictly grounded in stored evidence.

## Core Capabilities

- **Intelligent Fact Extraction**: Structured JSON extraction via the Gemini Interactions API (`google-genai`) with a deterministic NLP fallback engine that runs 100% locally with zero external API dependencies.
- **Deterministic Conflict Detection**: Classifies incoming assertions into `UPDATE`, `COEXIST`, `DUPLICATE`, `CONFLICT`, or `REJECT`.
- **Temporal Memory Lifecycle**: Non-destructive `ACTIVE` / `SUPERSEDED` / `CONFLICTING` states with `valid_from`, `valid_until`, and `SUPERSEDES` lineage edges.
- **Provenance & Auditability**: Every memory links to its `Source` record (`user_input`, `uploaded_document`, `manual_entry`, `imported_data`), and every mutation or resolution is recorded in `audit_logs`.
- **Interactive Knowledge Graph**: Live `NetworkX` graph rendered with `React Flow` showing entities, active/historical/conflicting memories, contexts, sources, and conflicts.
- **Grounded Question Answering**: Distinguishes current facts from superseded history, attaches memory citations & provenance, and surfaces conflict warnings.

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy, SQLite, Pydantic v2, NetworkX, scikit-learn, `google-genai`
- **Frontend**: React 18, Vite, Tailwind CSS, Lucide React, React Flow, Recharts

## Project Structure

```
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/memory_models.py
│   │   ├── schemas/memory_schemas.py
│   │   ├── routes/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/api.js
│   │   └── App.jsx
│   └── package.json
├── docs/
│   ├── architecture.md
│   └── evaluation.md
└── README.md
```

## Quick Start (Local)

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Optional: add GEMINI_API_KEY in .env (deterministic fallback works without it)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On first startup against an empty database, Memora automatically seeds the demonstration scenario:
1. `"Server Alpha runs Python 3.10."`
2. `"Server Alpha was upgraded to Python 3.12."` (supersedes 3.10)
3. `"Server Alpha is deployed in the production environment."`
4. `"The development server runs Python 3.11."` (coexists in `development` context)
5. `"Server Alpha uses PostgreSQL 16."`
6. `"Server Alpha uses MySQL 8.0."` (triggers unresolved conflict for Conflict Center demo)

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### 3. Running Tests & Evaluation

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```
