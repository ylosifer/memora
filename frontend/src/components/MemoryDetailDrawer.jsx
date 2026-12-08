import React, { useEffect, useState } from "react";
import { X, Clock, FileText, GitCommit, AlertTriangle, Database } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "./StatusBadge";

export function MemoryDetailDrawer({ memoryId, onClose }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!memoryId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .getMemoryDetail(memoryId)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [memoryId]);

  if (!memoryId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-lg bg-[#0b1120] border-l border-slate-800 h-full overflow-y-auto p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-4 mb-5">
          <div>
            <p className="text-xs font-mono text-indigo-400 uppercase tracking-wider">
              Memory Record #{memoryId}
            </p>
            <h3 className="text-lg font-semibold text-white mt-0.5">
              {detail ? `${detail.entity} · ${detail.attribute}` : "Inspecting Memory"}
            </h3>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {loading && <p className="text-sm text-slate-400">Loading memory metadata...</p>}
        {error && (
          <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
            {error}
          </div>
        )}

        {detail && !loading && (
          <div className="space-y-5">
            <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">Value</span>
                <StatusBadge value={detail.status} />
              </div>
              <div className="text-xl font-semibold text-white">{detail.value}</div>
              <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-800/80 text-xs">
                <div>
                  <span className="text-slate-400 block">Entity</span>
                  <span className="text-slate-200 font-medium">{detail.entity}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Attribute</span>
                  <span className="text-slate-200 font-mono">{detail.attribute}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Context</span>
                  <span className="text-indigo-300 font-mono">{detail.context}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Confidence</span>
                  <span className="text-slate-200 font-mono">
                    {Math.round(detail.confidence * 100)}%
                  </span>
                </div>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Clock className="w-3.5 h-3.5 text-sky-400" />
                Temporal Validity Window
              </div>
              <div className="text-xs space-y-1.5 font-mono text-slate-300">
                <div>
                  <span className="text-slate-500">Created: </span>
                  {new Date(detail.created_at).toLocaleString()}
                </div>
                <div>
                  <span className="text-slate-500">Valid From: </span>
                  {new Date(detail.valid_from).toLocaleString()}
                </div>
                <div>
                  <span className="text-slate-500">Valid Until: </span>
                  {detail.valid_until ? new Date(detail.valid_until).toLocaleString() : "Present (Active)"}
                </div>
              </div>
            </div>

            {detail.source && (
              <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <FileText className="w-3.5 h-3.5 text-indigo-400" />
                    Provenance (Source #{detail.source.id})
                  </div>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    {detail.source.source_type}
                  </span>
                </div>
                <p className="text-sm text-slate-200 bg-slate-950/70 p-3 rounded-lg border border-slate-800/80">
                  "{detail.source.original_content}"
                </p>
                {detail.source.source_label && (
                  <p className="text-xs text-slate-400 font-mono">
                    Label: {detail.source.source_label}
                  </p>
                )}
              </div>
            )}

            {detail.conflict_id && (
              <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2.5 text-xs text-rose-200">
                <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
                Linked to Conflict #{detail.conflict_id}. Inspect or resolve it in the Conflict Center.
              </div>
            )}

            {(detail.outgoing_relationships?.length > 0 ||
              detail.incoming_relationships?.length > 0) && (
              <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <GitCommit className="w-3.5 h-3.5 text-amber-400" />
                  Graph Relationships
                </div>
                <div className="space-y-1.5 text-xs">
                  {detail.outgoing_relationships.map((r) => (
                    <div
                      key={`out-${r.id}`}
                      className="flex items-center justify-between p-2 rounded bg-slate-950/60 border border-slate-800/70 font-mono"
                    >
                      <span className="text-amber-300">{r.relationship_type}</span>
                      <span className="text-slate-300">→ Memory #{r.target_memory_id}</span>
                    </div>
                  ))}
                  {detail.incoming_relationships.map((r) => (
                    <div
                      key={`in-${r.id}`}
                      className="flex items-center justify-between p-2 rounded bg-slate-950/60 border border-slate-800/70 font-mono"
                    >
                      <span className="text-slate-300">Memory #{r.source_memory_id} →</span>
                      <span className="text-sky-300">{r.relationship_type}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
