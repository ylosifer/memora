"""NetworkX-backed knowledge graph builder exported for React Flow visualization."""

from typing import Dict, List
import networkx as nx
from sqlalchemy.orm import Session, joinedload

from app.models.memory_models import Conflict, Memory, MemoryRelationship, Source
from app.schemas.memory_schemas import GraphEdge, GraphNode, GraphResponse
from app.utils.text_utils import normalize_entity


class GraphService:
    """Constructs a live NetworkX DiGraph from SQLite records and serializes it for React Flow."""

    @staticmethod
    def build_graph(db: Session) -> GraphResponse:
        """Build knowledge graph connecting entities, memories, contexts, sources, and conflicts."""
        memories: List[Memory] = (
            db.query(Memory)
            .options(joinedload(Memory.source))
            .order_by(Memory.created_at.asc(), Memory.id.asc())
            .all()
        )
        relationships: List[MemoryRelationship] = db.query(MemoryRelationship).all()
        conflicts: List[Conflict] = db.query(Conflict).all()
        sources: List[Source] = db.query(Source).all()

        graph = nx.DiGraph()

        # Track unique entity & context nodes
        entities_seen: Dict[str, str] = {}
        contexts_seen: Dict[str, str] = {}
        sources_used = set()

        for mem in memories:
            ent_key = normalize_entity(mem.entity)
            ent_node_id = f"entity:{ent_key}"
            if ent_node_id not in entities_seen:
                entities_seen[ent_node_id] = mem.entity
                graph.add_node(
                    ent_node_id,
                    kind="entity",
                    label=mem.entity,
                    meta={"entity": mem.entity},
                )

            mem_node_id = f"memory:{mem.id}"
            graph.add_node(
                mem_node_id,
                kind="memory",
                label=f"{mem.attribute}: {mem.value}",
                status=mem.status,
                meta={
                    "memory_id": mem.id,
                    "entity": mem.entity,
                    "attribute": mem.attribute,
                    "value": mem.value,
                    "context": mem.context,
                    "status": mem.status,
                    "confidence": mem.confidence,
                    "valid_from": mem.valid_from.isoformat(),
                    "valid_until": mem.valid_until.isoformat() if mem.valid_until else None,
                    "source_id": mem.source_id,
                    "source_type": mem.source.source_type if mem.source else "user_input",
                    "source_content": mem.source.original_content if mem.source else "",
                    "conflict_id": mem.conflict_id,
                },
            )

            # Entity -> Memory edge
            edge_label = "HAS_CONFIGURATION" if mem.context == "server_configuration" else "HAS_MEMORY"
            graph.add_edge(ent_node_id, mem_node_id, label=edge_label, rel_type=edge_label)

            # Context node + Memory -> Context edge
            ctx_node_id = f"context:{mem.context}"
            if ctx_node_id not in contexts_seen:
                contexts_seen[ctx_node_id] = mem.context
                graph.add_node(
                    ctx_node_id,
                    kind="context",
                    label=f"ctx: {mem.context}",
                    meta={"context": mem.context},
                )
            graph.add_edge(mem_node_id, ctx_node_id, label="IN_CONTEXT", rel_type="IN_CONTEXT")

            # Source node + Source -> Memory edge
            sources_used.add(mem.source_id)

        for src in sources:
            if src.id not in sources_used:
                continue
            src_node_id = f"source:{src.id}"
            snippet = src.original_content[:48] + ("..." if len(src.original_content) > 48 else "")
            graph.add_node(
                src_node_id,
                kind="source",
                label=f"Source #{src.id} ({src.source_type})",
                meta={
                    "source_id": src.id,
                    "source_type": src.source_type,
                    "source_label": src.source_label,
                    "original_content": src.original_content,
                    "snippet": snippet,
                    "created_at": src.created_at.isoformat(),
                },
            )

        for mem in memories:
            graph.add_edge(f"source:{mem.source_id}", f"memory:{mem.id}", label="PROVENANCE", rel_type="PROVENANCE")

        # Memory-to-memory relationships (SUPERSEDES, CONFLICTS_WITH, COEXISTS_WITH)
        for rel in relationships:
            src_id = f"memory:{rel.source_memory_id}"
            tgt_id = f"memory:{rel.target_memory_id}"
            if src_id in graph and tgt_id in graph:
                graph.add_edge(src_id, tgt_id, label=rel.relationship_type, rel_type=rel.relationship_type)

        # Conflict nodes
        for conflict in conflicts:
            c_node_id = f"conflict:{conflict.id}"
            graph.add_node(
                c_node_id,
                kind="conflict",
                label=f"Conflict #{conflict.id} ({conflict.status})",
                status=conflict.status,
                meta={
                    "conflict_id": conflict.id,
                    "entity": conflict.entity,
                    "attribute": conflict.attribute,
                    "context": conflict.context,
                    "status": conflict.status,
                    "resolution": conflict.resolution,
                    "memory_ids": conflict.memory_ids,
                },
            )
            for mid in conflict.memory_ids or []:
                m_node_id = f"memory:{mid}"
                if m_node_id in graph:
                    graph.add_edge(m_node_id, c_node_id, label="IN_CONFLICT", rel_type="IN_CONFLICT")

        # Compute clean deterministic layered positions for React Flow
        positions = GraphService._compute_layered_positions(graph, memories, conflicts)

        rf_nodes: List[GraphNode] = []
        for node_id, attrs in graph.nodes(data=True):
            rf_nodes.append(
                GraphNode(
                    id=node_id,
                    type="memoraNode",
                    position=positions.get(node_id, {"x": 0.0, "y": 0.0}),
                    data={
                        "nodeKind": attrs.get("kind"),
                        "label": attrs.get("label"),
                        "status": attrs.get("status"),
                        "meta": attrs.get("meta", {}),
                    },
                )
            )

        rf_edges: List[GraphEdge] = []
        for idx, (u, v, attrs) in enumerate(graph.edges(data=True)):
            rel_type = attrs.get("rel_type", "RELATED")
            rf_edges.append(
                GraphEdge(
                    id=f"edge:{idx}:{u}->{v}",
                    source=u,
                    target=v,
                    label=attrs.get("label", rel_type),
                    type="smoothstep",
                    animated=rel_type in {"SUPERSEDES", "CONFLICTS_WITH", "IN_CONFLICT"},
                    data={"relType": rel_type},
                )
            )

        return GraphResponse(
            nodes=rf_nodes,
            edges=rf_edges,
            stats={
                "total_nodes": graph.number_of_nodes(),
                "total_edges": graph.number_of_edges(),
                "entities": len(entities_seen),
                "memories": len(memories),
                "contexts": len(contexts_seen),
                "conflicts": len(conflicts),
            },
        )

    @staticmethod
    def _compute_layered_positions(
        graph: nx.DiGraph,
        memories: List[Memory],
        conflicts: List[Conflict],
    ) -> Dict[str, Dict[str, float]]:
        """Assign deterministic non-overlapping column positions by node kind."""
        positions: Dict[str, Dict[str, float]] = {}

        entities = [n for n, d in graph.nodes(data=True) if d.get("kind") == "entity"]
        sources = [n for n, d in graph.nodes(data=True) if d.get("kind") == "source"]
        active_mems = [
            f"memory:{m.id}" for m in memories if m.status == "ACTIVE" and f"memory:{m.id}" in graph
        ]
        other_mems = [
            f"memory:{m.id}" for m in memories if m.status != "ACTIVE" and f"memory:{m.id}" in graph
        ]
        contexts = [n for n, d in graph.nodes(data=True) if d.get("kind") == "context"]
        conflict_nodes = [f"conflict:{c.id}" for c in conflicts if f"conflict:{c.id}" in graph]

        def place_column(node_ids: List[str], x: float, y_step: float = 125.0, y_offset: float = 40.0):
            for idx, nid in enumerate(node_ids):
                positions[nid] = {"x": float(x), "y": float(y_offset + idx * y_step)}

        place_column(sources, x=40, y_step=120)
        place_column(entities, x=320, y_step=160, y_offset=70)
        place_column(active_mems, x=620, y_step=125)
        place_column(other_mems, x=920, y_step=125, y_offset=60)
        place_column(contexts, x=1220, y_step=110)
        place_column(conflict_nodes, x=1220, y_step=130, y_offset=max(120, len(contexts) * 115 + 80))

        return positions
