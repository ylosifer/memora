import React, { useEffect, useState } from "react";
import { AlertTriangle, Check, ShieldAlert, History } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

export function ConflictCenterPage({ onMutated, onSelectMemory, refreshKey }) {
  const [statusTab, setStatusTab] = useState("UNRESOLVED");
  const [conflicts, setConflicts] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [notesById, setNotesById] = useState({});
  const [resolvingId, setResolvingId] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const loadData = async () => {
    const [cList, logs] = await Promise.all([
      api.listConflicts(statusTab),
      api.listAuditLogs(25),
    ]);
    setConflicts(cList);
    setAuditLogs(logs);
  };

  useEffect(() => {
    loadData();
  }, [statusTab, refreshKey]);

  const handleResolve = async (conflictId, action, winningMemoryId = null) => {
    setResolvingId(conflictId);
    setFeedback(null);
    try {
      const res = await api.resolveConflict(conflictId, {
        action,
        winning_memory_id: winningMemoryId,
        notes: notesById[conflictId] || undefined,
      });
      setFeedback({ type: "success", text: res.message });
      onMutated();
      await loadData();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setResolvingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
            <ShieldAlert className="w-6 h-6 text-rose-400" /> Conflict Center
          </h2>
          <p className="text-sm text-slate-400 mt-0.5">
            Inspect contradictory claims, compare provenance sources, and execute auditable resolutions.
          </p>
        </div>

        <div className="flex items-center gap-1.5 bg-slate-900 p-1 rounded-xl border border-slate-800">
          {["UNRESOLVED", "RESOLVED", "ALL"].map((tab) => (
            <button
              key={tab}
              onClick={() => setStatusTab(tab)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                statusTab === tab
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div
          className={`p-3.5 rounded-xl text-sm border ${
            feedback.type === "success"
              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
              : "bg-rose-500/10 border-rose-500/30 text-rose-300"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Conflict Cards */}
      {conflicts.length === 0 ? (
        <div className="p-8 rounded-2xl bg-slate-900/70 border border-slate-800/80 text-center space-y-2">
          <Check className="w-8 h-8 text-emerald-400 mx-auto" />
          <div className="text-base font-semibold text-white">No {statusTab.toLowerCase()} conflicts</div>
          <p className="text-xs text-slate-400">
            Ingest contradictory facts in the Ingestion Center to test deterministic contradiction detection.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {conflicts.map((c) => (
            <div
              key={c.id}
              className="p-5 rounded-2xl bg-slate-900/75 border border-slate-800/90 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div className="flex items-center gap-2.5">
                  <AlertTriangle
                    className={`w-5 h-5 ${
                      c.status === "UNRESOLVED" ? "text-rose-400" : "text-emerald-400"
                    }`}
                  />
                  <div>
                    <h3 className="text-base font-semibold text-white">
                      Conflict #{c.id}: {c.entity} ·{" "}
                      <span className="font-mono text-indigo-300">{c.attribute}</span>
                    </h3>
                    <p className="text-xs text-slate-400 font-mono">
                      context: {c.context} · detected {new Date(c.created_at).toLocaleString()}
                    </p>
                  </div>
                </div>
                <StatusBadge value={c.status} />
              </div>

              {/* Competing Claims */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {c.memories.map((m, idx) => (
                  <div
                    key={m.id}
                    className="p-4 rounded-xl bg-slate-950/75 border border-slate-800 space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-mono text-slate-400">
                        {idx === 0 ? "Earlier Claim" : "Newer Claim"} · Memory #{m.id}
                      </span>
                      <StatusBadge value={m.status} />
                    </div>
                    <div className="text-lg font-semibold text-white">{m.value}</div>
                    <div className="text-xs text-slate-400 space-y-1">
                      <div>
                        Attribute: <span className="font-mono text-slate-300">{m.attribute}</span> · Confidence:{" "}
                        <span className="font-mono">{Math.round(m.confidence * 100)}%</span>
                      </div>
                      {m.source && (
                        <div className="p-2 rounded bg-slate-900 border border-slate-800/80 text-slate-300">
                          Source #{m.source.id} ({m.source.source_type}): "{m.source.original_content}"
                        </div>
                      )}
                    </div>
                    <button
                      onClick={() => onSelectMemory(m.id)}
                      className="text-[11px] text-indigo-400 hover:text-indigo-300 font-medium"
                    >
                      Inspect full metadata →
                    </button>
                  </div>
                ))}
              </div>

              {c.status === "UNRESOLVED" ? (
                <div className="pt-2 space-y-3">
                  <input
                    type="text"
                    value={notesById[c.id] || ""}
                    onChange={(e) => setNotesById({ ...notesById, [c.id]: e.target.value })}
                    placeholder="Optional audit resolution notes (e.g., Verified against production cluster)..."
                    className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      disabled={resolvingId === c.id}
                      onClick={() => handleResolve(c.id, "accept_new")}
                      className="px-3.5 py-2 rounded-xl text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white transition disabled:opacity-50"
                    >
                      Accept New Information
                    </button>
                    <button
                      disabled={resolvingId === c.id}
                      onClick={() => handleResolve(c.id, "retain_existing")}
                      className="px-3.5 py-2 rounded-xl text-xs font-medium bg-amber-600 hover:bg-amber-500 text-white transition disabled:opacity-50"
                    >
                      Retain Existing Information
                    </button>
                    <button
                      disabled={resolvingId === c.id}
                      onClick={() => handleResolve(c.id, "mark_contextually_valid")}
                      className="px-3.5 py-2 rounded-xl text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white transition disabled:opacity-50"
                    >
                      Mark Both Contextually Valid
                    </button>
                  </div>
                </div>
              ) : (
                <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-200">
                  Resolution: <span className="font-mono font-semibold">{c.resolution}</span> —{" "}
                  {c.resolution_notes}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Audit Log Trail */}
      <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800/80 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <History className="w-4 h-4 text-cyan-400" /> Audit Trail
        </div>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {auditLogs.map((log) => (
            <div
              key={log.id}
              className="p-2.5 rounded-xl bg-slate-950/60 border border-slate-800/70 flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono text-[11px]">
                  {log.action}
                </span>
                <span className="text-slate-200">{log.details}</span>
              </div>
              <span className="text-slate-500 font-mono">
                {new Date(log.timestamp).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
