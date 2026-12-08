"""Audit log inspection endpoint."""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.memory_models import AuditLog
from app.schemas.memory_schemas import AuditLogOut

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=List[AuditLogOut])
def list_audit_logs(
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Return chronological audit trail of memory mutations and conflict resolutions."""
    q = db.query(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
    if action:
        q = q.filter(AuditLog.action == action.upper())
    return q.limit(limit).all()
