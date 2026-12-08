# Memora Architecture

## Overview

**Memora** is a Conflict-Aware Temporal Memory Engine designed for AI agents. Instead of storing flat conversation transcripts or unversioned vector chunks, Memora decomposes natural language into structured entity–attribute–value–context assertions, evaluates each assertion against existing state via a deterministic conflict engine, preserves full temporal history (`valid_from` / `valid_until`), tracks provenance, and builds a live NetworkX knowledge graph.

## High-Level Data Flow

```
Natural Language / Document Upload
          │
          ▼
  ExtractionService (Gemini Structured JSON or Deterministic NLP Fallback)
          │
          ▼
   ConflictService (UPDATE | COEXIST | DUPLICATE | CONFLICT | REJECT)
          │
          ├── UPDATE ──► TemporalService (Mark old SUPERSEDED + valid_until, link SUPERSEDES)
          ├── COEXIST ─► TemporalService (Store ACTIVE in distinct context, link COEXISTS_WITH)
          ├── DUPLICATE► AuditLog (Skip redundant insert)
          ├── CONFLICT ► Conflict Table + Mark involved memories CONFLICTING + link CONFLICTS_WITH
          └── REJECT ──► AuditLog (Reject low-confidence / invalid assertion)
          │
          ▼
  SQLite (memories, sources, conflicts, memory_relationships, audit_logs)
          │
          ├──► GraphService (NetworkX DiGraph → React Flow nodes & edges)
          ├──► RetrievalService (Entity/Attribute/Context/Temporal/TF-IDF ranking)
          └──► QAService (Grounded answer with citations, provenance & conflict warnings)
```

## Backend Modules

- **`app/models/memory_models.py`**: SQLAlchemy ORM models (`Source`, `Memory`, `Conflict`, `MemoryRelationship`, `AuditLog`) with foreign keys and composite indexes.
- **`app/services/extraction_service.py`**: Uses `google-genai` Interactions API (`response_format` with Pydantic JSON schema) when `GEMINI_API_KEY` is configured, and falls back deterministically to multi-pattern regex/linguistic extraction.
- **`app/services/conflict_service.py`**: Deterministic conflict classification and manual resolution (`accept_new`, `retain_existing`, `mark_contextually_valid`).
- **`app/services/temporal_service.py`**: Non-destructive state transitions (`ACTIVE` → `SUPERSEDED`), validity windows, and entity history reconstruction.
- **`app/services/provenance_service.py`**: Source tracking (`user_input`, `uploaded_document`, `manual_entry`, `imported_data`) and immutable audit logging.
- **`app/services/retrieval_service.py`**: Intent classification (`current`, `historical`, `provenance`, `conflict`) + multi-signal scoring (entity, attribute, context, TF-IDF cosine similarity). Never surfaces `SUPERSEDED` memories as current facts.
- **`app/services/graph_service.py`**: Builds a live `networkx.DiGraph` from database rows and computes layered coordinates for React Flow.
- **`app/services/qa_service.py`**: Grounded QA pipeline returning direct answers, current/historical citations, and conflict warnings without fabricating facts.

## Frontend Modules

- **React 18 + Vite + Tailwind CSS** dark-first SaaS console:
  - `DashboardPage`: Live KPIs, Recharts status distribution & timeline, conflict alerts, recent updates.
  - `MemoryExplorerPage`: Searchable, filterable table with `MemoryDetailDrawer` metadata/provenance inspection.
  - `KnowledgeGraphPage`: Interactive React Flow graph with custom status-styled nodes and inspector panel.
  - `MemoryChatPage`: Conversational QA interface with supporting/historical citations and conflict warnings.
  - `ConflictCenterPage`: Side-by-side contradiction comparison, manual resolution controls, and audit trail.
  - `IngestionCenterPage`: Natural language input, `.txt`/`.md` upload, live extraction & conflict preview, and commit confirmation.
