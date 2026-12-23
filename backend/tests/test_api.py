"""Integration tests for Phase 1 FastAPI endpoints and SQLite database layer."""

from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.api.routes import health as health_route
from app.core.settings import settings
from app.database.connection import check_db_connection


def test_health_endpoint_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] == settings.APP_NAME
    assert body["version"] == settings.APP_VERSION
    assert body["database"] == "connected"


def test_health_endpoint_degraded_when_db_down(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(health_route, "check_db_connection", lambda: False)
    response = client.get("/api/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "disconnected"


def test_database_connectivity_and_schema(test_engine, db_session: Session) -> None:
    assert check_db_connection() is True
    result = db_session.execute(text("SELECT 1")).scalar_one()
    assert result == 1

    inspector = inspect(test_engine)
    assert "research_projects" in inspector.get_table_names()

    column_names = {col["name"] for col in inspector.get_columns("research_projects")}
    expected = {
        "id",
        "title",
        "research_question",
        "description",
        "status",
        "created_at",
        "updated_at",
    }
    assert expected.issubset(column_names)


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["app_name"] == settings.APP_NAME
    assert data["health"] == "/api/health"
    assert data["docs"] == "/docs"


def test_list_research_initially_empty(client: TestClient) -> None:
    response = client.get("/api/research")
    assert response.status_code == 200
    assert response.json() == []


def test_create_and_retrieve_research_project(client: TestClient) -> None:
    payload = {
        "title": "  Graph Neural Networks for Catalyst Discovery  ",
        "research_question": "  How accurately can equivariant GNNs predict adsorption energy?  ",
        "description": "  Evaluate baseline and equivariant architectures across open catalysis benchmarks.  ",
    }
    create_response = client.post("/api/research", json=payload)
    assert create_response.status_code == 201
    created = create_response.json()

    assert isinstance(created["id"], int)
    assert created["title"] == payload["title"].strip()
    assert created["research_question"] == payload["research_question"].strip()
    assert created["description"] == payload["description"].strip()
    assert created["status"] == "active"
    assert created["created_at"]
    assert created["updated_at"]

    # Retrieve single record by ID
    detail_response = client.get(f"/api/research/{created['id']}")
    assert detail_response.status_code == 200
    assert detail_response.json() == created

    # Verify list returns the created record
    list_response = client.get("/api/research")
    assert list_response.status_code == 200
    items = list_response.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]


def test_list_research_returns_newest_first(client: TestClient) -> None:
    first = client.post(
        "/api/research",
        json={
            "title": "First Project Title",
            "research_question": "Does variable A correlate with outcome B?",
            "description": "Initial baseline exploratory research project record.",
        },
    ).json()
    second = client.post(
        "/api/research",
        json={
            "title": "Second Project Title",
            "research_question": "Does intervention C improve metric D significantly?",
            "description": "Follow-up experimental research project record.",
        },
    ).json()

    response = client.get("/api/research")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert ids == [second["id"], first["id"]]


def test_get_nonexistent_research_returns_404(client: TestClient) -> None:
    response = client.get("/api/research/99999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_create_research_validation_errors(client: TestClient) -> None:
    # Missing required fields
    assert client.post("/api/research", json={}).status_code == 422

    # Whitespace-only values
    whitespace_payload = {
        "title": "     ",
        "research_question": "            ",
        "description": "            ",
    }
    assert client.post("/api/research", json=whitespace_payload).status_code == 422

    # Too short values
    short_payload = {
        "title": "AI",
        "research_question": "Why?",
        "description": "Short",
    }
    assert client.post("/api/research", json=short_payload).status_code == 422


def test_get_research_invalid_id_returns_422(client: TestClient) -> None:
    assert client.get("/api/research/0").status_code == 422
    assert client.get("/api/research/-5").status_code == 422
    assert client.get("/api/research/not-a-number").status_code == 422
