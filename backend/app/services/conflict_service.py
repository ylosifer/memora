"""Deterministic Conflict Detection & Resolution Service."""

import re
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.memory_models import Conflict, Memory, utc_now
from app.schemas.memory_schemas import (
    ConflictAnalysisItem,
    ConflictOutcome,
    ConflictResolveRequest,
    ExtractedFact,
)
from app.services.provenance_service import ProvenanceService
from app.services.temporal_service import TemporalService
from app.utils.text_utils import (
    attributes_are_compatible_conflict,
    normalize_attribute,
    normalize_context,
    normalize_entity,
    normalize_value,
)

MIN_ACCEPTABLE_CONFIDENCE = 0.35

RUNTIME_GROUP = {
    "python_version",
    "java_version",
    "node_version",
    "go_version",
    "rust_version",
    "ruby_version",
    "php_version",
    "programming_language",
    "runtime",
    "primary_language",
}

GENERIC_CONTEXTS = {"general", "server_configuration", "infrastructure", "application"}


def _parse_version_tuple(value: str) -> Optional[Tuple[int, ...]]:
    """Parse semantic version numbers such as '3.10' or '3.12.1' for monotonic comparison."""
    m = re.search(r"(\d+(?:\.\d+)+|\d+)", value)
    if not m:
        return None
    parts = m.group(1).split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None


def _contexts_match(ctx_a: str, ctx_b: str) -> bool:
    """
    Determine whether two contexts represent the same operational scope.
    Generic contexts (e.g., 'general' and 'server_configuration') overlap unless
    two distinct specific scopes (e.g., 'work' vs 'college', 'production' vs 'development') differ.
    """
    a = normalize_context(ctx_a)
    b = normalize_context(ctx_b)
    if a == b:
        return True
    if a in GENERIC_CONTEXTS and b in GENERIC_CONTEXTS:
        return True
    return False


def _attributes_overlap(attr_a: str, val_a: str, attr_b: str, val_b: str) -> bool:
    """Determine if two attributes govern the same fact slot."""
    na = normalize_attribute(attr_a)
    nb = normalize_attribute(attr_b)
    if attributes_are_compatible_conflict(na, val_a, nb, val_b):
        return True
    if na in RUNTIME_GROUP and nb in RUNTIME_GROUP:
        return True
    return False


class ConflictService:
    """Deterministic engine evaluating incoming facts against existing memories."""

    def analyze_fact(
        self,
        db: Session,
        fact: ExtractedFact,
    ) -> Tuple[ConflictOutcome, str, List[Memory]]:
        """
        Classify an incoming ExtractedFact into one of:
        REJECT, DUPLICATE, UPDATE, COEXIST, CONFLICT.
        """
        # 1. Validate quality / confidence -> REJECT
        if (
            not fact.entity.strip()
            or not fact.attribute.strip()
            or not fact.value.strip()
            or fact.value.strip().lower() in {"unknown", "n/a", "none", "null"}
            or fact.confidence < MIN_ACCEPTABLE_CONFIDENCE
        ):
            return (
                "REJECT",
                f"Fact rejected due to insufficient confidence ({fact.confidence:.2f}) or incomplete value.",
                [],
            )

        norm_ent = normalize_entity(fact.entity)
        norm_attr = normalize_attribute(fact.attribute)
        norm_val = normalize_value(fact.value)
        norm_ctx = normalize_context(fact.context)

        # Fetch all active and conflicting memories for this entity
        candidates = [
            m
            for m in db.query(Memory)
            .filter(Memory.status.in_(["ACTIVE", "CONFLICTING"]))
            .order_by(Memory.created_at.asc(), Memory.id.asc())
            .all()
            if normalize_entity(m.entity) == norm_ent
        ]

        # Filter to overlapping attribute family
        attr_matches = [
            m for m in candidates if _attributes_overlap(m.attribute, m.value, norm_attr, fact.value)
        ]

        if not attr_matches:
            return ("UPDATE" if fact.is_update_cue else "COEXIST") if False else (
                "COEXIST" if candidates else "UPDATE",
                "New fact recorded for entity.",
                [],
            )

        # Check exact duplicate first (same entity, same attribute, same value, matching context)
        for existing in attr_matches:
            if (
                normalize_attribute(existing.attribute) == norm_attr
                and normalize_value(existing.value) == norm_val
                and _contexts_match(existing.context, norm_ctx)
            ):
                return (
                    "DUPLICATE",
                    f"Duplicate of existing memory #{existing.id} ({existing.entity} {existing.attribute}={existing.value} in {existing.context}).",
                    [existing],
                )

        # Separate same-context matches from different-context matches
        same_context_matches = [m for m in attr_matches if _contexts_match(m.context, norm_ctx)]
        diff_context_matches = [m for m in attr_matches if not _contexts_match(m.context, norm_ctx)]

        if not same_context_matches and diff_context_matches:
            return (
                "COEXIST",
                f"Fact coexists with existing memories because context '{norm_ctx}' differs from {[m.context for m in diff_context_matches]}.",
                diff_context_matches,
            )

        # Evaluate same-context matches
        # If incoming fact is explicitly historical, we should not overwrite active current state
        if fact.is_historical_cue:
            return (
                "COEXIST",
                "Historical fact preserved alongside current memory.",
                same_context_matches,
            )

        # Check for UPDATE signals:
        # 1) Explicit update/upgrade/migration cue in natural language
        # 2) Same specific attribute with clear newer version (only if update cue OR same attribute e.g. python_version)
        same_exact_attr = [
            m for m in same_context_matches if normalize_attribute(m.attribute) == norm_attr
        ]

        if fact.is_update_cue:
            return (
                "UPDATE",
                f"Update cue detected ('{fact.temporal_hint or 'upgrade/change'}'); supersedes memory IDs {[m.id for m in same_context_matches]}.",
                same_context_matches,
            )

        # Check if same exact attribute with higher semantic version (e.g. 3.10 -> 3.12)
        # Note: if someone states a LOWER version without an update cue, e.g. 3.12 -> 3.9, that's a CONFLICT!
        if same_exact_attr:
            new_ver = _parse_version_tuple(fact.value)
            if new_ver is not None:
                all_older_lower = True
                has_comparable = False
                for m in same_exact_attr:
                    old_ver = _parse_version_tuple(m.value)
                    if old_ver is not None:
                        has_comparable = True
                        if new_ver <= old_ver:
                            all_older_lower = False
                if has_comparable and all_older_lower and fact.temporal_hint in {
                    "last week", "today", "currently", "now", "recently", "yesterday"
                }:
                    return (
                        "UPDATE",
                        f"Newer version ({fact.value}) with temporal cue supersedes {[m.id for m in same_exact_attr]}.",
                        same_exact_attr,
                    )

        # Otherwise: incompatible values on same entity, overlapping attribute, same context, no update cue -> CONFLICT!
        return (
            "CONFLICT",
            f"Contradiction detected on {fact.entity} ({norm_attr} in '{norm_ctx}'): incoming '{fact.value}' conflicts with {[f'{m.attribute}={m.value}' for m in same_context_matches]}.",
            same_context_matches,
        )

    def preview_facts(self, db: Session, facts: List[ExtractedFact]) -> List[ConflictAnalysisItem]:
        """Run non-mutating conflict analysis preview for extracted facts."""
        items: List[ConflictAnalysisItem] = []
        for fact in facts:
            outcome, reason, matched = self.analyze_fact(db, fact)
            # If there were no prior matches at all, classify display outcome clearly as UPDATE (initial assertion) -> NEW/ACTIVE
            display_outcome = outcome
            if not matched and outcome in {"UPDATE", "COEXIST"}:
                display_outcome = "UPDATE" if fact.is_update_cue else "COEXIST"
            items.append(
                ConflictAnalysisItem(
                    extracted_fact=fact,
                    outcome=display_outcome,
                    reason=reason,
                    matched_memory_ids=[m.id for m in matched],
                )
            )
        return items

    def apply_ingested_fact(
        self,
        db: Session,
        fact: ExtractedFact,
        source_id: int,
    ) -> Tuple[ConflictAnalysisItem, Optional[Memory], List[int], Optional[int]]:
        """
        Execute conflict decision and persist memory, relationships, conflicts, and audit logs.
        Returns: (analysis_item, stored_memory, superseded_ids, created_conflict_id)
        """
        outcome, reason, matched = self.analyze_fact(db, fact)
        matched_ids = [m.id for m in matched]

        # 1. REJECT
        if outcome == "REJECT":
            ProvenanceService.log_audit(
                db,
                action="REJECTED",
                memory_id=None,
                details=f"Rejected fact ({fact.entity}, {fact.attribute}={fact.value}): {reason}",
            )
            return (
                ConflictAnalysisItem(
                    extracted_fact=fact,
                    outcome="REJECT",
                    reason=reason,
                    matched_memory_ids=[],
                ),
                None,
                [],
                None,
            )

        # 2. DUPLICATE
        if outcome == "DUPLICATE":
            existing = matched[0]
            ProvenanceService.log_audit(
                db,
                action="DUPLICATE_SKIPPED",
                memory_id=existing.id,
                details=f"Skipped duplicate of memory #{existing.id} from source #{source_id}.",
            )
            return (
                ConflictAnalysisItem(
                    extracted_fact=fact,
                    outcome="DUPLICATE",
                    reason=reason,
                    matched_memory_ids=matched_ids,
                    stored_memory_id=existing.id,
                ),
                None,
                [],
                None,
            )

        # 3. UPDATE (or initial fact creation when matched is empty)
        if outcome == "UPDATE":
            new_mem = TemporalService.create_memory(
                db,
                fact=fact,
                source_id=source_id,
                status="ACTIVE",
            )
            superseded_ids: List[int] = []
            for old_mem in matched:
                TemporalService.supersede_memory(db, old_mem, new_mem)
                superseded_ids.append(old_mem.id)
                # If old memory was in an unresolved conflict, mark conflict resolved by update
                if old_mem.conflict_id:
                    conflict = db.query(Conflict).filter(Conflict.id == old_mem.conflict_id).first()
                    if conflict and conflict.status == "UNRESOLVED":
                        conflict.status = "RESOLVED"
                        conflict.resolution = "superseded_by_update"
                        conflict.resolution_notes = f"Automatically superseded by memory #{new_mem.id}."
                        conflict.resolved_at = utc_now()

            action = "UPDATE_DETECTED" if superseded_ids else "INGEST"
            ProvenanceService.log_audit(
                db,
                action=action,
                memory_id=new_mem.id,
                details=(
                    f"Stored ACTIVE memory #{new_mem.id} ({new_mem.entity} {new_mem.attribute}={new_mem.value})"
                    + (f"; superseded {superseded_ids}." if superseded_ids else ".")
                ),
            )
            return (
                ConflictAnalysisItem(
                    extracted_fact=fact,
                    outcome="UPDATE",
                    reason=reason,
                    matched_memory_ids=matched_ids,
                    stored_memory_id=new_mem.id,
                ),
                new_mem,
                superseded_ids,
                None,
            )

        # 4. COEXIST
        if outcome == "COEXIST":
            status = "SUPERSEDED" if fact.is_historical_cue else "ACTIVE"
            valid_until = utc_now() if fact.is_historical_cue else None
            new_mem = TemporalService.create_memory(
                db,
                fact=fact,
                source_id=source_id,
                status=status,
                valid_until=valid_until,
            )
            for other in matched:
                TemporalService.link_memories(db, new_mem.id, other.id, "COEXISTS_WITH")
            ProvenanceService.log_audit(
                db,
                action="COEXIST_DETECTED" if matched else "INGEST",
                memory_id=new_mem.id,
                details=f"Stored {status} memory #{new_mem.id} in context '{new_mem.context}'.",
            )
            return (
                ConflictAnalysisItem(
                    extracted_fact=fact,
                    outcome="COEXIST",
                    reason=reason,
                    matched_memory_ids=matched_ids,
                    stored_memory_id=new_mem.id,
                ),
                new_mem,
                [],
                None,
            )

        # 5. CONFLICT
        # Reuse existing unresolved conflict for the same entity + context + overlapping attr if present
        existing_conflict: Optional[Conflict] = None
        for m in matched:
            if m.conflict_id:
                c = db.query(Conflict).filter(Conflict.id == m.conflict_id, Conflict.status == "UNRESOLVED").first()
                if c:
                    existing_conflict = c
                    break

        if existing_conflict is None:
            existing_conflict = Conflict(
                entity=fact.entity,
                attribute=normalize_attribute(fact.attribute),
                context=normalize_context(fact.context),
                memory_ids=list(matched_ids),
                status="UNRESOLVED",
                created_at=utc_now(),
            )
            db.add(existing_conflict)
            db.flush()

        new_mem = TemporalService.create_memory(
            db,
            fact=fact,
            source_id=source_id,
            status="CONFLICTING",
            conflict_id=existing_conflict.id,
        )

        # Mark involved active memories as CONFLICTING too so contradiction is explicit
        involved_ids = list(dict.fromkeys(list(existing_conflict.memory_ids or []) + matched_ids + [new_mem.id]))
        existing_conflict.memory_ids = involved_ids

        for m in matched:
            m.status = "CONFLICTING"
            m.conflict_id = existing_conflict.id
            TemporalService.link_memories(db, new_mem.id, m.id, "CONFLICTS_WITH")

        ProvenanceService.log_audit(
            db,
            action="CONFLICT_DETECTED",
            memory_id=new_mem.id,
            details=(
                f"Conflict #{existing_conflict.id} created on {new_mem.entity} ({new_mem.attribute} in '{new_mem.context}') "
                f"involving memories {involved_ids}."
            ),
        )
        return (
            ConflictAnalysisItem(
                extracted_fact=fact,
                outcome="CONFLICT",
                reason=reason,
                matched_memory_ids=matched_ids,
                conflict_id=existing_conflict.id,
                stored_memory_id=new_mem.id,
            ),
            new_mem,
            [],
            existing_conflict.id,
        )

    @staticmethod
    def resolve_conflict(
        db: Session,
        conflict: Conflict,
        payload: ConflictResolveRequest,
    ) -> Tuple[Conflict, List[Memory], str]:
        """
        Manually resolve a conflict via one of:
        - accept_new: newest (or specified winning_memory_id) becomes ACTIVE; others become SUPERSEDED.
        - retain_existing: oldest/existing (or specified winning_memory_id) becomes ACTIVE; others become SUPERSEDED.
        - mark_contextually_valid: all memories become ACTIVE with distinct contexts.
        """
        memories = (
            db.query(Memory)
            .filter(Memory.id.in_(conflict.memory_ids or []))
            .order_by(Memory.created_at.asc(), Memory.id.asc())
            .all()
        )
        if not memories:
            conflict.status = "RESOLVED"
            conflict.resolution = payload.action
            conflict.resolution_notes = payload.notes
            conflict.resolved_at = utc_now()
            return conflict, [], "Conflict marked resolved (no linked memories found)."

        now = utc_now()
        if payload.action == "mark_contextually_valid":
            for idx, mem in enumerate(memories):
                mem.status = "ACTIVE"
                mem.valid_until = None
                if payload.context_assignments and mem.id in payload.context_assignments:
                    mem.context = normalize_context(payload.context_assignments[mem.id])
                elif idx > 0 and mem.context == memories[0].context:
                    mem.context = normalize_context(f"{mem.context}_variant_{idx + 1}")
            for i in range(1, len(memories)):
                TemporalService.link_memories(db, memories[i].id, memories[0].id, "COEXISTS_WITH")
            msg = "All conflicting memories marked contextually valid and set to ACTIVE."
        else:
            if payload.winning_memory_id and any(m.id == payload.winning_memory_id for m in memories):
                winner = next(m for m in memories if m.id == payload.winning_memory_id)
            elif payload.action == "accept_new":
                winner = memories[-1]
            else:  # retain_existing
                winner = memories[0]

            winner.status = "ACTIVE"
            winner.valid_until = None

            for mem in memories:
                if mem.id != winner.id:
                    TemporalService.supersede_memory(db, mem, winner)

            msg = f"Conflict resolved via '{payload.action}': memory #{winner.id} is now ACTIVE."

        conflict.status = "RESOLVED"
        conflict.resolution = payload.action
        conflict.resolution_notes = payload.notes or msg
        conflict.resolved_at = now

        ProvenanceService.log_audit(
            db,
            action="CONFLICT_RESOLVED",
            memory_id=memories[-1].id,
            details=f"Conflict #{conflict.id} resolved ({payload.action}). {conflict.resolution_notes}",
        )
        db.flush()
        return conflict, memories, msg
