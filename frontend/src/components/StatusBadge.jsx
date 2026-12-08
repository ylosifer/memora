import React from "react";

const STATUS_STYLES = {
  ACTIVE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  SUPERSEDED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  CONFLICTING: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  UNRESOLVED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  RESOLVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  UPDATE: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  COEXIST: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  DUPLICATE: "bg-slate-500/20 text-slate-300 border-slate-500/30",
  CONFLICT: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  REJECT: "bg-orange-500/15 text-orange-300 border-orange-500/30",
};

export function StatusBadge({ value }) {
  const key = String(value || "").toUpperCase();
  const cls = STATUS_STYLES[key] || "bg-slate-700/40 text-slate-300 border-slate-600/40";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-mono font-medium border ${cls}`}
    >
      {key}
    </span>
  );
}
