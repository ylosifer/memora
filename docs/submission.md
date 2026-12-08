# Memora — Hackathon Submission Description

## Project Title
**Memora — Conflict-Aware Temporal Memory Engine for AI Agents**

## Tagline
> *"An AI memory that evolves, remembers context, resolves contradictions, and knows what is true now."*

## Inspiration & Problem
Traditional AI agent memory systems store flat conversation logs, summaries, or vector embeddings. Because they lack temporal state and contradiction reasoning, they fail when facts change over time (`Python 3.10` → `Python 3.12`), when truth depends on context (`Python at work` vs. `Java at college`), or when two sources make incompatible claims (`PostgreSQL 16` vs. `MySQL 8.0`). Agents either hallucinate outdated facts or silently overwrite history.

## What Memora Does
Memora is an auditable, conflict-aware temporal memory engine paired with a dark-first observability dashboard:
1. **Structured Fact Extraction**: Decomposes natural language and uploaded text documents into typed `entity / attribute / value / context / temporal` assertions via the Gemini Interactions API (`google-genai` structured JSON output) with a zero-dependency deterministic NLP fallback.
2. **Deterministic Conflict Engine**: Classifies every incoming fact as `UPDATE`, `COEXIST`, `DUPLICATE`, `CONFLICT`, or `REJECT` before committing state.
3. **Non-Destructive Temporal Memory**: Marks superseded facts with `valid_until` timestamps and `SUPERSEDES` lineage edges instead of deleting or overwriting history.
4. **Provenance & Auditability**: Tracks every memory to its origin `Source` (`user_input`, `uploaded_document`, `manual_entry`, `imported_data`) and logs every mutation and resolution in `audit_logs`.
5. **Interactive Knowledge Graph**: Builds a live `NetworkX` directed graph from SQLite records and renders entities, active/historical/conflicting facts, contexts, sources, and conflicts in `React Flow`.
6. **Grounded Question Answering**: Answers current, historical, contextual, and provenance questions with explicit memory citations and conflict warnings—never fabricating stored memories.

## Tech Stack
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy, SQLite, NetworkX, scikit-learn, `google-genai`
- **Frontend**: React 18, Vite, Tailwind CSS, Lucide React, React Flow, Recharts

## Live Demo Flow
1. **Dashboard**: Inspect real-time memory counts, status distribution, conflict alerts, and activity timeline.
2. **Memory Explorer**: Filter active vs. superseded vs. conflicting records and open the detail drawer for full temporal & source provenance.
3. **Knowledge Graph**: Explore `Server Alpha`'s `Python 3.12 --[SUPERSEDES]--> Python 3.10` lineage and `PostgreSQL 16` vs. `MySQL 8.0` conflict visually.
4. **Memory Chat**: Ask *"What Python version does Server Alpha currently use?"* and *"What version did Server Alpha use previously?"* to see grounded answers with citations and conflict warnings.
5. **Conflict Center**: Resolve the database engine conflict (`Accept New`, `Retain Existing`, or `Mark Both Contextually Valid`) and inspect the immutable audit log.
6. **Ingestion Center**: Enter new natural-language statements or upload a `.txt`/`.md` file, preview extraction & conflict analysis, and commit to SQLite.

## Verification Status
- **Automated Evaluation**: 11/11 pytest cases passed (`backend/tests/test_evaluation_suite.py`) using the deterministic fallback engine.
- **Production Frontend Build**: `vite build` passes cleanly (`0` errors).
- **Local Zero-Config Execution**: Runs locally on SQLite with optional `GEMINI_API_KEY` support.
