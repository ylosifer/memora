import React, { useState } from "react";
import { Send, MessageSquare, AlertTriangle, FileText, Sparkles, Clock } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

const SAMPLE_QUESTIONS = [
  "What Python version does Server Alpha currently use?",
  "What version did Server Alpha use previously?",
  "Why was Python 3.10 replaced?",
  "What database does Server Alpha use?",
  "Which source established the current configuration?",
];

export function MemoryChatPage({ onSelectMemory }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Ask me about current facts, historical changes, contextual rules, provenance sources, or active conflicts.",
      intent: "ready",
      supporting_memories: [],
      historical_memories: [],
      conflict_warnings: [],
    },
  ]);
  const [loading, setLoading] = useState(false);

  const handleAsk = async (qText) => {
    const q = (qText ?? question).trim();
    if (!q || loading) return;
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setLoading(true);
    try {
      const res = await api.queryMemories({ question: q, include_historical: true });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          intent: res.query_intent,
          method: res.generation_method,
          supporting_memories: res.supporting_memories || [],
          historical_memories: res.historical_memories || [],
          conflict_warnings: res.conflict_warnings || [],
          has_sufficient_evidence: res.has_sufficient_evidence,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: `Query failed: ${err.message}`,
          supporting_memories: [],
          historical_memories: [],
          conflict_warnings: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4 max-w-5xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
          <MessageSquare className="w-6 h-6 text-indigo-400" /> Memory Chat
        </h2>
        <p className="text-sm text-slate-400 mt-0.5">
          Grounded question answering with temporal filtering, provenance citations, and conflict warnings.
        </p>
      </div>

      {/* Quick Prompt Chips */}
      <div className="flex flex-wrap gap-2">
        {SAMPLE_QUESTIONS.map((sq) => (
          <button
            key={sq}
            onClick={() => handleAsk(sq)}
            className="px-3 py-1.5 rounded-full text-xs bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 hover:border-indigo-500/40 transition"
          >
            {sq}
          </button>
        ))}
      </div>

      {/* Chat Thread */}
      <div className="rounded-2xl bg-slate-900/70 border border-slate-800/80 p-5 space-y-5 min-h-[440px] max-h-[62vh] overflow-y-auto">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line ${
                msg.role === "user"
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-950/80 border border-slate-800 text-slate-100"
              }`}
            >
              {msg.role === "assistant" && msg.intent && msg.intent !== "ready" && (
                <div className="flex items-center gap-2 mb-2 text-[11px] font-mono text-slate-400">
                  <Sparkles className="w-3 h-3 text-indigo-400" />
                  <span>intent: {msg.intent}</span>
                  {msg.method && <span>· {msg.method}</span>}
                </div>
              )}

              <div>{msg.text}</div>

              {msg.conflict_warnings?.length > 0 && (
                <div className="mt-3 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold text-rose-300">
                    <AlertTriangle className="w-3.5 h-3.5" /> Conflict Warning
                  </div>
                  {msg.conflict_warnings.map((w, i) => (
                    <div key={i}>{w}</div>
                  ))}
                </div>
              )}

              {/* Supporting Memories */}
              {msg.supporting_memories?.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-800 space-y-2">
                  <div className="text-[11px] font-mono uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                    <FileText className="w-3 h-3 text-emerald-400" /> Supporting Current / Active References
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {msg.supporting_memories.map((c) => (
                      <button
                        key={`cur-${c.memory_id}`}
                        onClick={() => onSelectMemory(c.memory_id)}
                        className="text-left p-2.5 rounded-xl bg-slate-900/90 hover:bg-slate-800 border border-slate-800 transition"
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="font-mono text-[11px] text-indigo-300">
                            Memory #{c.memory_id}
                          </span>
                          <StatusBadge value={c.status} />
                        </div>
                        <div className="text-xs font-semibold text-white">
                          {c.entity} · {c.attribute} = {c.value}
                        </div>
                        <div className="text-[11px] text-slate-400 mt-1 truncate">
                          Source #{c.source_id}: "{c.source_content}"
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Historical Memories */}
              {msg.historical_memories?.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-800 space-y-2">
                  <div className="text-[11px] font-mono uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                    <Clock className="w-3 h-3" /> Historical (Superseded) References
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {msg.historical_memories.map((c) => (
                      <button
                        key={`hist-${c.memory_id}`}
                        onClick={() => onSelectMemory(c.memory_id)}
                        className="text-left p-2.5 rounded-xl bg-amber-950/20 hover:bg-amber-950/35 border border-amber-500/25 transition"
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="font-mono text-[11px] text-amber-300">
                            Memory #{c.memory_id}
                          </span>
                          <StatusBadge value={c.status} />
                        </div>
                        <div className="text-xs font-semibold text-amber-100">
                          {c.entity} · {c.attribute} = {c.value}
                        </div>
                        <div className="text-[11px] text-slate-400 mt-1 truncate">
                          Source #{c.source_id}: "{c.source_content}"
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="text-xs text-slate-400 font-mono">Retrieving temporal memories...</div>
        )}
      </div>

      {/* Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleAsk();
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about current configurations, previous versions, contexts, or sources..."
          className="flex-1 px-4 py-3 rounded-xl bg-slate-900 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium flex items-center gap-2 transition"
        >
          <Send className="w-4 h-4" /> Ask
        </button>
      </form>
    </div>
  );
}
