import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Archive,
  CheckCircle2,
  Database,
  FileText,
  Layers,
  PlusCircle,
  Share2,
  MessageSquare,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

const PIE_COLORS = {
  ACTIVE: "#10b981",
  SUPERSEDED: "#f59e0b",
  CONFLICTING: "#f43f5e",
};

export function DashboardPage({ onNavigate, onSelectMemory, refreshKey }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .getStats()
      .then((data) => {
        if (!cancelled) {
          setStats(data);
          setError(null);
        }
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
  }, [refreshKey]);

  if (loading && !stats) {
    return <div className="text-slate-400 text-sm">Loading Memora telemetry...</div>;
  }

  if (error) {
    return (
      <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
        Failed to load dashboard metrics: {error}
      </div>
    );
  }

  const cards = [
    { label: "Total Memories", value: stats.total_memories, icon: Database, accent: "text-indigo-400" },
    { label: "Active Memories", value: stats.active_memories, icon: CheckCircle2, accent: "text-emerald-400" },
    { label: "Historical (Superseded)", value: stats.historical_memories, icon: Archive, accent: "text-amber-400" },
    { label: "Unresolved Conflicts", value: stats.unresolved_conflicts, icon: AlertTriangle, accent: "text-rose-400" },
    { label: "Tracked Entities", value: stats.total_entities, icon: Layers, accent: "text-cyan-400" },
    { label: "Provenance Sources", value: stats.total_sources, icon: FileText, accent: "text-violet-400" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Memory Intelligence Overview</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            Live metrics computed directly from Memora's SQLite temporal store and NetworkX graph.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => onNavigate("ingest")}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white transition"
          >
            <PlusCircle className="w-3.5 h-3.5" /> Add Memory
          </button>
          <button
            onClick={() => onNavigate("graph")}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
          >
            <Share2 className="w-3.5 h-3.5" /> View Graph
          </button>
          <button
            onClick={() => onNavigate("chat")}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
          >
            <MessageSquare className="w-3.5 h-3.5" /> Ask Memora
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="p-4 rounded-2xl bg-slate-900/70 border border-slate-800/80 hover:border-slate-700 transition"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-slate-400 font-medium">{c.label}</span>
                <Icon className={`w-4 h-4 ${c.accent}`} />
              </div>
              <div className="text-2xl font-bold text-white font-mono">{c.value}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 p-5 rounded-2xl bg-slate-900/70 border border-slate-800/80">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-indigo-400" />
              <h3 className="text-sm font-semibold text-white">Memory Activity Timeline</h3>
            </div>
            <span className="text-xs text-slate-400 font-mono">By Status</span>
          </div>
          <div className="h-64">
            {stats.activity_timeline.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                No memory records yet. Ingest a memory to populate timeline.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.activity_timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date" stroke="#64748b" fontSize={12} />
                  <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "10px",
                      color: "#e2e8f0",
                    }}
                  />
                  <Bar dataKey="active" name="Active" stackId="a" fill="#10b981" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="superseded" name="Superseded" stackId="a" fill="#f59e0b" />
                  <Bar dataKey="conflicting" name="Conflicting" stackId="a" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800/80 flex flex-col">
          <h3 className="text-sm font-semibold text-white mb-4">Status Distribution</h3>
          <div className="h-52 flex-1">
            {stats.total_memories === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                No data
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.status_distribution.filter((d) => d.count > 0)}
                    dataKey="count"
                    nameKey="status"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={78}
                    paddingAngle={4}
                  >
                    {stats.status_distribution
                      .filter((d) => d.count > 0)
                      .map((entry) => (
                        <Cell key={entry.status} fill={PIE_COLORS[entry.status] || "#6366f1"} />
                      ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "10px",
                      color: "#e2e8f0",
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
          <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-800/80 text-xs">
            {stats.status_distribution.map((s) => (
              <div key={s.status} className="text-center">
                <div className="font-mono font-bold text-white">{s.count}</div>
                <div className="text-[10px] text-slate-400">{s.status}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Row: Conflict Alerts & Recent Updates */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800/80 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              <h3 className="text-sm font-semibold text-white">Conflict Alerts</h3>
            </div>
            <button
              onClick={() => onNavigate("conflicts")}
              className="text-xs text-indigo-400 hover:text-indigo-300 font-medium"
            >
              Open Conflict Center →
            </button>
          </div>
          {stats.active_conflicts.length === 0 ? (
            <div className="p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/20 text-xs text-emerald-300">
              All detected contradictions are resolved. Memory state is consistent.
            </div>
          ) : (
            <div className="space-y-3">
              {stats.active_conflicts.map((c) => (
                <div
                  key={c.id}
                  className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-white">
                      {c.entity} · <span className="font-mono text-rose-300">{c.attribute}</span>
                    </span>
                    <StatusBadge value={c.status} />
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    {c.memories.map((m) => (
                      <span
                        key={m.id}
                        className="px-2 py-1 rounded bg-slate-950/70 border border-slate-800 text-slate-200 font-mono"
                      >
                        #{m.id}: {m.value}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800/80 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Recent Memory Updates</h3>
            <button
              onClick={() => onNavigate("explorer")}
              className="text-xs text-indigo-400 hover:text-indigo-300 font-medium"
            >
              Explore All →
            </button>
          </div>
          <div className="space-y-2.5">
            {stats.recent_updates.map((m) => (
              <button
                key={m.id}
                onClick={() => onSelectMemory(m.id)}
                className="w-full text-left p-3 rounded-xl bg-slate-950/50 hover:bg-slate-900 border border-slate-800/80 hover:border-slate-700 transition flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-white truncate">
                    {m.entity} · <span className="text-indigo-300 font-mono">{m.attribute}</span> ={" "}
                    <span className="text-slate-100">{m.value}</span>
                  </div>
                  <div className="text-xs text-slate-400 mt-0.5 font-mono">
                    ctx: {m.context} · src #{m.source_id}
                  </div>
                </div>
                <StatusBadge value={m.status} />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
