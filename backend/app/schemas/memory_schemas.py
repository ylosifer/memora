"""Pydantic schemas for Memora API requests, responses, and internal DTOs."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


MemoryStatus = Literal["ACTIVE", "SUPERSEDED", "CONFLICTING", "REJECTED"]
ConflictOutcome = Literal["UPDATE", "COEXIST", "DUPLICATE", "CONFLICT", "REJECT"]
SourceType = Literal["user_input", "uploaded_document", "manual_entry", "imported_data"]
ResolutionAction = Literal["accept_new", "retain_existing", "mark_contextually_valid"]


class ExtractedFact(BaseModel):
    """Structured fact extracted from natural language input."""

    entity: str = Field(..., min_length=1, description="Primary entity name")
    attribute: str = Field(..., min_length=1, description="Normalized attribute name (snake_case)")
    value: str = Field(..., min_length=1, description="Attribute value")
    context: str = Field(default="general", description="Context scope (e.g., production, development, work, college)")
    source_type: SourceType = Field(default="user_input")
    confidence: float = Field(default=0.88, ge=0.0, le=1.0)
    temporal_hint: Optional[str] = Field(default=None, description="Temporal expression or cue detected in text")
    is_update_cue: bool = Field(default=False, description="True if phrasing indicates an upgrade/change/replacement")
    is_historical_cue: bool = Field(default=False, description="True if phrasing indicates past/previous state")
    evidence_text: Optional[str] = Field(default=None, description="Sentence or clause supporting this fact")


class ExtractedFactList(BaseModel):
    """Wrapper schema for Gemini structured JSON extraction."""

    facts: List[ExtractedFact] = Field(default_factory=list)


class SourceOut(BaseModel):
    """Provenance source representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_type: str
    original_content: str
    source_label: Optional[str] = None
    created_at: datetime


class RelationshipOut(BaseModel):
    """Directed relationship between memories."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_memory_id: int
    target_memory_id: int
    relationship_type: str
    created_at: datetime


class MemoryOut(BaseModel):
    """Memory fact record with optional provenance and relationships."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity: str
    attribute: str
    value: str
    context: str
    status: str
    confidence: float
    created_at: datetime
    valid_from: datetime
    valid_until: Optional[datetime] = None
    source_id: int
    conflict_id: Optional[int] = None
    source: Optional[SourceOut] = None


class MemoryDetailOut(MemoryOut):
    """Detailed memory view including relationships and audit history."""

    outgoing_relationships: List[RelationshipOut] = Field(default_factory=list)
    incoming_relationships: List[RelationshipOut] = Field(default_factory=list)
    related_memories: List[MemoryOut] = Field(default_factory=list)


class MemoryListResponse(BaseModel):
    """Paginated list of memories."""

    items: List[MemoryOut]
    total: int
    limit: int
    offset: int


class IngestRequest(BaseModel):
    """Request payload for ingesting natural-language text."""

    content: str = Field(..., min_length=1, max_length=20000)
    source_type: SourceType = Field(default="user_input")
    source_label: Optional[str] = Field(default=None, max_length=255)
    context_override: Optional[str] = Field(default=None, max_length=255)
    confidence_override: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ConflictAnalysisItem(BaseModel):
    """Result of evaluating a single extracted fact against existing memories."""

    extracted_fact: ExtractedFact
    outcome: ConflictOutcome
    reason: str
    matched_memory_ids: List[int] = Field(default_factory=list)
    conflict_id: Optional[int] = None
    stored_memory_id: Optional[int] = None


class IngestPreviewResponse(BaseModel):
    """Dry-run extraction and conflict analysis preview."""

    extracted_facts: List[ExtractedFact]
    analysis: List[ConflictAnalysisItem]
    extraction_method: str


class IngestResponse(BaseModel):
    """Result of persisting ingested facts and resolving/recording conflicts."""

    source: SourceOut
    extracted_facts: List[ExtractedFact]
    results: List[ConflictAnalysisItem]
    stored_memories: List[MemoryOut]
    superseded_memory_ids: List[int] = Field(default_factory=list)
    created_conflict_ids: List[int] = Field(default_factory=list)
    extraction_method: str


class ConflictOut(BaseModel):
    """Conflict record enriched with the involved memory details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity: str
    attribute: str
    context: str
    memory_ids: List[int]
    status: str
    resolution: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    memories: List[MemoryOut] = Field(default_factory=list)


class ConflictResolveRequest(BaseModel):
    """Manual conflict resolution payload."""

    action: ResolutionAction
    winning_memory_id: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    context_assignments: Optional[Dict[int, str]] = None


class ConflictResolveResponse(BaseModel):
    """Result of resolving a conflict."""

    conflict: ConflictOut
    updated_memories: List[MemoryOut]
    message: str


class QueryRequest(BaseModel):
    """Natural-language question against stored memories."""

    question: str = Field(..., min_length=1, max_length=2000)
    context: Optional[str] = None
    include_historical: bool = True


class MemoryCitation(BaseModel):
    """Citation referencing a stored memory and its provenance."""

    memory_id: int
    entity: str
    attribute: str
    value: str
    context: str
    status: str
    confidence: float
    valid_from: datetime
    valid_until: Optional[datetime] = None
    source_id: int
    source_type: str
    source_content: str
    relevance_score: float


class QueryResponse(BaseModel):
    """Structured answer grounded in retrieved memories."""

    question: str
    answer: str
    query_intent: str
    supporting_memories: List[MemoryCitation] = Field(default_factory=list)
    historical_memories: List[MemoryCitation] = Field(default_factory=list)
    conflict_warnings: List[str] = Field(default_factory=list)
    generation_method: str
    has_sufficient_evidence: bool


class GraphNode(BaseModel):
    """React Flow compatible node."""

    id: str
    type: str
    position: Dict[str, float]
    data: Dict[str, Any]


class GraphEdge(BaseModel):
    """React Flow compatible edge."""

    id: str
    source: str
    target: str
    label: str
    type: str = "smoothstep"
    animated: bool = False
    data: Dict[str, Any] = Field(default_factory=dict)


class GraphResponse(BaseModel):
    """Knowledge graph response constructed from database records."""

    nodes: List[GraphNode]
    edges: List[GraphEdge]
    stats: Dict[str, int]


class TimelinePoint(BaseModel):
    """Activity bucket for dashboard charts."""

    date: str
    active: int = 0
    superseded: int = 0
    conflicting: int = 0
    total: int = 0


class StatusCount(BaseModel):
    """Status distribution slice."""

    status: str
    count: int


class StatsResponse(BaseModel):
    """Dashboard summary statistics computed from SQLite."""

    total_memories: int
    active_memories: int
    historical_memories: int
    unresolved_conflicts: int
    resolved_conflicts: int
    total_entities: int
    total_sources: int
    status_distribution: List[StatusCount]
    activity_timeline: List[TimelinePoint]
    recent_updates: List[MemoryOut]
    active_conflicts: List[ConflictOut]


class AuditLogOut(BaseModel):
    """Audit trail entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    memory_id: Optional[int] = None
    details: str
    timestamp: datetime


class EntityHistoryResponse(BaseModel):
    """Chronological and contextual memory history for an entity."""

    entity: str
    active_memories: List[MemoryOut]
    historical_memories: List[MemoryOut]
    conflicting_memories: List[MemoryOut]
    relationships: List[RelationshipOut]
