"""Temporal memory lifecycle management service."""

from datetime import datetime
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.memory_models import Memory, MemoryRelationship, utc_now
from app.schemas.memory_schemas import ExtractedFact
from app.utils.text_utils import display_entity, normalize_attribute, normalize_context, normalize_entity


class TemporalService:
    """Manages creation, superseding, valid_from/valid_until windows, and historical chains."""

    @staticmethod
    def create_memory(
        db: Session,
        fact: ExtractedFact,
        source_id: int,
        status: str = "ACTIVE",
        conflict_id: Optional[int] = None,
        valid_from: Optional[datetime] = None,
        valid_until: Optional[datetime] = None,
    ) -> Memory:
        """Insert a new temporal memory record without overwriting history."""
        now = utc_now()
        memory = Memory(
            entity=display_entity(fact.entity),
            attribute=normalize_attribute(fact.attribute),
            value=fact.value.strip(),
            context=normalize_context(fact.context),
            status=status,
            confidence=fact.confidence,
            created_at=now,
            valid_from=valid_from or now,
            valid_until=valid_until,
            source_id=source_id,
            conflict_id=conflict_id,
        )
        db.add(memory)
        db.flush()
        return memory

    @staticmethod
    def supersede_memory(
        db: Session,
        old_memory: Memory,
        new_memory: Memory,
    ) -> MemoryRelationship:
        """
        Mark old_memory as SUPERSEDED, close its valid_until window,
        and link new_memory -> SUPERSEDES -> old_memory.
        """
        now = utc_now()
        old_memory.status = "SUPERSEDED"
        old_memory.valid_until = now
        rel = MemoryRelationship(
            source_memory_id=new_memory.id,
            target_memory_id=old_memory.id,
            relationship_type="SUPERSEDES",
            created_at=now,
        )
        db.add(rel)
        db.flush()
        return rel

    @staticmethod
    def link_memories(
        db: Session,
        source_memory_id: int,
        target_memory_id: int,
        relationship_type: str,
    ) -> MemoryRelationship:
        """Create a directed MemoryRelationship edge."""
        rel = MemoryRelationship(
            source_memory_id=source_memory_id,
            target_memory_id=target_memory_id,
            relationship_type=relationship_type,
            created_at=utc_now(),
        )
        db.add(rel)
        db.flush()
        return rel

    @staticmethod
    def get_entity_history(db: Session, entity: str) -> Dict[str, List]:
        """Return active, historical (superseded), conflicting memories and relationships for an entity."""
        norm_target = normalize_entity(entity)
        all_memories = db.query(Memory).order_by(Memory.created_at.asc(), Memory.id.asc()).all()
        matching = [m for m in all_memories if normalize_entity(m.entity) == norm_target]

        active = [m for m in matching if m.status == "ACTIVE"]
        historical = [m for m in matching if m.status == "SUPERSEDED"]
        conflicting = [m for m in matching if m.status == "CONFLICTING"]

        mem_ids = {m.id for m in matching}
        relationships = []
        if mem_ids:
            relationships = (
                db.query(MemoryRelationship)
                .filter(
                    (MemoryRelationship.source_memory_id.in_(mem_ids))
                    | (MemoryRelationship.target_memory_id.in_(mem_ids))
                )
                .order_by(MemoryRelationship.created_at.asc())
                .all()
            )

        canonical_name = matching[0].entity if matching else display_entity(entity)
        return {
            "entity": canonical_name,
            "active_memories": active,
            "historical_memories": historical,
            "conflicting_memories": conflicting,
            "relationships": relationships,
        }
