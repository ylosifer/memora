const API_BASE = import.meta.env.VITE_API_BASE || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || err.message || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getHealth: () => request("/health"),
  getStats: () => request("/memories/stats"),
  listMemories: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "" && v !== "ALL" && v !== "all") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/memories${suffix}`);
  },
  getMemoryDetail: (id) => request(`/memories/${id}`),
  getEntityHistory: (entity) => request(`/memories/history/${encodeURIComponent(entity)}`),
  getGraph: () => request("/memories/graph"),
  previewIngest: (payload) =>
    request("/memories/ingest/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  ingestMemory: (payload) =>
    request("/memories/ingest", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  ingestFile: (file, contextOverride = "") => {
    const formData = new FormData();
    formData.append("file", file);
    if (contextOverride) {
      formData.append("context_override", contextOverride);
    }
    return request("/memories/ingest/file", {
      method: "POST",
      body: formData,
    });
  },
  queryMemories: (payload) =>
    request("/memories/query", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listConflicts: (status = "UNRESOLVED") => request(`/conflicts?status=${encodeURIComponent(status)}`),
  resolveConflict: (id, payload) =>
    request(`/conflicts/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAuditLogs: (limit = 50) => request(`/audit?limit=${limit}`),
  seedDemo: (reset = false) => request(`/demo/seed?reset=${reset}`, { method: "POST" }),
  resetDemo: () => request("/demo/reset", { method: "POST" }),
};
