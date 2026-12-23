"""Phase 5 end-to-end integration and security hardening test suite."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import httpx
import pytest

from app.api.routes import literature as literature_route
from app.core.settings import Settings, settings
from app.services.dataset_service import DatasetValidationError, save_uploaded_csv
from app.services.literature_service import LiteratureService
from app.services.llm_service import LLMService
from app.workflow.graph import execute_research_workflow
from app.workflow.state import AgentStatus


def _mock_lit_client() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "api.openalex.org" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "https://openalex.org/W-sleep-1",
                            "title": "Physical Activity and Sleep Quality Among University Students",
                            "authorships": [{"author": {"display_name": "J. Doe"}}],
                            "publication_year": 2024,
                            "doi": "https://doi.org/10.1234/sleep.activity",
                            "abstract_inverted_index": {
                                "Regular": [0], "moderate": [1], "physical": [2], "activity": [3],
                                "is": [4], "positively": [5], "associated": [6], "with": [7],
                                "sleep": [8], "quality": [9], "in": [10], "students.": [11],
                            },
                            "cited_by_count": 28,
                        }
                    ]
                },
            )
        if "api.crossref.org" in url:
            return httpx.Response(200, json={"message": {"items": []}})
        return httpx.Response(200, json={"data": []})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_security_headers_and_no_secret_leak(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_key = "gsk_DO_NOT_LEAK_THIS_SECRET_98765"
    monkeypatch.setattr(settings, "GROQ_API_KEY", secret_key)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert health.headers.get("cache-control") == "no-store"

    status_resp = client.get("/api/settings/status")
    assert status_resp.status_code == 200
    assert secret_key not in status_resp.text
    assert status_resp.json()["llm_provider_status"]["configured"] is True


def test_upload_security_rejects_binary_and_oversize_and_traversal(tmp_path: Path) -> None:
    up_dir = str(tmp_path / "uploads")

    # Reject binary null bytes disguised as CSV
    with pytest.raises(DatasetValidationError, match="binary"):
        save_uploaded_csv(
            research_id=1,
            original_filename="payload.csv",
            content_bytes=b"col1,col2\n\x00\x01\x02,bad",
            upload_dir=up_dir,
        )

    # Reject oversized CSV beyond configured limit
    big_bytes = b"a,b\n" + (b"1,2\n" * 400_000)  # ~1.6 MB
    with pytest.raises(DatasetValidationError, match="maximum allowed size"):
        save_uploaded_csv(
            research_id=1,
            original_filename="huge.csv",
            content_bytes=big_bytes,
            max_size_mb=1,
            upload_dir=up_dir,
        )

    # Path traversal sanitized strictly inside upload directory
    saved = save_uploaded_csv(
        research_id=1,
        original_filename="..\\..\\windows\\system32\\evil.csv",
        content_bytes=b"a,b\n1,2\n3,4\n",
        upload_dir=up_dir,
    )
    resolved = Path(saved["file_path"]).resolve()
    assert resolved.is_relative_to(Path(up_dir).resolve())
    assert ".." not in saved["stored_filename"]


def test_sql_injection_strings_stored_safely(client: TestClient) -> None:
    payload = {
        "title": "Study'; DROP TABLE research_projects; --",
        "research_question": "Does ' OR 1=1 -- affect parameterized SQLAlchemy storage?",
        "description": "Verify untrusted input text is stored verbatim without executing SQL.",
    }
    created = client.post("/api/research", json=payload)
    assert created.status_code == 201
    rid = created.json()["id"]
    fetched = client.get(f"/api/research/{rid}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == payload["title"]
    assert len(client.get("/api/research").json()) >= 1


def test_failed_agent_node_terminates_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.workflow.graph as wf_graph

    def crashing_data_agent(_state, _llm=None):
        raise RuntimeError("Simulated unexpected Data Agent crash")

    monkeypatch.setattr(wf_graph, "run_data_agent", crashing_data_agent)
    offline_llm = LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))
    final_state = execute_research_workflow(
        research_id=99,
        research_title="Crash Resilience Test",
        research_question="Does the workflow terminate safely when one node throws?",
        research_description="Verify _wrap_node captures exceptions and prevents hangs.",
        llm_service=offline_llm,
        max_revisions=1,
    )
    assert final_state["agent_status"]["data_agent"] == AgentStatus.FAILED.value
    assert final_state["agent_status"]["report_agent"] == AgentStatus.COMPLETED.value
    assert any("Simulated unexpected Data Agent crash" in err for err in final_state["errors"])


def test_full_e2e_physical_activity_and_sleep_quality(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Complete E2E verification for the required Phase 5 demonstration question."""
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(
        literature_route,
        "get_literature_service",
        lambda: LiteratureService(http_client=_mock_lit_client()),
    )

    # 1. Create project
    proj = client.post(
        "/api/research",
        json={
            "title": "Physical Activity and Sleep Quality Study",
            "research_question": "Is there a relationship between physical activity and sleep quality among college students?",
            "description": "Evaluate literature, clean student survey CSV, run descriptive/correlation/OLS analysis, critique, and report.",
        },
    ).json()
    rid = proj["id"]

    # 2. Retrieve literature (mocked OpenAlex response)
    lit = client.post(f"/api/research/{rid}/literature/search", json={})
    assert lit.status_code == 200
    assert lit.json()["stored_count"] == 1

    # 3. Upload realistic synthetic college student dataset (with 1 missing value & 1 duplicate)
    csv_data = (
        "student_id,weekly_activity_minutes,sleep_quality_score\n"
        "1,30,4.2\n"
        "2,60,4.8\n"
        "3,90,5.5\n"
        "4,120,6.1\n"
        "5,150,6.6\n"
        "5,150,6.6\n"
        "6,180,7.2\n"
        "7,210,\n"
        "8,240,8.1\n"
        "9,270,8.6\n"
        "10,300,9.0\n"
        "11,330,9.3\n"
    ).encode("utf-8")
    up = client.post(
        f"/api/research/{rid}/datasets/upload",
        files={"file": ("college_sleep_activity.csv", csv_data, "text/csv")},
    )
    assert up.status_code == 201
    did = up.json()["id"]
    assert up.json()["duplicate_rows"] == 1
    assert up.json()["missing_values"]["sleep_quality_score"] == 1

    # 4. Preview & Clean (preserving original)
    raw_path = Path(up.json()["file_path"])
    raw_before = raw_path.read_bytes()
    clean = client.post(
        f"/api/datasets/{did}/clean",
        json={"missing_strategy": "drop_rows", "remove_duplicates": True},
    )
    assert clean.status_code == 200
    assert raw_path.read_bytes() == raw_before
    assert clean.json()["cleaning_summary"]["original_row_count"] == 12
    assert clean.json()["cleaning_summary"]["final_row_count"] == 10

    # 5. Direct stats endpoints
    desc = client.post(f"/api/datasets/{did}/statistics/descriptive", json={}).json()
    assert desc["summary"]["weekly_activity_minutes"]["count"] == 10
    corr = client.post(
        f"/api/datasets/{did}/statistics/correlation",
        json={"columns": ["weekly_activity_minutes", "sleep_quality_score"], "method": "pearson"},
    ).json()
    assert corr["correlation_matrix"]["weekly_activity_minutes"]["sleep_quality_score"] > 0.98

    ols = client.post(
        f"/api/datasets/{did}/statistics/regression",
        json={
            "dependent_variable": "sleep_quality_score",
            "independent_variables": ["weekly_activity_minutes"],
        },
    ).json()
    assert ols["r_squared"] > 0.96
    assert ols["coefficients"]["weekly_activity_minutes"] > 0

    # 6. Full 7-agent LangGraph experiment pipeline
    exp = client.post(f"/api/research/{rid}/experiments/run", json={"dataset_id": did})
    assert exp.status_code == 200
    body = exp.json()
    assert body["literature_count"] == 1
    assert body["statistical_execution_status"] == "executed"
    assert body["visualization_count"] >= 5
    assert "Physical Activity and Sleep Quality Study" in body["final_report_content"]
    assert "OLS Regression" in body["final_report_content"]

    # 7. Dashboard summary, report download & missing-report 404 check
    summary = client.get("/api/dashboard/summary").json()
    assert summary["counts"]["total_projects"] >= 1
    assert summary["counts"]["total_literature_papers"] >= 1
    assert summary["counts"]["total_datasets"] >= 1
    assert summary["counts"]["total_reports"] >= 1

    dl = client.get(f"/api/research/{rid}/report/download")
    assert dl.status_code == 200
    assert "text/markdown" in dl.headers["content-type"]
    assert "Physical Activity and Sleep Quality Study" in dl.text
    assert client.get("/api/research/99999/report/download").status_code == 404
