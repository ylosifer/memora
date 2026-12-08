"""Memory ingestion, exploration, stats, graph, history, and QA endpoints."""

from collections import defaultdict
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.memory_models import Conflict, Memory, Source
from app.schemas.memory_schemas import (
    ConflictOut,
    EntityHistoryResponse,
    GraphResponse,
    IngestPreviewResponse,
    IngestRequest,
    IngestResponse,
    MemoryDetailOut,
    MemoryListResponse,
    MemoryOut,
    QueryRequest,
    QueryResponse,
    SourceOut,
    SourceType,
    StatsResponse,
    StatusCount,
    TimelinePoint,
)
from app.services.conflict_service import ConflictService
from app.services.extraction_service import ExtractionService
from app.services.graph_service import GraphService
from app.services.provenance_service import ProvenanceService
from app.services.qa_service import QAService
from app.services.temporal_service import TemporalService
from app.utils.text_utils import normalize_context, normalize_entity

router = APIRouter(prefix="/memories", tags=["memories"])

extraction_service = ExtractionService()
conflict_service = ConflictService()
qa_service = QAService()


@router.post("/ingest/preview", response_model=IngestPreviewResponse)
def preview_ingest(payload: IngestRequest, db: Session = Depends(get_db)):
    """Extract facts and preview conflict outcomes without writing to SQLite."""
    facts, method = extraction_service.extract_facts(
        payload.content,
        source_type=payload.source_type,
        context_override=payload.context_override,
        confidence_override=payload.confidence_override,
    )
    analysis = conflict_service.preview_facts(db, facts)
    return IngestPreviewResponse(
        extracted_facts=facts,
        analysis=analysis,
        extraction_method=method,
    )


@router.post("/ingest", response_model=IngestResponse)
def ingest_memories(payload: IngestRequest, db: Session = Depends(get_db)):
    """Extract structured facts, run conflict detection, and persist temporal memories."""
    facts, method = extraction_service.extract_facts(
        payload.content,
        source_type=payload.source_type,
        context_override=payload.context_override,
        confidence_override=payload.confidence_override,
    )
    if not facts:
        raise HTTPException(
            status_code=422,
            detail="No structured facts could be extracted from the provided input.",
        )

    source = ProvenanceService.create_source(
        db,
        source_type=payload.source_type,
        original_content=payload.content,
        source_label=payload.source_label,
    )

    results = []
    stored_memories: List[Memory] = []
    superseded_ids: List[int] = []
    created_conflict_ids: List[int] = []

    for fact in facts:
        item, mem, sup_ids, conflict_id = conflict_service.apply_ingested_fact(
            db, fact=fact, source_id=source.id
        )
        results.append(item)
        if mem is not None:
            stored_memories.append(mem)
        superseded_ids.extend(sup_ids)
        if conflict_id is not None and conflict_id not in created_conflict_ids:
            created_conflict_ids.append(conflict_id)

    db.commit()
    db.refresh(source)
    for m in stored_memories:
        db.refresh(m)

    return IngestResponse(
        source=SourceOut.model_validate(source),
        extracted_facts=facts,
        results=results,
        stored_memories=[MemoryOut.model_validate(m) for m in stored_memories],
        superseded_memory_ids=superseded_ids,
        created_conflict_ids=created_conflict_ids,
        extraction_method=method,
    )


@router.post("/ingest/file", response_model=IngestResponse)
async def ingest_document(
    file: UploadFile = File(...),
    context_override: Optional[str] = Form(default=None),
    source_type: SourceType = Form(default="uploaded_document"),
    db: Session = Depends(get_db),
):
    """Ingest a plain-text, markdown, or JSON document upload."""
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded file must be UTF-8 text.")

    if not text.strip():
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    payload = IngestRequest(
        content=text,
        source_type=source_type,
        source_label=file.filename or "uploaded_file",
        context_override=context_override,
    )
    return ingest_memories(payload, db=db)


@router.get("/stats", response_model=StatsResponse)
def get_memory_stats(db: Session = Depends(get_db)):
    """Compute live dashboard statistics directly from SQLite."""
    all_memories = (
        db.query(Memory)
        .options(joinedload(Memory.source))
        .order_by(Memory.created_at.desc(), Memory.id.desc())
        .all()
    )
    total = len(all_memories)
    active = sum(1 for m in all_memories if m.status == "ACTIVE")
    historical = sum(1 for m in all_memories if m.status == "SUPERSEDED")
    conflicting_count = sum(1 for m in all_memories if m.status == "CONFLICTING")

    unresolved_conflicts = (
        db.query(Conflict)
        .filter(Conflict.status == "UNRESOLVED")
        .order_by(Conflict.created_at.desc())
        .all()
    )
    resolved_conflicts_count = db.query(Conflict).filter(Conflict.status == "RESOLVED").count()

    entities = {normalize_entity(m.entity) for m in all_memories}
    total_sources = db.query(Source).count()

    status_dist = [
        StatusCount(status="ACTIVE", count=active),
        StatusCount(status="SUPERSEDED", count=historical),
        StatusCount(status="CONFLICTING", count=conflicting_count),
    ]

    # Build timeline grouped by YYYY-MM-DD (or HH:MM bucket if single day)
    buckets = defaultdict(lambda: {"active": 0, "superseded": 0, "conflicting": 0, "total": 0})
    for m in sorted(all_memories, key=lambda x: x.created_at):
        day_key = m.created_at.strftime("%Y-%m-%d")
        buckets[day_key]["total"] += 1
        if m.status == "ACTIVE":
            buckets[day_key]["active"] += 1
        elif m.status == "SUPERSEDED":
            buckets[day_key]["superseded"] += 1
        elif m.status == "CONFLICTING":
            buckets[day_key]["conflicting"] += 1

    timeline = [TimelinePoint(date=k, **v) for k, v in sorted(buckets.items())]

    mem_by_id = {m.id: m for m in all_memories}
    conflict_outs: List[ConflictOut] = []
    for c in unresolved_conflicts:
        linked = [MemoryOut.model_validate(mem_by_id[mid]) for mid in (c.memory_ids or []) if mid in mem_by_id]
        conflict_outs.append(
            ConflictOut(
                id=c.id,
                entity=c.entity,
                attribute=c.attribute,
                context=c.context,
                memory_ids=c.memory_ids or [],
                status=c.status,
                resolution=c.resolution,
                resolution_notes=c.resolution_notes,
                created_at=c.created_at,
                resolved_at=c.resolved_at,
                memories=linked,
            )
        )

    return StatsResponse(
        total_memories=total,
        active_memories=active,
        historical_memories=historical,
        unresolved_conflicts=len(unresolved_conflicts),
        resolved_conflicts=resolved_conflicts_count,
        total_entities=len(entities),
        total_sources=total_sources,
        status_distribution=status_dist,
        activity_timeline=timeline,
        recent_updates=[MemoryOut.model_validate(m) for m in all_memories[:8]],
        active_conflicts=conflict_outs,
    )


@router.get("/graph", response_model=GraphResponse)
def get_knowledge_graph(db: Session = Depends(get_db)):
    """Return live NetworkX-backed knowledge graph nodes and edges for React Flow."""
    return GraphService.build_graph(db)


@router.get("/history/{entity}", response_model=EntityHistoryResponse)
def get_entity_history(entity: str, db: Session = Depends(get_db)):
    """Return active, historical (superseded), and conflicting memories for an entity."""
    history = TemporalService.get_entity_history(db, entity)
    return EntityHistoryResponse(
        entity=history["entity"],
        active_memories=[MemoryOut.model_validate(m) for m in history["active_memories"]],
        historical_memories=[MemoryOut.model_validate(m) for m in history["historical_memories"]],
        conflicting_memories=[MemoryOut.model_validate(m) for m in history["conflicting_memories"]],
        relationships=history["relationships"],
    )


@router.post("/query", response_model=QueryResponse)
def query_memories(payload: QueryRequest, db: Session = Depends(get_db)):
    """Answer natural-language questions grounded in retrieved temporal memories."""
    return qa_service.answer_question(
        db,
        question=payload.question,
        context=payload.context,
        include_historical=payload.include_historical,
    )


@router.get("", response_model=MemoryListResponse)
def list_memories(
    status: Optional[str] = Query(default=None, description="Filter by ACTIVE, SUPERSEDED, CONFLICTING"),
    context: Optional[str] = Query(default=None),
    entity: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """Retrieve memories with filtering and pagination."""
    query = (
        db.query(Memory)
        .options(joinedload(Memory.source))
        .order_by(Memory.created_at.desc(), Memory.id.desc())
    )
    items = query.all()

    if status and status.upper() != "ALL":
        target_status = status.upper()
        if target_status == "HISTORICAL":
            target_status = "SUPERSEDED"
        items = [m for m in items if m.status == target_status]

    if context and context.lower() != "all":
        norm_ctx = normalize_context(context)
        items = [m for m in items if m.context == norm_ctx]

    if entity and entity.lower() != "all":
        norm_ent = normalize_entity(entity)
        items = [m for m in items if normalize_entity(m.entity) == norm_ent]

    if search and search.strip():
        q = search.strip().lower()
        items = [
            m
            for m in items
            if q in m.entity.lower()
            or q in m.attribute.lower()
            or q in m.value.lower()
            or q in m.context.lower()
            or (m.source and q in m.source.original_content.lower())
        ]

    total = len(items)
    sliced = items[offset : offset + limit]
    return MemoryListResponse(
        items=[MemoryOut.model_validate(m) for m in sliced],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{memory_id}", response_model=MemoryDetailOut)
def get_memory_detail(memory_id: int, db: Session = Depends(get_db)):
    """Retrieve full details, provenance, and relationships for a specific memory."""
    mem = (
        db.query(Memory)
        .options(
            joinedload(Memory.source),
            joinedload(Memory.outgoing_relationships),
            joinedload(Memory.incoming_relationships),
        )
        .filter(Memory.id == memory_id)
        .first()
    )
    if not mem:
        raise HTTPException(status_code=404, detail=f"Memory #{memory_id} not found.")

    related_ids = {r.target_memory_id for r in mem.outgoing_relationships} | {
        r.source_memory_id for r in mem.incoming_relationships
    }
    related = []
    if related_ids:
        related = (
            db.query(Memory)
            .options(joinedload(Memory.source))
            .filter(Memory.id.in_(related_ids))
            .all()
        )

    return MemoryDetailOut(
        id=mem.id,
        entity=mem.entity,
        attribute=mem.attribute,
        value=mem.value,
        context=mem.context,
        status=mem.status,
        confidence=mem.confidence,
        created_at=mem.created_at,
        valid_from=mem.valid_from,
        valid_until=mem.valid_until,
        source_id=mem.source_id,
        conflict_id=mem.conflict_id,
        source=SourceOut.model_validate(mem.source) if mem.source else None,
        outgoing_relationships=mem.outgoing_relationships,
        incoming_relationships=mem.incoming_relationships,
        related_memories=[MemoryOut.model_validate(r) for r in related],
    )
