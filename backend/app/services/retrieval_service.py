"""Context-aware, temporal, and conflict-aware retrieval engine."""

import re
from typing import Dict, List, Optional, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session, joinedload

from app.models.memory_models import Conflict, Memory, MemoryRelationship
from app.schemas.memory_schemas import MemoryCitation
from app.utils.text_utils import normalize_context, normalize_entity

HISTORICAL_QUERY_RE = re.compile(
    r"\b(previous|previously|old|older|former|formerly|used to|before|history|historical|replaced|superseded|prior|earlier|was|were|why was)\b",
    re.IGNORECASE,
)

PROVENANCE_QUERY_RE = re.compile(
    r"\b(source|origin|where did|who said|which source|established|recorded|when was|provenance)\b",
    re.IGNORECASE,
)

CONFLICT_QUERY_RE = re.compile(
    r"\b(conflict|contradict|contradiction|discrepancy|mismatch|issue|warning)\b",
    re.IGNORECASE,
)


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9_.+#-]+", text.lower()))


class RetrievalService:
    """Retrieves relevant active, historical, and conflicting memories for queries."""

    @staticmethod
    def classify_query_intent(question: str) -> str:
        """Determine whether the query seeks current state, historical state, provenance, or conflicts."""
        if CONFLICT_QUERY_RE.search(question):
            return "conflict"
        if HISTORICAL_QUERY_RE.search(question):
            return "historical"
        if PROVENANCE_QUERY_RE.search(question):
            return "provenance"
        return "current"

    def retrieve(
        self,
        db: Session,
        question: str,
        context_filter: Optional[str] = None,
        include_historical: bool = True,
        top_k: int = 8,
    ) -> Dict:
        """
        Retrieve ranked current and historical memories plus conflict warnings.
        Never returns SUPERSEDED memories in the current_memories list.
        """
        intent = self.classify_query_intent(question)
        all_memories: List[Memory] = (
            db.query(Memory)
            .options(joinedload(Memory.source))
            .order_by(Memory.created_at.desc(), Memory.id.desc())
            .all()
        )
        if not all_memories:
            return {
                "intent": intent,
                "current_memories": [],
                "historical_memories": [],
                "conflict_warnings": [],
            }

        q_tokens = _tokenize(question)
        q_lower = question.lower()
        norm_ctx_filter = normalize_context(context_filter) if context_filter else None

        # Detect explicit context terms mentioned in the question (e.g., work, college, production, development)
        known_contexts = {m.context for m in all_memories if m.context and m.context != "general"}
        mentioned_contexts = {c for c in known_contexts if re.search(rf"\b{re.escape(c)}\b", q_lower)}

        # Detect entities mentioned in the question
        mentioned_entities = {
            normalize_entity(m.entity)
            for m in all_memories
            if normalize_entity(m.entity) in q_lower
            or all(tok in q_tokens for tok in _tokenize(m.entity) if len(tok) > 1)
        }
        # Handle "I" / "my" -> "User" entity
        if re.search(r"\b(i|my|me)\b", q_lower):
            mentioned_entities.add("user")

        # Compute TF-IDF similarity safely
        corpus = [
            f"{m.entity} {m.attribute.replace('_', ' ')} {m.value} {m.context} {m.source.original_content if m.source else ''}"
            for m in all_memories
        ]
        tfidf_scores = [0.0] * len(all_memories)
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            mat = vec.fit_transform(corpus + [question])
            sims = cosine_similarity(mat[-1], mat[:-1]).flatten()
            tfidf_scores = [float(s) for s in sims]
        except ValueError:
            pass

        scored: List[Tuple[float, Memory]] = []
        for idx, mem in enumerate(all_memories):
            if norm_ctx_filter and mem.context != norm_ctx_filter:
                continue

            score = tfidf_scores[idx] * 2.5
            mem_ent_norm = normalize_entity(mem.entity)
            mem_attr_tokens = _tokenize(mem.attribute.replace("_", " "))
            mem_val_tokens = _tokenize(mem.value)
            mem_ent_tokens = _tokenize(mem.entity)

            # Entity match boost
            if mem_ent_norm in mentioned_entities:
                score += 4.0
            elif mem_ent_tokens & q_tokens:
                score += 1.8 * len(mem_ent_tokens & q_tokens)

            # Attribute match boost
            attr_overlap = mem_attr_tokens & q_tokens
            if attr_overlap:
                score += 2.2 * len(attr_overlap)
            if "version" in q_tokens and mem.attribute.endswith("_version"):
                score += 1.5
            if ("language" in q_tokens or "languages" in q_tokens) and mem.attribute == "programming_language":
                score += 2.5
            if ("database" in q_tokens or "db" in q_tokens) and mem.attribute == "database_engine":
                score += 2.5
            if ("environment" in q_tokens or "deployed" in q_tokens) and mem.attribute == "environment":
                score += 2.2

            # Value match boost
            if mem_val_tokens & q_tokens:
                score += 1.6 * len(mem_val_tokens & q_tokens)

            # Context match boost
            if mem.context in mentioned_contexts:
                score += 3.0

            # Status / temporal prioritization
            if intent == "historical":
                if mem.status == "SUPERSEDED":
                    score += 1.8
            else:
                if mem.status == "ACTIVE":
                    score += 1.5
                elif mem.status == "CONFLICTING":
                    score += 1.1
                elif mem.status == "SUPERSEDED":
                    score -= 0.4

            # Require minimum relevance so unrelated facts aren't hallucinated as evidence
            if score >= 1.2 or (intent in {"provenance", "conflict"} and score >= 0.4):
                scored.append((score, mem))

        # If asking about conflicts generally with no entity filter, pull all CONFLICTING memories
        if intent == "conflict" and not scored:
            for mem in all_memories:
                if mem.status == "CONFLICTING":
                    scored.append((3.0, mem))

        # If asking "which source established the current configuration?" with no specific entity
        if intent == "provenance" and not mentioned_entities and not scored:
            for mem in all_memories:
                if mem.status == "ACTIVE":
                    scored.append((2.0, mem))

        scored.sort(key=lambda item: (item[0], item[1].created_at, item[1].id), reverse=True)

        current_citations: List[MemoryCitation] = []
        historical_citations: List[MemoryCitation] = []

        # Also pull direct SUPERSEDES counterparts so "Why was Python 3.10 replaced?" includes the replacement!
        selected_ids = {m.id for _, m in scored[:top_k]}
        extra_memories: List[Tuple[float, Memory]] = []
        if selected_ids:
            rels = (
                db.query(MemoryRelationship)
                .filter(
                    (MemoryRelationship.source_memory_id.in_(selected_ids))
                    | (MemoryRelationship.target_memory_id.in_(selected_ids))
                )
                .all()
            )
            neighbor_ids = set()
            for r in rels:
                if r.relationship_type == "SUPERSEDES":
                    neighbor_ids.add(r.source_memory_id)
                    neighbor_ids.add(r.target_memory_id)
            missing_ids = neighbor_ids - selected_ids
            if missing_ids:
                for m in all_memories:
                    if m.id in missing_ids:
                        extra_memories.append((1.5, m))

        combined = scored[:top_k] + extra_memories
        seen = set()
        for rel_score, mem in combined:
            if mem.id in seen:
                continue
            seen.add(mem.id)
            citation = MemoryCitation(
                memory_id=mem.id,
                entity=mem.entity,
                attribute=mem.attribute,
                value=mem.value,
                context=mem.context,
                status=mem.status,
                confidence=mem.confidence,
                valid_from=mem.valid_from,
                valid_until=mem.valid_until,
                source_id=mem.source_id,
                source_type=mem.source.source_type if mem.source else "user_input",
                source_content=mem.source.original_content if mem.source else "",
                relevance_score=round(rel_score, 3),
            )
            if mem.status == "SUPERSEDED":
                if include_historical:
                    historical_citations.append(citation)
            else:
                current_citations.append(citation)

        # Build conflict warnings for any involved entities or conflicting memories
        conflict_warnings: List[str] = []
        relevant_entities = {normalize_entity(c.entity) for c in current_citations + historical_citations}
        unresolved_conflicts = db.query(Conflict).filter(Conflict.status == "UNRESOLVED").all()
        for conflict in unresolved_conflicts:
            if normalize_entity(conflict.entity) in relevant_entities or intent == "conflict":
                involved = [m for m in all_memories if m.id in (conflict.memory_ids or [])]
                values_desc = ", ".join(f"{m.attribute}={m.value} (source #{m.source_id})" for m in involved)
                conflict_warnings.append(
                    f"Unresolved conflict #{conflict.id} on {conflict.entity} ({conflict.context}): {values_desc}."
                )

        return {
            "intent": intent,
            "current_memories": current_citations,
            "historical_memories": historical_citations,
            "conflict_warnings": conflict_warnings,
        }
