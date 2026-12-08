import React from "react";
import {
  LayoutDashboard,
  Database,
  Share2,
  MessageSquare,
  AlertTriangle,
  PlusCircle,
  BrainCircuit,
  RotateCcw,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "explorer", label: "Memory Explorer", icon: Database },
  { id: "graph", label: "Knowledge Graph", icon: Share2 },
  { id: "chat", label: "Memory Chat", icon: MessageSquare },
  { id: "conflicts", label: "Conflict Center", icon: AlertTriangle },
  { id: "ingest", label: "Ingestion Center", icon: PlusCircle },
];

export function Layout({
  activePage,
  onNavigate,
  health,
  unresolvedCount,
  onResetDemo,
  seeding,
  children,
}) {
  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Sidebar */}
      <aside className="lg:w-64 shrink-0 bg-[#090e1a]/95 border-b lg:border-b-0 lg:border-r border-slate-800/80 flex flex-col">
        <div className="px-5 py-5 border-b border-slate-800/80 flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <BrainCircuit className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-white">MEMORA</h1>
            <p className="text-[11px] text-slate-400">Temporal Memory Engine</p>
          </div>
        </div>

        <nav className="flex-1 p-3 flex lg:flex-col gap-1 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={`flex items-center justify-between gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-medium transition whitespace-nowrap ${
                  active
                    ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 shadow-sm"
                    : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="w-4 h-4 shrink-0" />
                  {item.label}
                </span>
                {item.id === "conflicts" && unresolvedCount > 0 && (
                  <span className="px-1.5 py-0.5 text-[10px] font-mono rounded-full bg-rose-500/20 text-rose-300 border border-rose-500/30">
                    {unresolvedCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800/80 space-y-3 hidden lg:block">
          <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-1.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Engine</span>
              <span
                className={`flex items-center gap-1.5 font-mono ${
                  health?.status === "healthy" ? "text-emerald-400" : "text-amber-400"
                }`}
              >
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                {health?.status || "checking"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Extractor</span>
              <span className="font-mono text-slate-300">
                {health?.llm_mode === "gemini" ? "Gemini" : "Deterministic"}
              </span>
            </div>
          </div>

          <button
            onClick={onResetDemo}
            disabled={seeding}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-medium bg-slate-800/80 hover:bg-slate-800 text-slate-300 border border-slate-700/70 transition disabled:opacity-50"
          >
            <RotateCcw className={`w-3.5 h-3.5 ${seeding ? "animate-spin" : ""}`} />
            {seeding ? "Seeding Demo..." : "Reset Demo Scenario"}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 flex flex-col">
        <header className="px-6 py-4 border-b border-slate-800/70 bg-[#080c17]/70 backdrop-blur-md flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs text-slate-400">
              "An AI memory that evolves, remembers context, resolves contradictions, and knows what is true now."
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => onNavigate("ingest")}
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white transition"
            >
              + Ingest Memory
            </button>
          </div>
        </header>

        <div className="flex-1 p-6 max-w-[1440px] w-full mx-auto">{children}</div>
      </main>
    </div>
  );
}
