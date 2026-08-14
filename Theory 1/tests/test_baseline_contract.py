from __future__ import annotations

import importlib


def test_health_endpoint_is_runnable() -> None:
    from fastapi.testclient import TestClient

    main = importlib.import_module("agent-backend.main")
    response = TestClient(main.app).get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
