import React, { useCallback, useEffect, useState } from "react";
import { Layout } from "./components/Layout";
import { MemoryDetailDrawer } from "./components/MemoryDetailDrawer";
import { DashboardPage } from "./pages/DashboardPage";
import { MemoryExplorerPage } from "./pages/MemoryExplorerPage";
import { KnowledgeGraphPage } from "./pages/KnowledgeGraphPage";
import { MemoryChatPage } from "./pages/MemoryChatPage";
import { ConflictCenterPage } from "./pages/ConflictCenterPage";
import { IngestionCenterPage } from "./pages/IngestionCenterPage";
import { api } from "./services/api";

export default function App() {
  const [activePage, setActivePage] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [unresolvedCount, setUnresolvedCount] = useState(0);
  const [selectedMemoryId, setSelectedMemoryId] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [seeding, setSeeding] = useState(false);

  const refreshGlobalState = useCallback(async () => {
    try {
      const [h, conflicts] = await Promise.all([
        api.getHealth(),
        api.listConflicts("UNRESOLVED"),
      ]);
      setHealth(h);
      setUnresolvedCount(conflicts.length);
    } catch {
      setHealth({ status: "offline" });
    }
  }, []);

  useEffect(() => {
    refreshGlobalState();
  }, [refreshGlobalState, refreshKey]);

  const handleMutated = () => {
    setRefreshKey((k) => k + 1);
  };

  const handleResetDemo = async () => {
    setSeeding(true);
    try {
      await api.seedDemo(true);
      handleMutated();
    } finally {
      setSeeding(false);
    }
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      health={health}
      unresolvedCount={unresolvedCount}
      onResetDemo={handleResetDemo}
      seeding={seeding}
    >
      {activePage === "dashboard" && (
        <DashboardPage
          onNavigate={setActivePage}
          onSelectMemory={setSelectedMemoryId}
          refreshKey={refreshKey}
        />
      )}
      {activePage === "explorer" && (
        <MemoryExplorerPage
          onSelectMemory={setSelectedMemoryId}
          refreshKey={refreshKey}
        />
      )}
      {activePage === "graph" && (
        <KnowledgeGraphPage
          onSelectMemory={setSelectedMemoryId}
          refreshKey={refreshKey}
        />
      )}
      {activePage === "chat" && (
        <MemoryChatPage onSelectMemory={setSelectedMemoryId} />
      )}
      {activePage === "conflicts" && (
        <ConflictCenterPage
          onMutated={handleMutated}
          onSelectMemory={setSelectedMemoryId}
          refreshKey={refreshKey}
        />
      )}
      {activePage === "ingest" && (
        <IngestionCenterPage
          onMutated={handleMutated}
          onSelectMemory={setSelectedMemoryId}
        />
      )}

      <MemoryDetailDrawer
        memoryId={selectedMemoryId}
        onClose={() => setSelectedMemoryId(null)}
      />
    </Layout>
  );
}
