"""健康检查测试"""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["neo4j_connected"] is True
    assert data["graph_scope"] == "low_back_core"
    assert data["graph_version"] == "v0.2"
    assert "graph_versions" in data
    assert "v0.2" in data["graph_versions"] and "v0.3" in data["graph_versions"] and "v0.4" in data["graph_versions"]
    assert data["node_count"] == 1844
    assert data["edge_count"] == 1879
