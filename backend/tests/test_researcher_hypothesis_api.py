"""Tests for Stage 1 researcher-authored hypothesis model, schemas, and API endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy import inspect


def _create_project(client: TestClient, title: str = "Test Study") -> int:
    response = client.post(
        "/api/research",
        json={
            "title": title,
            "research_question": "Does physical activity correlate with measured health markers?",
            "description": "Isolated test project for researcher-authored hypothesis persistence.",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _valid_payload(**overrides) -> dict:
    payload = {
        "research_hypothesis": "Clinical markers are linearly associated with the outcome score.",
        "null_hypothesis": "H0: Slope coefficients for all selected predictors equal zero.",
        "alternative_hypothesis": "H1: At least one selected predictor has a non-zero slope coefficient.",
        "independent_variables": ["  age  ", "blood_pressure", "AGE", "cholesterol"],
        "dependent_variable": "  disease_risk  ",
        "statistical_method": "  OLS regression  ",
        "rationale": "Selected predictors represent numeric non-identifier clinical variables.",
        "researcher_confirmed": False,
    }
    payload.update(overrides)
    return payload


def test_researcher_hypotheses_table_schema(test_engine) -> None:
    inspector = inspect(test_engine)
    assert "researcher_hypotheses" in inspector.get_table_names()

    columns = {col["name"] for col in inspector.get_columns("researcher_hypotheses")}
    expected = {
        "id",
        "research_id",
        "research_hypothesis",
        "null_hypothesis",
        "alternative_hypothesis",
        "independent_variables",
        "dependent_variable",
        "statistical_method",
        "rationale",
        "source",
        "generated_by_ai",
        "researcher_confirmed",
        "confirmed_at",
        "created_at",
        "updated_at",
    }
    assert expected.issubset(columns)

    unique_constraints = inspector.get_unique_constraints("researcher_hypotheses")
    unique_indexes = inspector.get_indexes("researcher_hypotheses")
    has_unique_research_id = any(
        uc.get("column_names") == ["research_id"] for uc in unique_constraints
    ) or any(
        idx.get("unique") and idx.get("column_names") == ["research_id"] for idx in unique_indexes
    )
    assert has_unique_research_id


def test_hypothesis_not_found_and_no_auto_insert(client: TestClient) -> None:
    # Missing project
    assert client.get("/api/research/999/hypothesis").status_code == 404
    assert client.put("/api/research/999/hypothesis", json=_valid_payload()).status_code == 404

    # Existing project has no auto-inserted example hypothesis
    project_id = _create_project(client)
    res = client.get(f"/api/research/{project_id}/hypothesis")
    assert res.status_code == 404


def test_save_update_and_confirm_hypothesis(client: TestClient) -> None:
    project_id = _create_project(client)

    # Save unconfirmed draft
    create_res = client.put(f"/api/research/{project_id}/hypothesis", json=_valid_payload())
    assert create_res.status_code == 200
    created = create_res.json()

    assert created["research_id"] == project_id
    assert created["source"] == "researcher_authored"
    assert created["generated_by_ai"] is False
    assert created["researcher_confirmed"] is False
    assert created["confirmed_at"] is None
    assert created["independent_variables"] == ["age", "blood_pressure", "cholesterol"]
    assert created["dependent_variable"] == "disease_risk"
    assert created["statistical_method"] == "OLS regression"
    assert created["created_at"]
    assert created["updated_at"]

    # Retrieve matches saved record
    get_res = client.get(f"/api/research/{project_id}/hypothesis")
    assert get_res.status_code == 200
    assert get_res.json() == created

    # Update and confirm
    update_res = client.put(
        f"/api/research/{project_id}/hypothesis",
        json=_valid_payload(
            researcher_confirmed=True,
            statistical_method="Spearman rank correlation",
            independent_variables=["age", "glucose"],
        ),
    )
    assert update_res.status_code == 200
    updated = update_res.json()

    assert updated["id"] == created["id"]
    assert updated["created_at"] == created["created_at"]
    assert updated["source"] == "researcher_authored"
    assert updated["generated_by_ai"] is False
    assert updated["researcher_confirmed"] is True
    assert updated["confirmed_at"] is not None
    assert updated["statistical_method"] == "Spearman rank correlation"
    assert updated["independent_variables"] == ["age", "glucose"]

    # Subsequent edit while staying confirmed preserves original confirmed_at
    stay_confirmed = client.put(
        f"/api/research/{project_id}/hypothesis",
        json=_valid_payload(
            researcher_confirmed=True,
            rationale="Expanded methodological rationale for confirming hypothesis.",
        ),
    )
    assert stay_confirmed.status_code == 200
    assert stay_confirmed.json()["confirmed_at"] == updated["confirmed_at"]

    # Unconfirming clears confirmed_at
    unconfirm_res = client.put(
        f"/api/research/{project_id}/hypothesis",
        json=_valid_payload(researcher_confirmed=False),
    )
    assert unconfirm_res.status_code == 200
    assert unconfirm_res.json()["researcher_confirmed"] is False
    assert unconfirm_res.json()["confirmed_at"] is None


def test_hypothesis_project_isolation(client: TestClient) -> None:
    proj_a = _create_project(client, title="Project Alpha")
    proj_b = _create_project(client, title="Project Beta")

    res_a = client.put(
        f"/api/research/{proj_a}/hypothesis",
        json=_valid_payload(dependent_variable="outcome_a", researcher_confirmed=True),
    )
    res_b = client.put(
        f"/api/research/{proj_b}/hypothesis",
        json=_valid_payload(dependent_variable="outcome_b", researcher_confirmed=False),
    )
    assert res_a.status_code == 200
    assert res_b.status_code == 200

    assert client.get(f"/api/research/{proj_a}/hypothesis").json()["dependent_variable"] == "outcome_a"
    assert client.get(f"/api/research/{proj_b}/hypothesis").json()["dependent_variable"] == "outcome_b"


def test_hypothesis_validation_rejects_invalid_and_spoofed_inputs(client: TestClient) -> None:
    project_id = _create_project(client)

    # Invalid project ID
    assert client.get("/api/research/0/hypothesis").status_code == 422
    assert client.put("/api/research/-1/hypothesis", json=_valid_payload()).status_code == 422

    # Dependent variable duplicated in independent variables (case-insensitive)
    dup_res = client.put(
        f"/api/research/{project_id}/hypothesis",
        json=_valid_payload(independent_variables=["age", "DISEASE_RISK"]),
    )
    assert dup_res.status_code == 422

    # Whitespace-only independent variable
    blank_var = client.put(
        f"/api/research/{project_id}/hypothesis",
        json=_valid_payload(independent_variables=["   "]),
    )
    assert blank_var.status_code == 422

    # Missing explicit confirmation flag
    missing_confirm = _valid_payload()
    missing_confirm.pop("researcher_confirmed")
    assert client.put(f"/api/research/{project_id}/hypothesis", json=missing_confirm).status_code == 422

    # Attempting to spoof AI-generated provenance is rejected
    spoof_ai = _valid_payload(generated_by_ai=True)
    assert client.put(f"/api/research/{project_id}/hypothesis", json=spoof_ai).status_code == 422

    spoof_source = _valid_payload(source="llm_draft_generated")
    assert client.put(f"/api/research/{project_id}/hypothesis", json=spoof_source).status_code == 422

    # Short / whitespace-only text fields
    assert (
        client.put(
            f"/api/research/{project_id}/hypothesis",
            json=_valid_payload(null_hypothesis="   "),
        ).status_code
        == 422
    )
