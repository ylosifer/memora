"""Provenance and audit logging service."""

from typing import Optional
from sqlalchemy.orm import Session

from app.models.memory_models import AuditLog, Source, utc_now


class ProvenanceService:
    """Manages source creation and immutable audit log entries."""

    @staticmethod
    def create_source(
        db: Session,
        source_type: str,
        original_content: str,
        source_label: Optional[str] = None,
    ) -> Source:
        """Persist a provenance Source record."""
        source = Source(
            source_type=source_type,
            original_content=original_content.strip(),
            source_label=source_label,
            created_at=utc_now(),
        )
        db.add(source)
        db.flush()
        return source

    @staticmethod
    def log_audit(
        db: Session,
        action: str,
        details: str,
        memory_id: Optional[int] = None,
    ) -> AuditLog:
        """Record an immutable audit log entry."""
        entry = AuditLog(
            action=action,
            memory_id=memory_id,
            details=details,
            timestamp=utc_now(),
        )
        db.add(entry)
        db.flush()
        return entry
