"""Preconfigured demonstration scenario runner using real backend services."""

from typing import Dict, List
from sqlalchemy.orm import Session

from app.models.memory_models import AuditLog, Conflict, Memory, MemoryRelationship, Source
from app.schemas.memory_schemas import IngestRequest
from app.services.conflict_service import ConflictService
from app.services.extraction_service import ExtractionService
from app.services.provenance_service import ProvenanceService


DEMO_INPUTS = [
    ("Server Alpha runs Python 3.10.", "user_input", "demo_step_1_initial_runtime"),
    ("Server Alpha was upgraded to Python 3.12.", "user_input", "demo_step_2_runtime_upgrade"),
    ("Server Alpha is deployed in the production environment.", "user_input", "demo_step_3_deployment_env"),
    ("The development server runs Python 3.11.", "user_input", "demo_step_4_dev_context"),
    ("Server Alpha uses PostgreSQL 16.", "user_input", "demo_step_5_database_engine"),
    # Intentionally contradictory fact to demonstrate unresolved conflict detection & resolution
    ("Server Alpha uses MySQL 8.0.", "imported_data", "demo_step_6_contradictory_db"),
]


class DemoService:
    """Seeds or resets the preconfigured Memora infrastructure demo dataset."""

    def __init__(self) -> None:
        self.extractor = ExtractionService()
        self.conflict_service = ConflictService()

    def seed_demo(self, db: Session, reset_first: bool = False) -> Dict:
        """Ingest the demonstration scenario through the real extraction & conflict pipeline."""
        if reset_first:
            self.reset_database(db)
        elif db.query(Memory).count() > 0:
            return {
                "seeded": False,
                "message": "Database already contains memories. Use reset=true to re-seed demo dataset.",
                "memories_created": 0,
            }

        created_memories: List[int] = []
        created_conflicts: List[int] = []
        superseded_ids: List[int] = []

        for text, source_type, label in DEMO_INPUTS:
            source = ProvenanceService.create_source(
                db,
                source_type=source_type,
                original_content=text,
                source_label=label,
            )
            facts, _method = self.extractor.extract_facts(text, source_type=source_type)
            for fact in facts:
                _item, stored_mem, sup_ids, conflict_id = self.conflict_service.apply_ingested_fact(
                    db, fact=fact, source_id=source.id
                )
                if stored_mem:
                    created_memories.append(stored_mem.id)
                superseded_ids.extend(sup_ids)
                if conflict_id:
                    created_conflicts.append(conflict_id)

        ProvenanceService.log_audit(
            db,
            action="DEMO_SEEDED",
            memory_id=None,
            details=f"Seeded {len(created_memories)} demo memories, {len(superseded_ids)} superseded, {len(created_conflicts)} conflicts.",
        )
        db.commit()

        return {
            "seeded": True,
            "message": "Demonstration scenario ingested successfully.",
            "memories_created": len(created_memories),
            "superseded_count": len(superseded_ids),
            "conflicts_created": len(set(created_conflicts)),
        }

    @staticmethod
    def reset_database(db: Session) -> None:
        """Clear all records cleanly in FK-safe order."""
        db.query(AuditLog).delete()
        db.query(MemoryRelationship).delete()
        db.query(Memory).delete()
        db.query(Conflict).delete()
        db.query(Source).delete()
        db.commit()
