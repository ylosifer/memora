"""Conflict inspection and manual resolution endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.memory_models import Conflict, Memory
from app.schemas.memory_schemas import (
    ConflictOut,
    ConflictResolveRequest,
    ConflictResolveResponse,
    MemoryOut,
)
from app.services.conflict_service import ConflictService

router = APIRouter(prefix="/conflicts", tags=["conflicts"])


def _serialize_conflict(db: Session, conflict: Conflict) -> ConflictOut:
    mem_ids = conflict.memory_ids or []
    memories = []
    if mem_ids:
        memories = (
            db.query(Memory)
            .options(joinedload(Memory.source))
            .filter(Memory.id.in_(mem_ids))
            .order_by(Memory.created_at.asc(), Memory.id.asc())
            .all()
        )
    return ConflictOut(
        id=conflict.id,
        entity=conflict.entity,
        attribute=conflict.attribute,
        context=conflict.context,
        memory_ids=mem_ids,
        status=conflict.status,
        resolution=conflict.resolution,
        resolution_notes=conflict.resolution_notes,
        created_at=conflict.created_at,
        resolved_at=conflict.resolved_at,
        memories=[MemoryOut.model_validate(m) for m in memories],
    )


@router.get("", response_model=List[ConflictOut])
def list_conflicts(
    status: Optional[str] = Query(default="UNRESOLVED", description="UNRESOLVED, RESOLVED, or ALL"),
    db: Session = Depends(get_db),
):
    """Retrieve unresolved conflicts (or filter by status=RESOLVED / ALL)."""
    q = db.query(Conflict).order_by(Conflict.created_at.desc(), Conflict.id.desc())
    if status and status.upper() != "ALL":
        q = q.filter(Conflict.status == status.upper())
    conflicts = q.all()
    return [_serialize_conflict(db, c) for c in conflicts]


@router.post("/{conflict_id}/resolve", response_model=ConflictResolveResponse)
def resolve_conflict(
    conflict_id: int,
    payload: ConflictResolveRequest,
    db: Session = Depends(get_db),
):
    """Manually resolve an active conflict and record an audit log entry."""
    conflict = db.query(Conflict).filter(Conflict.id == conflict_id).first()
    if not conflict:
        raise HTTPException(status_code=404, detail=f"Conflict #{conflict_id} not found.")
    if conflict.status == "RESOLVED":
        raise HTTPException(status_code=400, detail=f"Conflict #{conflict_id} is already resolved.")

    updated_conflict, updated_memories, message = ConflictService.resolve_conflict(
        db, conflict=conflict, payload=payload
    )
    db.commit()
    db.refresh(updated_conflict)
    for m in updated_memories:
        db.refresh(m)

    return ConflictResolveResponse(
        conflict=_serialize_conflict(db, updated_conflict),
        updated_memories=[MemoryOut.model_validate(m) for m in updated_memories],
        message=message,
    )
