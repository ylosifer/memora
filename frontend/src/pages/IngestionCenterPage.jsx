import React, { useState } from "react";
import { PlusCircle, Sparkles, Upload, CheckCircle2, Eye } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

const PRESET_EXAMPLES = [
  {
    label: "Upgrade Sequence",
    text: "I use Python 3.10 on Server B. Last week we upgraded Server B to Python 3.12.",
  },
  {
    label: "Context Coexistence",
    text: "I use Python at work. I use Java at college.",
  },
  {
    label: "Contradiction Trigger",
    text: "Server Alpha uses Oracle 19c.",
  },
];

export function IngestionCenterPage({ onMutated, onSelectMemory }) {
  const [content, setContent] = useState("");
  const [sourceType, setSourceType] = useState("user_input");
  const [contextOverride, setContextOverride] = useState("");
  const [preview, setPreview] = useState(null);
  const [ingestResult, setIngestResult] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [loadingIngest, setLoadingIngest] = useState(false);
  const [error, setError] = useState(null);

  const handlePreview = async () => {
    if (!content.trim()) return;
    setLoadingPreview(true);
    setError(null);
    setIngestResult(null);
    try {
      const res = await api.previewIngest({
        content,
        source_type: sourceType,
        context_override: contextOverride.trim() || undefined,
      });
      setPreview(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleIngest = async () => {
    if (!content.trim()) return;
    setLoadingIngest(true);
    setError(null);
    try {
      const res = await api.ingestMemory({
        content,
        source_type: sourceType,
        context_override: contextOverride.trim() || undefined,
      });
      setIngestResult(res);
      setPreview(null);
      setContent("");
      onMutated();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingIngest(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoadingIngest(true);
    setError(null);
    setPreview(null);
    try {
      const res = await api.ingestFile(file, contextOverride.trim());
      setIngestResult(res);
      onMutated();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingIngest(false);
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
          <PlusCircle className="w-6 h-6 text-indigo-400" /> Ingestion Center
        </h2>
        <p className="text-sm text-slate-400 mt-0.5">
          Extract structured facts from natural language or uploaded text documents, preview conflict
          classifications, and persist with provenance.
        </p>
      </div>

      {/* Presets */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-slate-400">Load example:</span>
        {PRESET_EXAMPLES.map((p) => (
          <button
            key={p.label}
            onClick={() => {
              setContent(p.text);
              setPreview(null);
              setIngestResult(null);
            }}
            className="px-3 py-1.5 rounded-lg text-xs bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 transition"
          >
            {p.label}
          </button>
        ))}
      </div>

      {/* Input Card */}
      <div className="p-5 rounded-2xl bg-slate-900/75 border border-slate-800/80 space-y-4">
        <textarea
          rows={4}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Enter natural-language facts (e.g., 'Server Beta runs Python 3.11. Last week we upgraded Server Beta to Python 3.12.')"
          className="w-full p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Source Type</label>
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-200"
            >
              <option value="user_input">user_input</option>
              <option value="manual_entry">manual_entry</option>
              <option value="imported_data">imported_data</option>
              <option value="uploaded_document">uploaded_document</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Context Override (Optional)</label>
            <input
              type="text"
              value={contextOverride}
              onChange={(e) => setContextOverride(e.target.value)}
              placeholder="e.g., production, work, college"
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-white placeholder-slate-500"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Upload Text / Markdown File</label>
            <label className="flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-slate-950 hover:bg-slate-800 border border-dashed border-slate-700 text-xs text-slate-300 cursor-pointer transition">
              <Upload className="w-3.5 h-3.5 text-cyan-400" />
              <span>Choose .txt / .md file</span>
              <input type="file" accept=".txt,.md,.log" onChange={handleFileUpload} className="hidden" />
            </label>
          </div>
        </div>

        <div className="flex flex-wrap gap-3 pt-1">
          <button
            onClick={handlePreview}
            disabled={loadingPreview || !content.trim()}
            className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-100 text-xs font-medium border border-slate-700 transition"
          >
            <Eye className="w-4 h-4 text-cyan-400" />
            {loadingPreview ? "Analyzing..." : "Preview Extraction & Conflicts"}
          </button>
          <button
            onClick={handleIngest}
            disabled={loadingIngest || !content.trim()}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-medium transition"
          >
            <Sparkles className="w-4 h-4" />
            {loadingIngest ? "Ingesting..." : "Add Memory"}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {/* Extraction & Conflict Preview */}
      {preview && (
        <div className="p-5 rounded-2xl bg-slate-900/75 border border-cyan-500/30 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">
              Extraction & Conflict Analysis Preview
            </h3>
            <span className="text-xs font-mono text-cyan-300">
              {preview.extraction_method} · {preview.extracted_facts.length} fact(s)
            </span>
          </div>

          {preview.analysis.length === 0 ? (
            <p className="text-xs text-slate-400">No structured facts detected in the text.</p>
          ) : (
            <div className="space-y-2.5">
              {preview.analysis.map((item, idx) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl bg-slate-950/75 border border-slate-800 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-sm font-semibold text-white">
                      {item.extracted_fact.entity} ·{" "}
                      <span className="font-mono text-indigo-300">
                        {item.extracted_fact.attribute}
                      </span>{" "}
                      = {item.extracted_fact.value}
                    </div>
                    <StatusBadge value={item.outcome} />
                  </div>
                  <div className="text-xs text-slate-400 flex flex-wrap gap-3 font-mono">
                    <span>ctx: {item.extracted_fact.context}</span>
                    <span>conf: {Math.round(item.extracted_fact.confidence * 100)}%</span>
                    {item.extracted_fact.temporal_hint && (
                      <span>temporal: {item.extracted_fact.temporal_hint}</span>
                    )}
                  </div>
                  <div className="text-xs text-slate-300">{item.reason}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Confirmation of Stored Memories */}
      {ingestResult && (
        <div className="p-5 rounded-2xl bg-emerald-950/20 border border-emerald-500/30 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-300 font-semibold text-sm">
              <CheckCircle2 className="w-4 h-4" />
              Ingestion Committed (Source #{ingestResult.source.id})
            </div>
            <span className="text-xs font-mono text-slate-400">
              {ingestResult.stored_memories.length} stored · {ingestResult.superseded_memory_ids.length}{" "}
              superseded · {ingestResult.created_conflict_ids.length} conflict(s)
            </span>
          </div>

          <div className="space-y-2">
            {ingestResult.results.map((r, idx) => (
              <div
                key={idx}
                className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <div>
                  <span className="font-semibold text-white">
                    {r.extracted_fact.entity} · {r.extracted_fact.attribute} ={" "}
                    {r.extracted_fact.value}
                  </span>
                  <div className="text-slate-400 mt-0.5">{r.reason}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={r.outcome} />
                  {r.stored_memory_id && (
                    <button
                      onClick={() => onSelectMemory(r.stored_memory_id)}
                      className="text-indigo-400 hover:text-indigo-300 font-mono"
                    >
                      #{r.stored_memory_id}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
