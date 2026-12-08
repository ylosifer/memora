"""AI Question Answering service grounded strictly in retrieved memories and provenance."""

import logging
from typing import List, Optional
from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas.memory_schemas import MemoryCitation, QueryResponse
from app.services.retrieval_service import RetrievalService

logger = logging.getLogger(__name__)


class QAService:
    """Answers natural-language questions strictly from retrieved Memora records."""

    def __init__(self) -> None:
        self.retrieval_service = RetrievalService()

    def answer_question(
        self,
        db: Session,
        question: str,
        context: Optional[str] = None,
        include_historical: bool = True,
    ) -> QueryResponse:
        """Execute full QA pipeline: understand -> retrieve -> filter -> conflict check -> generate."""
        retrieved = self.retrieval_service.retrieve(
            db,
            question=question,
            context_filter=context,
            include_historical=include_historical,
        )

        intent: str = retrieved["intent"]
        current_mems: List[MemoryCitation] = retrieved["current_memories"]
        historical_mems: List[MemoryCitation] = retrieved["historical_memories"]
        conflict_warnings: List[str] = retrieved["conflict_warnings"]

        has_evidence = bool(current_mems or historical_mems)
        if not has_evidence:
            return QueryResponse(
                question=question,
                answer=(
                    "Insufficient evidence in Memora's memory store to answer this question. "
                    "No matching active or historical memory records were found."
                ),
                query_intent=intent,
                supporting_memories=[],
                historical_memories=[],
                conflict_warnings=conflict_warnings,
                generation_method="deterministic_fallback",
                has_sufficient_evidence=False,
            )

        settings = get_settings()
        if settings.has_gemini_key:
            try:
                answer_text = self._generate_with_gemini(
                    question=question,
                    intent=intent,
                    current_mems=current_mems,
                    historical_mems=historical_mems,
                    conflict_warnings=conflict_warnings,
                )
                return QueryResponse(
                    question=question,
                    answer=answer_text,
                    query_intent=intent,
                    supporting_memories=current_mems,
                    historical_memories=historical_mems,
                    conflict_warnings=conflict_warnings,
                    generation_method="gemini",
                    has_sufficient_evidence=True,
                )
            except Exception as exc:
                logger.warning("Gemini QA failed, using deterministic response synthesis: %s", exc)

        answer_text = self._generate_deterministic(
            question=question,
            intent=intent,
            current_mems=current_mems,
            historical_mems=historical_mems,
            conflict_warnings=conflict_warnings,
        )
        return QueryResponse(
            question=question,
            answer=answer_text,
            query_intent=intent,
            supporting_memories=current_mems,
            historical_memories=historical_mems,
            conflict_warnings=conflict_warnings,
            generation_method="deterministic_fallback",
            has_sufficient_evidence=True,
        )

    def _generate_with_gemini(
        self,
        question: str,
        intent: str,
        current_mems: List[MemoryCitation],
        historical_mems: List[MemoryCitation],
        conflict_warnings: List[str],
    ) -> str:
        """Synthesize a grounded answer via Gemini Interactions API."""
        from app.utils.gemini_client import call_gemini_interaction

        current_block = "\n".join(
            f"- [Memory #{m.memory_id} | {m.status}] {m.entity} | {m.attribute} = {m.value} "
            f"(context: {m.context}, confidence: {m.confidence}, valid_from: {m.valid_from.isoformat()}, "
            f"source #{m.source_id} [{m.source_type}]: \"{m.source_content}\")"
            for m in current_mems
        ) or "None"

        hist_block = "\n".join(
            f"- [Memory #{m.memory_id} | SUPERSEDED] {m.entity} | {m.attribute} = {m.value} "
            f"(context: {m.context}, valid_from: {m.valid_from.isoformat()}, "
            f"valid_until: {m.valid_until.isoformat() if m.valid_until else 'N/A'}, "
            f"source #{m.source_id}: \"{m.source_content}\")"
            for m in historical_mems
        ) or "None"

        conflict_block = "\n".join(f"- {w}" for w in conflict_warnings) or "None"

        prompt = (
            "You are Memora, a conflict-aware temporal memory assistant.\n"
            "Answer the user's question ONLY using the retrieved memories below. Never invent facts.\n"
            "Clearly distinguish current (ACTIVE) facts from historical (SUPERSEDED) facts, mention relevant "
            "contexts and source references, and prominently surface any unresolved conflict warnings.\n\n"
            f"Query Intent: {intent}\n"
            f"Question: {question}\n\n"
            f"Current / Conflicting Memories:\n{current_block}\n\n"
            f"Historical / Superseded Memories:\n{hist_block}\n\n"
            f"Conflict Warnings:\n{conflict_block}\n"
        )

        return call_gemini_interaction(prompt=prompt)

    @staticmethod
    def _generate_deterministic(
        question: str,
        intent: str,
        current_mems: List[MemoryCitation],
        historical_mems: List[MemoryCitation],
        conflict_warnings: List[str],
    ) -> str:
        """Construct a crisp, accurate, grounded response from retrieved records."""
        lines: List[str] = []
        active_mems = [m for m in current_mems if m.status == "ACTIVE"]
        conflicting_mems = [m for m in current_mems if m.status == "CONFLICTING"]

        if intent == "historical":
            if historical_mems:
                lead = historical_mems[0]
                lines.append(
                    f"Previously, {lead.entity} had {lead.attribute.replace('_', ' ')} = {lead.value} "
                    f"(context: {lead.context}, Memory #{lead.memory_id}, superseded at "
                    f"{lead.valid_until.strftime('%Y-%m-%d %H:%M UTC') if lead.valid_until else 'earlier'})."
                )
                for extra in historical_mems[1:3]:
                    lines.append(
                        f"Earlier record: {extra.entity} {extra.attribute.replace('_', ' ')} = {extra.value} "
                        f"(Memory #{extra.memory_id})."
                    )
            if active_mems:
                curr = active_mems[0]
                lines.append(
                    f"It was replaced by the current active value: {curr.entity} "
                    f"{curr.attribute.replace('_', ' ')} = {curr.value} "
                    f"(Memory #{curr.memory_id}, Source #{curr.source_id}: \"{curr.source_content}\")."
                )
        elif intent == "provenance":
            targets = active_mems or current_mems or historical_mems
            for m in targets[:4]:
                lines.append(
                    f"{m.entity} ({m.attribute.replace('_', ' ')} = {m.value}, status: {m.status}) "
                    f"was established by Source #{m.source_id} ({m.source_type}): \"{m.source_content}\"."
                )
        else:
            if active_mems:
                if len(active_mems) == 1:
                    m = active_mems[0]
                    lines.append(
                        f"{m.entity} currently has {m.attribute.replace('_', ' ')} = {m.value} "
                        f"(context: {m.context}, confidence: {m.confidence:.0%}, Source #{m.source_id})."
                    )
                else:
                    summary_parts = [
                        f"{m.entity} ({m.context}): {m.attribute.replace('_', ' ')} = {m.value} [Memory #{m.memory_id}]"
                        for m in active_mems[:5]
                    ]
                    lines.append("Current active memories: " + "; ".join(summary_parts) + ".")
            if historical_mems:
                prev = historical_mems[0]
                lines.append(
                    f"Historical context: previously {prev.entity} had {prev.attribute.replace('_', ' ')} = "
                    f"{prev.value} (Memory #{prev.memory_id}, status: SUPERSEDED)."
                )

        if conflicting_mems and not active_mems:
            opts = " vs ".join(f"{m.attribute}={m.value} (Memory #{m.memory_id})" for m in conflicting_mems)
            lines.append(f"Conflicting values exist for {conflicting_mems[0].entity}: {opts}.")

        if conflict_warnings:
            lines.append("Conflict Warning: " + " ".join(conflict_warnings))

        if not lines:
            return "No matching active or historical memories were found for this query."
        return "\n\n".join(lines)
