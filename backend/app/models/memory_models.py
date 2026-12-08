"""SQLAlchemy ORM models for Memora temporal memory engine."""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    """Return current UTC naive datetime for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Source(Base):
    """Provenance record capturing the origin of extracted facts."""

    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    source_type = Column(String(64), nullable=False, default="user_input", index=True)
    original_content = Column(Text, nullable=False)
    source_label = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)

    memories = relationship("Memory", back_populates="source")


class Conflict(Base):
    """Tracks unresolved and resolved contradictions between memories."""

    __tablename__ = "conflicts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    entity = Column(String(255), nullable=False, index=True)
    attribute = Column(String(255), nullable=False, index=True)
    context = Column(String(255), nullable=False, default="general")
    memory_ids = Column(JSON, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="UNRESOLVED", index=True)
    resolution = Column(String(64), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)
    resolved_at = Column(DateTime, nullable=True)

    memories = relationship("Memory", back_populates="conflict", foreign_keys="Memory.conflict_id")


class Memory(Base):
    """Temporal memory fact record."""

    __tablename__ = "memories"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    entity = Column(String(255), nullable=False, index=True)
    attribute = Column(String(255), nullable=False, index=True)
    value = Column(String(1024), nullable=False)
    context = Column(String(255), nullable=False, default="general", index=True)
    status = Column(String(32), nullable=False, default="ACTIVE", index=True)
    confidence = Column(Float, nullable=False, default=0.85)
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)
    valid_from = Column(DateTime, nullable=False, default=utc_now)
    valid_until = Column(DateTime, nullable=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False, index=True)
    conflict_id = Column(Integer, ForeignKey("conflicts.id"), nullable=True, index=True)

    source = relationship("Source", back_populates="memories")
    conflict = relationship("Conflict", back_populates="memories", foreign_keys=[conflict_id])

    outgoing_relationships = relationship(
        "MemoryRelationship",
        foreign_keys="MemoryRelationship.source_memory_id",
        back_populates="source_memory",
        cascade="all, delete-orphan",
    )
    incoming_relationships = relationship(
        "MemoryRelationship",
        foreign_keys="MemoryRelationship.target_memory_id",
        back_populates="target_memory",
        cascade="all, delete-orphan",
    )
    audit_logs = relationship("AuditLog", back_populates="memory")

    __table_args__ = (
        Index("ix_memories_entity_attr_ctx", "entity", "attribute", "context"),
        Index("ix_memories_status_created", "status", "created_at"),
    )


class MemoryRelationship(Base):
    """Directed relationship between two memory records (e.g., SUPERSEDES, CONFLICTS_WITH)."""

    __tablename__ = "memory_relationships"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    source_memory_id = Column(Integer, ForeignKey("memories.id"), nullable=False, index=True)
    target_memory_id = Column(Integer, ForeignKey("memories.id"), nullable=False, index=True)
    relationship_type = Column(String(64), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    source_memory = relationship(
        "Memory",
        foreign_keys=[source_memory_id],
        back_populates="outgoing_relationships",
    )
    target_memory = relationship(
        "Memory",
        foreign_keys=[target_memory_id],
        back_populates="incoming_relationships",
    )


class AuditLog(Base):
    """Immutable audit log of all ingestion, conflict, update, and resolution events."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    action = Column(String(64), nullable=False, index=True)
    memory_id = Column(Integer, ForeignKey("memories.id"), nullable=True, index=True)
    details = Column(Text, nullable=False)
    timestamp = Column(DateTime, nullable=False, default=utc_now, index=True)

    memory = relationship("Memory", back_populates="audit_logs")
