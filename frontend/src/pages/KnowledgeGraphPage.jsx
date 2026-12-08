import React, { useCallback, useEffect, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  Handle,
  MiniMap,
  Position,
  useEdgesState,
  useNodesState,
} from "reactflow";
import "reactflow/dist/style.css";
import { RefreshCw, Share2, Info } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

function MemoraNode({ data, selected }) {
  const { nodeKind, label, status, meta } = data;

  let containerStyle = "bg-slate-900 border-slate-700 text-slate-100";
  let tagStyle = "text-slate-400";
  let kindLabel = nodeKind?.toUpperCase();

  if (nodeKind === "entity") {
    containerStyle = "bg-indigo-950/90 border-indigo-500/60 text-white";
    tagStyle = "text-indigo-300";
  } else if (nodeKind === "memory") {
    if (status === "ACTIVE") {
      containerStyle = "bg-emerald-950/75 border-emerald-500/60 text-emerald-50";
      tagStyle = "text-emerald-300";
    } else if (status === "SUPERSEDED") {
      containerStyle = "bg-amber-950/50 border-amber-500/50 border-dashed text-amber-100 opacity-85";
      tagStyle = "text-amber-300";
    } else if (status === "CONFLICTING") {
      containerStyle = "bg-rose-950/80 border-rose-500/80 text-rose-50";
      tagStyle = "text-rose-300";
    }
    kindLabel = `MEMORY · ${status}`;
  } else if (nodeKind === "context") {
    containerStyle = "bg-violet-950/70 border-violet-500/50 text-violet-100";
    tagStyle = "text-violet-300";
  } else if (nodeKind === "source") {
    containerStyle = "bg-cyan-950/70 border-cyan-500/50 text-cyan-100";
    tagStyle = "text-cyan-300";
  } else if (nodeKind === "conflict") {
    containerStyle =
      status === "UNRESOLVED"
        ? "bg-rose-950/90 border-rose-400 text-rose-100"
        : "bg-slate-900 border-emerald-500/50 text-slate-200";
    tagStyle = status === "UNRESOLVED" ? "text-rose-300" : "text-emerald-300";
  }

  return (
    <div
      className={`px-3.5 py-2.5 rounded-xl border min-w-[180px] max-w-[230px] shadow-lg transition ${containerStyle} ${
        selected ? "ring-2 ring-white/70" : ""
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-slate-400 !w-2 !h-2" />
      <div className={`text-[10px] font-mono uppercase tracking-wider mb-1 ${tagStyle}`}>
        {kindLabel}
      </div>
      <div className="text-xs font-semibold leading-snug break-words">{label}</div>
      {nodeKind === "memory" && meta?.context && (
        <div className="text-[10px] font-mono text-slate-400 mt-1">ctx: {meta.context}</div>
      )}
      <Handle type="source" position={Position.Right} className="!bg-slate-400 !w-2 !h-2" />
    </div>
  );
}

const nodeTypes = { memoraNode: MemoraNode };

export function KnowledgeGraphPage({ onSelectMemory, refreshKey }) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [stats, setStats] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getGraph();
      const styledEdges = (data.edges || []).map((e) => {
        const rel = e.data?.relType;
        let stroke = "#475569";
        if (rel === "SUPERSEDES") stroke = "#f59e0b";
        else if (rel === "CONFLICTS_WITH" || rel === "IN_CONFLICT") stroke = "#f43f5e";
        else if (rel === "HAS_CONFIGURATION" || rel === "HAS_MEMORY") stroke = "#6366f1";
        else if (rel === "PROVENANCE") stroke = "#06b6d4";
        else if (rel === "IN_CONTEXT") stroke = "#8b5cf6";

        return {
          ...e,
          style: { stroke, strokeWidth: 1.8 },
          labelStyle: { fill: "#cbd5e1", fontSize: 10, fontFamily: "monospace" },
          labelBgStyle: { fill: "#0b1120", fillOpacity: 0.85 },
        };
      });
      setNodes(data.nodes || []);
      setEdges(styledEdges);
      setStats(data.stats || null);
    } finally {
      setLoading(false);
    }
  }, [setNodes, setEdges]);

  useEffect(() => {
    loadGraph();
  }, [loadGraph, refreshKey]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
            <Share2 className="w-6 h-6 text-indigo-400" /> Knowledge Graph
          </h2>
          <p className="text-sm text-slate-400 mt-0.5">
            Interactive NetworkX graph connecting entities, active/historical facts, contexts, sources, and conflicts.
          </p>
        </div>
        <button
          onClick={loadGraph}
          className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh Graph
        </button>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 text-xs bg-slate-900/70 border border-slate-800/80 px-4 py-2.5 rounded-xl">
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-cyan-400" /> Source</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-indigo-400" /> Entity</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-emerald-400" /> Active Memory</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-amber-400" /> Historical (Superseded)</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-rose-400" /> Conflict</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-violet-400" /> Context</span>
        {stats && (
          <span className="ml-auto font-mono text-slate-400">
            {stats.total_nodes} nodes · {stats.total_edges} edges
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
        <div className="xl:col-span-3 h-[620px] rounded-2xl bg-[#070b14] border border-slate-800/90 overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onNodeClick={(_evt, node) => setSelectedNode(node)}
            fitView
            minZoom={0.2}
            maxZoom={1.8}
          >
            <Background color="#1e293b" gap={22} />
            <Controls />
            <MiniMap nodeColor="#334155" maskColor="rgba(7, 11, 20, 0.75)" />
          </ReactFlow>
        </div>

        {/* Node Details Side Panel */}
        <div className="p-4 rounded-2xl bg-slate-900/70 border border-slate-800/80 space-y-4 h-[620px] overflow-y-auto">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400 border-b border-slate-800 pb-3">
            <Info className="w-4 h-4 text-indigo-400" />
            Node Inspector
          </div>

          {!selectedNode ? (
            <p className="text-xs text-slate-400 leading-relaxed">
              Click any node in the knowledge graph to inspect its memory status, temporal validity,
              provenance source, or conflict details.
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <span className="text-slate-400 block mb-1">Type</span>
                <span className="font-mono uppercase text-indigo-300">
                  {selectedNode.data.nodeKind}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block mb-1">Label</span>
                <div className="text-sm font-semibold text-white">{selectedNode.data.label}</div>
              </div>
              {selectedNode.data.status && (
                <div>
                  <span className="text-slate-400 block mb-1">Status</span>
                  <StatusBadge value={selectedNode.data.status} />
                </div>
              )}

              <div className="pt-2 border-t border-slate-800 space-y-2">
                {Object.entries(selectedNode.data.meta || {}).map(([k, v]) => (
                  <div key={k}>
                    <span className="text-slate-500 font-mono block">{k}</span>
                    <span className="text-slate-200 break-words">
                      {Array.isArray(v) ? v.join(", ") : v === null ? "null" : String(v)}
                    </span>
                  </div>
                ))}
              </div>

              {selectedNode.data.nodeKind === "memory" && selectedNode.data.meta?.memory_id && (
                <button
                  onClick={() => onSelectMemory(selectedNode.data.meta.memory_id)}
                  className="w-full mt-2 px-3 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium transition"
                >
                  Open Full Memory Drawer
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
