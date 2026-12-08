import React, { useEffect, useMemo, useState } from "react";
import { Search, Filter, Eye } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

export function MemoryExplorerPage({ onSelectMemory, refreshKey }) {
  const [memories, setMemories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [contextFilter, setContextFilter] = useState("all");
  const [entityFilter, setEntityFilter] = useState("all");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .listMemories({ limit: 200 })
      .then((res) => {
        if (!cancelled) setMemories(res.items || []);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const contexts = useMemo(
    () => Array.from(new Set(memories.map((m) => m.context))).sort(),
    [memories]
  );
  const entities = useMemo(
    () => Array.from(new Set(memories.map((m) => m.entity))).sort(),
    [memories]
  );

  const filtered = useMemo(() => {
    return memories.filter((m) => {
      if (statusFilter !== "ALL") {
        const target = statusFilter === "HISTORICAL" ? "SUPERSEDED" : statusFilter;
        if (m.status !== target) return false;
      }
      if (contextFilter !== "all" && m.context !== contextFilter) return false;
      if (entityFilter !== "all" && m.entity !== entityFilter) return false;
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        const hit =
          m.entity.toLowerCase().includes(q) ||
          m.attribute.toLowerCase().includes(q) ||
          m.value.toLowerCase().includes(q) ||
          m.context.toLowerCase().includes(q) ||
          (m.source?.original_content || "").toLowerCase().includes(q);
        if (!hit) return false;
      }
      return true;
    });
  }, [memories, statusFilter, contextFilter, entityFilter, search]);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Memory Explorer</h2>
        <p className="text-sm text-slate-400 mt-0.5">
          Inspect active, superseded historical, and conflicting memories with full provenance.
        </p>
      </div>

      {/* Filters */}
      <div className="p-4 rounded-2xl bg-slate-900/70 border border-slate-800/80 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search entity, attribute, value, or source text..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-950/80 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
          />
        </div>

        <div className="flex items-center gap-1.5 bg-slate-950/80 p-1 rounded-xl border border-slate-800">
          {["ALL", "ACTIVE", "HISTORICAL", "CONFLICTING"].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                statusFilter === st
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {st}
            </button>
          ))}
        </div>

        <select
          value={contextFilter}
          onChange={(e) => setContextFilter(e.target.value)}
          className="px-3 py-2 rounded-xl bg-slate-950/80 border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
        >
          <option value="all">All Contexts</option>
          {contexts.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select
          value={entityFilter}
          onChange={(e) => setEntityFilter(e.target.value)}
          className="px-3 py-2 rounded-xl bg-slate-950/80 border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
        >
          <option value="all">All Entities</option>
          {entities.map((ent) => (
            <option key={ent} value={ent}>
              {ent}
            </option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="rounded-2xl bg-slate-900/70 border border-slate-800/80 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 text-[11px] font-mono uppercase tracking-wider text-slate-400 bg-slate-950/50">
                <th className="py-3.5 px-4">Entity</th>
                <th className="py-3.5 px-4">Attribute</th>
                <th className="py-3.5 px-4">Value</th>
                <th className="py-3.5 px-4">Context</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4">Confidence</th>
                <th className="py-3.5 px-4">Created</th>
                <th className="py-3.5 px-4">Source</th>
                <th className="py-3.5 px-4 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-slate-400">
                    Loading memories...
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-slate-500">
                    No matching memory records found.
                  </td>
                </tr>
              ) : (
                filtered.map((m) => (
                  <tr
                    key={m.id}
                    onClick={() => onSelectMemory(m.id)}
                    className="hover:bg-slate-800/40 cursor-pointer transition"
                  >
                    <td className="py-3 px-4 font-medium text-white">{m.entity}</td>
                    <td className="py-3 px-4 font-mono text-xs text-indigo-300">{m.attribute}</td>
                    <td className="py-3 px-4 text-slate-100 font-medium">{m.value}</td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-300">{m.context}</td>
                    <td className="py-3 px-4">
                      <StatusBadge value={m.status} />
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-300">
                      {Math.round(m.confidence * 100)}%
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-400">
                      {new Date(m.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-400 max-w-[200px] truncate">
                      {m.source ? `#${m.source.id} (${m.source.source_type})` : `#${m.source_id}`}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectMemory(m.id);
                        }}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700/60"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
