"""Comprehensive Memora Evaluation & Integration Test Suite across all 10 categories."""

import io


# 1. Fact extraction accuracy
def test_01_fact_extraction_multi_sentence(client):
    resp = client.post(
        "/api/memories/ingest",
        json={
            "content": "I use Python 3.10 on Server A. Last week we upgraded Server A to Python 3.12.",
            "source_type": "user_input",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    facts = data["extracted_facts"]
    assert len(facts) == 2

    assert facts[0]["entity"] == "Server A"
    assert facts[0]["attribute"] == "python_version"
    assert facts[0]["value"] == "3.10"
    assert facts[0]["context"] == "server_configuration"

    assert facts[1]["entity"] == "Server A"
    assert facts[1]["attribute"] == "python_version"
    assert facts[1]["value"] == "3.12"
    assert facts[1]["is_update_cue"] is True


# 2. Duplicate detection
def test_02_duplicate_detection(client):
    r1 = client.post("/api/memories/ingest", json={"content": "I use Python 3.12 on Server A."})
    assert r1.status_code == 200
    assert len(r1.json()["stored_memories"]) == 1

    r2 = client.post("/api/memories/ingest", json={"content": "I use Python 3.12 on Server A."})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["results"][0]["outcome"] == "DUPLICATE"
    assert len(d2["stored_memories"]) == 0


# 3. Update detection & temporal preservation
def test_03_update_detection_and_superseded_history(client):
    r1 = client.post("/api/memories/ingest", json={"content": "I use Python 3.10 on Server A."})
    assert r1.status_code == 200
    old_id = r1.json()["stored_memories"][0]["id"]

    r2 = client.post("/api/memories/ingest", json={"content": "Server A was upgraded to Python 3.12."})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["results"][0]["outcome"] == "UPDATE"
    assert old_id in d2["superseded_memory_ids"]

    old_mem = client.get(f"/api/memories/{old_id}").json()
    assert old_mem["status"] == "SUPERSEDED"
    assert old_mem["valid_until"] is not None

    new_id = d2["stored_memories"][0]["id"]
    new_mem = client.get(f"/api/memories/{new_id}").json()
    assert new_mem["status"] == "ACTIVE"
    assert any(rel["relationship_type"] == "SUPERSEDES" for rel in new_mem["outgoing_relationships"])


# 4. Context-aware coexistence
def test_04_context_aware_coexistence(client):
    r1 = client.post("/api/memories/ingest", json={"content": "I use Python at work."})
    r2 = client.post("/api/memories/ingest", json={"content": "I use Java at college."})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["results"][0]["outcome"] == "COEXIST"

    active = client.get("/api/memories?status=ACTIVE").json()["items"]
    assert len(active) == 2
    contexts = {m["context"]: m["value"] for m in active}
    assert contexts["work"] == "Python"
    assert contexts["college"] == "Java"


# 5. Contradiction detection & rejection
def test_05_contradiction_and_reject_detection(client):
    r1 = client.post("/api/memories/ingest", json={"content": "Server A uses Python 3.12."})
    r2 = client.post("/api/memories/ingest", json={"content": "Server A uses Java 21."})
    assert r1.status_code == 200
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["results"][0]["outcome"] == "CONFLICT"
    assert len(d2["created_conflict_ids"]) == 1

    conflicts = client.get("/api/conflicts").json()
    assert len(conflicts) == 1
    assert conflicts[0]["status"] == "UNRESOLVED"
    assert len(conflicts[0]["memories"]) == 2

    # Low-confidence speculative rumor should be REJECTED
    r3 = client.post(
        "/api/memories/ingest",
        json={"content": "Unverified rumor: Server A uses Ruby 3.3.", "confidence_override": 0.2},
    )
    assert r3.status_code == 200
    assert r3.json()["results"][0]["outcome"] == "REJECT"
    assert len(r3.json()["stored_memories"]) == 0


# 6. Temporal retrieval (current state, never superseded as current)
def test_06_temporal_current_retrieval(client):
    client.post("/api/memories/ingest", json={"content": "Server A runs Python 3.10."})
    client.post("/api/memories/ingest", json={"content": "Server A was upgraded to Python 3.12."})

    qa = client.post(
        "/api/memories/query",
        json={"question": "What Python version does Server A currently use?"},
    )
    assert qa.status_code == 200
    body = qa.json()
    assert body["has_sufficient_evidence"] is True
    assert "3.12" in body["answer"]
    # Superseded memory must NOT appear in supporting_memories (current bucket)
    assert all(m["status"] != "SUPERSEDED" for m in body["supporting_memories"])
    assert any(m["value"] == "3.12" for m in body["supporting_memories"])


# 7. Historical retrieval
def test_07_historical_retrieval(client):
    client.post("/api/memories/ingest", json={"content": "Server A runs Python 3.10."})
    client.post("/api/memories/ingest", json={"content": "Server A was upgraded to Python 3.12."})

    qa_prev = client.post(
        "/api/memories/query",
        json={"question": "What version did Server A use previously?"},
    )
    assert qa_prev.status_code == 200
    body = qa_prev.json()
    assert body["query_intent"] == "historical"
    assert "3.10" in body["answer"]
    assert any(m["value"] == "3.10" and m["status"] == "SUPERSEDED" for m in body["historical_memories"])

    hist = client.get("/api/memories/history/Server A").json()
    assert len(hist["active_memories"]) == 1
    assert len(hist["historical_memories"]) == 1
    assert hist["historical_memories"][0]["value"] == "3.10"


# 8. Provenance correctness
def test_08_provenance_correctness(client):
    r1 = client.post(
        "/api/memories/ingest",
        json={
            "content": "Server Alpha uses PostgreSQL 16.",
            "source_type": "manual_entry",
            "source_label": "infra_runbook",
        },
    )
    assert r1.status_code == 200
    mem = r1.json()["stored_memories"][0]
    assert mem["source"]["source_type"] == "manual_entry"
    assert mem["source"]["original_content"] == "Server Alpha uses PostgreSQL 16."

    qa = client.post(
        "/api/memories/query",
        json={"question": "Which source established the current configuration for Server Alpha?"},
    )
    assert qa.status_code == 200
    assert qa.json()["supporting_memories"][0]["source_type"] == "manual_entry"


# 9. Manual conflict resolution & audit logging
def test_09_manual_conflict_resolution(client):
    client.post("/api/memories/ingest", json={"content": "Server Alpha uses PostgreSQL 16."})
    r2 = client.post("/api/memories/ingest", json={"content": "Server Alpha uses MySQL 8.0."})
    conflict_id = r2.json()["created_conflict_ids"][0]

    # Retain existing (PostgreSQL 16)
    res = client.post(
        f"/api/conflicts/{conflict_id}/resolve",
        json={"action": "retain_existing", "notes": "Verified against production cluster manifest."},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["conflict"]["status"] == "RESOLVED"
    statuses = {m["value"]: m["status"] for m in data["updated_memories"]}
    assert statuses["PostgreSQL 16"] == "ACTIVE"
    assert statuses["MySQL 8.0"] == "SUPERSEDED"

    # Verify audit log recorded both conflict detection and resolution
    audits = client.get("/api/audit").json()
    actions = [a["action"] for a in audits]
    assert "CONFLICT_DETECTED" in actions
    assert "CONFLICT_RESOLVED" in actions


# 10. Knowledge graph consistency & full demo scenario
def test_10_knowledge_graph_and_demo_scenario(client):
    seed = client.post("/api/demo/seed?reset=true")
    assert seed.status_code == 200
    assert seed.json()["seeded"] is True

    graph = client.get("/api/memories/graph").json()
    assert graph["stats"]["memories"] >= 6
    assert graph["stats"]["entities"] >= 2
    assert graph["stats"]["conflicts"] == 1

    edge_labels = {e["label"] for e in graph["edges"]}
    assert "SUPERSEDES" in edge_labels
    assert "CONFLICTS_WITH" in edge_labels
    assert "PROVENANCE" in edge_labels
    assert "IN_CONTEXT" in edge_labels

    stats = client.get("/api/memories/stats").json()
    assert stats["total_memories"] >= 6
    assert stats["historical_memories"] >= 1
    assert stats["unresolved_conflicts"] == 1


# Additional: insufficient evidence & file upload
def test_11_insufficient_evidence_and_file_upload(client):
    qa = client.post(
        "/api/memories/query",
        json={"question": "What quantum processor does Mars Rover Alpha use?"},
    )
    assert qa.status_code == 200
    assert qa.json()["has_sufficient_evidence"] is False
    assert "Insufficient evidence" in qa.json()["answer"]

    file_content = io.BytesIO(b"Server Beta runs Python 3.12.\nServer Beta is deployed in staging.")
    up = client.post(
        "/api/memories/ingest/file",
        files={"file": ("infra.txt", file_content, "text/plain")},
    )
    assert up.status_code == 200
    assert len(up.json()["stored_memories"]) == 2
