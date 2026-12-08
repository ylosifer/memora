# Memora Evaluation Report

## Evaluation Methodology

All evaluation tests were executed locally against isolated temporary SQLite databases using `pytest` (`backend/tests/test_evaluation_suite.py`) and verified live against the FastAPI + Vite stack. Because `GEMINI_API_KEY` was not set in the local environment during evaluation, all extraction and question-answering metrics reflect the deterministic fallback engine.

## Summary Results

- **Test Suite**: `backend/tests/test_evaluation_suite.py`
- **Total Test Cases**: 11
- **Passed**: 11
- **Failed**: 0
- **Pass Rate**: 100% (11 / 11 deterministic fixture suites)

## Category Breakdown

| # | Evaluation Category | Test Function | Result | Observed Verification |
|---|---|---|---|---|
| 1 | Fact extraction accuracy | `test_01_fact_extraction_multi_sentence` | PASSED | Extracted 2 atomic facts (`Server A`, `python_version`, `3.10` and `3.12` with `is_update_cue=True`) from multi-sentence input. |
| 2 | Duplicate detection | `test_02_duplicate_detection` | PASSED | Second identical assertion classified as `DUPLICATE`; 0 redundant memory rows inserted. |
| 3 | Update detection | `test_03_update_detection_and_superseded_history` | PASSED | Upgrade input classified as `UPDATE`; prior record transitioned to `SUPERSEDED` with `valid_until` set and `SUPERSEDES` edge created. |
| 4 | Context-aware coexistence | `test_04_context_aware_coexistence` | PASSED | `"I use Python at work."` and `"I use Java at college."` classified as `COEXIST` with both `ACTIVE` in distinct contexts. |
| 5 | Contradiction detection & rejection | `test_05_contradiction_and_reject_detection` | PASSED | Incompatible `"Server A uses Python 3.12."` vs `"Server A uses Java 21."` created `UNRESOLVED` conflict; low-confidence rumor (`0.2`) classified as `REJECT`. |
| 6 | Temporal retrieval | `test_06_temporal_current_retrieval` | PASSED | Current query returned `3.12` and excluded `SUPERSEDED` memories from `supporting_memories`. |
| 7 | Historical retrieval | `test_07_historical_retrieval` | PASSED | Historical query identified `intent="historical"`, returned `3.10` in `historical_memories`, and `/api/memories/history/Server A` returned 1 active + 1 historical record. |
| 8 | Provenance correctness | `test_08_provenance_correctness` | PASSED | Preserved `source_type="manual_entry"` and original input text in both memory detail and QA citations. |
| 9 | Manual conflict resolution | `test_09_manual_conflict_resolution` | PASSED | `retain_existing` kept `PostgreSQL 16` as `ACTIVE`, moved `MySQL 8.0` to `SUPERSEDED`, marked conflict `RESOLVED`, and logged `CONFLICT_DETECTED` + `CONFLICT_RESOLVED` in `audit_logs`. |
| 10 | Knowledge graph consistency & demo | `test_10_knowledge_graph_and_demo_scenario` | PASSED | Verified `SUPERSEDES`, `CONFLICTS_WITH`, `PROVENANCE`, and `IN_CONTEXT` edges in NetworkX graph output. |
| 11 | Insufficient evidence & file upload | `test_11_insufficient_evidence_and_file_upload` | PASSED | Unrelated query returned `has_sufficient_evidence=False`; `.txt` upload extracted and persisted 2 memories. |

## Live End-to-End Verification (Observed)

- `GET /api/health` → `200 OK` (`status: "healthy"`, `database: "connected"`, `llm_mode: "deterministic_fallback"`)
- `GET http://127.0.0.1:5173/api/health` (Vite proxy) → `200 OK` (`healthy`)
- `GET /api/memories/stats` → `total_memories: 6`, `active_memories: 3`, `historical_memories: 1`, `unresolved_conflicts: 1`, `total_entities: 2`, `total_sources: 6`
- `GET /api/memories/graph` → `18` nodes, `22` edges
- SQLite persistence verified at `backend/memora.db` (`139,264` bytes).

## Known Limitations

1. **Deterministic Fallback Coverage**: Without a `GEMINI_API_KEY`, extraction relies on linguistic regex patterns; complex multi-clause prose outside supported patterns may require Gemini structured extraction for best recall.
2. **Gemini Live API Call Untested Without Credentials**: The `google-genai` Interactions API path is implemented and schema-validated via Pydantic, but live remote API execution was not tested because `GEMINI_API_KEY` is not configured in this environment.
3. **Single-Host SQLite**: Designed for local/hackathon deployment with SQLite; concurrent multi-writer production scaling would require migrating `DATABASE_URL` to PostgreSQL.
