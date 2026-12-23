"""Comprehensive Phase 3 automated tests (literature, datasets, stats, viz, API, workflow)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pandas as pd
import pytest

from app.api.routes import literature as literature_route
from app.core.settings import Settings, settings
from app.services.dataset_service import (
    DatasetValidationError,
    clean_and_save_dataset,
    inspect_dataframe,
    save_uploaded_csv,
)
from app.services.literature_service import LiteratureService
from app.services.statistics_service import (
    StatisticalAnalysisError,
    compute_correlation_analysis,
    compute_descriptive_statistics,
    compute_ols_regression,
    evaluate_hypothesis_with_results,
)
from app.services.visualization_service import (
    build_box_plot,
    build_correlation_heatmap,
    build_descriptive_bar_chart,
    build_histogram,
    build_regression_diagnostics_chart,
    build_scatter_plot,
)
from app.workflow.graph import execute_research_workflow


def _make_mock_http_client(routes: dict[str, Any]) -> httpx.Client:
    """Create an httpx.Client backed by a MockTransport for deterministic API tests."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        for prefix, payload in routes.items():
            if prefix in url:
                if isinstance(payload, tuple):
                    status_code, body = payload
                    return httpx.Response(status_code=status_code, json=body)
                if isinstance(payload, Exception):
                    raise payload
                return httpx.Response(status_code=200, json=payload)
        return httpx.Response(status_code=404, json={"error": "not mocked"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_literature_service_parses_dedups_and_handles_missing_metadata() -> None:
    openalex_payload = {
        "results": [
            {
                "id": "https://openalex.org/W1",
                "title": "Sleep Duration and Working Memory",
                "authorships": [{"author": {"display_name": "Ada Lovelace"}}],
                "publication_year": 2023,
                "doi": "https://doi.org/10.1000/XYZ",
                "abstract_inverted_index": {"Sleep": [0], "improves": [1], "memory": [2], "scores.": [3]},
                "cited_by_count": 42,
                "primary_location": {
                    "landing_page_url": "https://example.org/paper1",
                    "source": {"display_name": "Journal of Sleep"},
                },
            },
            {
                "id": "https://openalex.org/W2",
                "title": "Paper Without Abstract",
                "authorships": [],
                "publication_year": None,
                "doi": None,
                "abstract_inverted_index": None,
            },
        ]
    }
    crossref_payload = {
        "message": {
            "items": [
                {
                    # Duplicate DOI of OpenAlex W1 — should deduplicate cleanly!
                    "DOI": "10.1000/xyz",
                    "title": ["Sleep Duration and Working Memory"],
                    "author": [{"given": "Ada", "family": "Lovelace"}],
                    "issued": {"date-parts": [[2023]]},
                    "abstract": "<jats:p>Sleep improves memory scores.</jats:p>",
                    "container-title": ["Journal of Sleep"],
                }
            ]
        }
    }
    s2_payload = {
        "data": [
            {
                "paperId": "s2-123",
                "title": "Cognitive Fatigue and Rest",
                "authors": [{"name": "Alan Turing"}],
                "abstract": "Rest lowers cognitive fatigue during long memory tasks.",
                "year": 2022,
                "externalIds": {"DOI": "10.2000/abc"},
                "url": "https://semanticscholar.org/paper/s2-123",
                "venue": "CogSci",
                "citationCount": 15,
            }
        ]
    }
    mock_client = _make_mock_http_client(
        {
            "api.openalex.org": openalex_payload,
            "api.crossref.org": crossref_payload,
            "api.semanticscholar.org": s2_payload,
        }
    )
    svc = LiteratureService(http_client=mock_client)
    res = svc.search_papers("sleep duration working memory", limit_per_source=5)
    mock_client.close()

    assert res["total_before_dedup"] == 4
    assert res["duplicates_removed"] == 1
    assert len(res["papers"]) == 3
    assert res["source_errors"] == {}

    first = res["papers"][0]
    assert first["title"] == "Sleep Duration and Working Memory"
    assert first["abstract"] == "Sleep improves memory scores."
    assert first["doi"] == "10.1000/xyz"

    no_abs = next(p for p in res["papers"] if p["title"] == "Paper Without Abstract")
    assert no_abs["abstract"] is None
    assert no_abs["relevance_information"]["abstract_available"] is False


def test_literature_service_handles_api_failure_and_empty_results() -> None:
    mock_client = _make_mock_http_client(
        {
            "api.openalex.org": (429, {"error": "rate limited"}),
            "api.crossref.org": httpx.ConnectError("network down"),
            "api.semanticscholar.org": {"data": []},
        }
    )
    svc = LiteratureService(http_client=mock_client)
    res = svc.search_papers("quantum catalysis")
    mock_client.close()

    assert res["papers"] == []
    assert "openalex" in res["source_errors"]
    assert "429" in res["source_errors"]["openalex"]
    assert "crossref" in res["source_errors"]


def test_dataset_upload_validation_and_cleaning(tmp_path: Path) -> None:
    upload_dir = str(tmp_path / "uploads")

    # Reject non-CSV and empty files
    with pytest.raises(DatasetValidationError):
        save_uploaded_csv(
            research_id=1, original_filename="bad.exe", content_bytes=b"abc", upload_dir=upload_dir
        )
    with pytest.raises(DatasetValidationError):
        save_uploaded_csv(
            research_id=1, original_filename="empty.csv", content_bytes=b"", upload_dir=upload_dir
        )

    # Path traversal filename is safely sanitized and stored under UUID name
    raw_csv = (
        "x,y,cat,date_str\n"
        "1,2.0,A,2024-01-01\n"
        "2,4.0,B,2024-01-02\n"
        "2,4.0,B,2024-01-02\n"
        "3,,A,2024-01-03\n"
        "4,8.0,B,2024-01-04\n"
        "5,10.0,A,2024-01-05\n"
        "6,12.0,B,2024-01-06\n"
        "7,14.0,A,2024-01-07\n"
        "8,16.0,B,2024-01-08\n"
        "9,18.0,A,2024-01-09\n"
        "not_a_num,20.0,A,2024-01-10\n"
    ).encode("utf-8")

    saved = save_uploaded_csv(
        research_id=1,
        original_filename="../../evil/test_data.csv",
        content_bytes=raw_csv,
        upload_dir=upload_dir,
    )
    assert ".." not in saved["stored_filename"]
    assert saved["original_filename"] == "test_data.csv"
    assert saved["duplicate_rows"] == 1
    assert saved["row_count"] == 11

    orig_bytes_before = Path(saved["file_path"]).read_bytes()
    cleaned = clean_and_save_dataset(
        original_file_path=saved["file_path"],
        dataset_id=1,
        missing_strategy="median",
        remove_duplicates=True,
        convert_types=True,
        normalize_columns=["x"],
        normalization_method="minmax",
        encode_categorical_columns=["cat"],
        encoding_method="one_hot",
        upload_dir=upload_dir,
    )
    # Original CSV must remain untouched!
    assert Path(saved["file_path"]).read_bytes() == orig_bytes_before
    summary = cleaned["cleaning_summary"]
    assert summary["original_row_count"] == 11
    assert summary["final_row_count"] == 10
    assert summary["duplicate_rows_removed"] == 1
    assert summary["original_preserved"] is True
    assert any("Imputed missing" in t for t in summary["transformations_performed"])


def test_descriptive_correlation_and_ols_statistics() -> None:
    df = pd.DataFrame(
        {
            "x": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "y": [3.0, 5.0, 7.0, 9.0, 11.0, 13.0],  # Exact: y = 2x + 1
            "const_col": [5.0, 5.0, 5.0, 5.0, 5.0, 5.0],
            "empty_col": [math.nan] * 6,
        }
    )

    desc = compute_descriptive_statistics(df)
    assert desc["summary"]["x"]["mean"] == pytest.approx(3.5)
    assert desc["summary"]["x"]["median"] == pytest.approx(3.5)
    assert desc["summary"]["x"]["min"] == pytest.approx(1.0)
    assert desc["summary"]["x"]["max"] == pytest.approx(6.0)
    assert desc["summary"]["x"]["range"] == pytest.approx(5.0)
    assert desc["summary"]["empty_col"]["count"] == 0
    assert desc["summary"]["empty_col"]["mean"] is None

    pearson = compute_correlation_analysis(df, ["x", "y", "const_col"], method="pearson")
    assert pearson["correlation_matrix"]["x"]["y"] == pytest.approx(1.0, abs=1e-6)
    assert pearson["correlation_matrix"]["x"]["const_col"] is None
    assert "does not prove a causal relationship" in pearson["causation_disclaimer"].lower()

    spearman = compute_correlation_analysis(df, ["x", "y"], method="spearman")
    assert spearman["correlation_matrix"]["x"]["y"] == pytest.approx(1.0, abs=1e-6)

    ols = compute_ols_regression(df, dependent_variable="y", independent_variables=["x"])
    assert ols["coefficients"]["const"] == pytest.approx(1.0, abs=1e-5)
    assert ols["coefficients"]["x"] == pytest.approx(2.0, abs=1e-5)
    assert ols["r_squared"] == pytest.approx(1.0, abs=1e-5)
    assert ols["sample_size"] == 6

    # Invalid / constant / insufficient OLS cases
    with pytest.raises(StatisticalAnalysisError):
        compute_ols_regression(df, "y", ["const_col"])
    with pytest.raises(StatisticalAnalysisError):
        compute_ols_regression(df.head(2), "y", ["x"])
    with pytest.raises(StatisticalAnalysisError):
        compute_ols_regression(df, "y", ["y"])

    # Hypothesis evaluation
    ev_sig = evaluate_hypothesis_with_results(
        null_hypothesis="H0: slope=0",
        alternative_hypothesis="H1: slope!=0",
        primary_p_value=0.001,
        effect_size_label="r_squared",
        effect_size_value=0.9,
    )
    assert ev_sig["decision"] == "reject_null"

    ev_ns = evaluate_hypothesis_with_results(
        null_hypothesis="H0: slope=0",
        alternative_hypothesis="H1: slope!=0",
        primary_p_value=0.42,
    )
    assert ev_ns["decision"] == "fail_to_reject_null"
    assert "does not prove h0" in ev_ns["interpretation"].lower()

    ev_na = evaluate_hypothesis_with_results(
        null_hypothesis="H0", alternative_hypothesis="H1", primary_p_value=None
    )
    assert ev_na["evaluation_status"] == "cannot_evaluate"


def test_plotly_visualizations_generation() -> None:
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6], "y": [2.1, 3.9, 6.2, 8.0, 9.8, 12.1]})
    desc = compute_descriptive_statistics(df)
    corr = compute_correlation_analysis(df, ["x", "y"], method="pearson")
    ols = compute_ols_regression(df, "y", ["x"])

    charts = [
        build_descriptive_bar_chart(desc),
        build_histogram(df, "x"),
        build_box_plot(df, "y"),
        build_scatter_plot(df, "x", "y", regression_line={"intercept": ols["coefficients"]["const"], "slope": ols["coefficients"]["x"]}),
        build_correlation_heatmap(corr),
        build_regression_diagnostics_chart(ols),
    ]
    for chart in charts:
        assert "data" in chart["chart_data"]
        assert "layout" in chart["chart_data"]
        assert chart["title"]


def test_phase3_api_and_langgraph_end_to_end(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(
        literature_route,
        "get_literature_service",
        lambda: LiteratureService(
            http_client=_make_mock_http_client(
                {
                    "api.openalex.org": {
                        "results": [
                            {
                                "id": "https://openalex.org/W100",
                                "title": "Study Hours and Exam Scores",
                                "authorships": [{"author": {"display_name": "Grace Hopper"}}],
                                "publication_year": 2024,
                                "doi": "https://doi.org/10.5555/study",
                                "abstract_inverted_index": {"Study": [0], "hours": [1], "correlate": [2], "with": [3], "scores.": [4]},
                            }
                        ]
                    },
                    "api.crossref.org": {"message": {"items": []}},
                    "api.semanticscholar.org": {"data": []},
                }
            )
        ),
    )

    project = client.post(
        "/api/research",
        json={
            "title": "Study Hours vs Exam Performance",
            "research_question": "How do weekly study hours relate to final exam scores?",
            "description": "Evaluate correlation and OLS regression using synthetic student records.",
        },
    ).json()
    rid = project["id"]

    # 1. Literature search & retrieve
    lit_resp = client.post(f"/api/research/{rid}/literature/search", json={})
    assert lit_resp.status_code == 200
    assert lit_resp.json()["stored_count"] == 1
    assert len(client.get(f"/api/research/{rid}/literature").json()) == 1

    # 2. CSV Upload, list, preview, clean
    csv_bytes = (
        "study_hours,exam_score\n"
        "1,52\n2,58\n3,64\n4,70\n5,76\n6,82\n6,82\n7,88\n8,94\n9,98\n"
    ).encode("utf-8")
    upload_resp = client.post(
        f"/api/research/{rid}/datasets/upload",
        files={"file": ("students.csv", csv_bytes, "text/csv")},
    )
    assert upload_resp.status_code == 201
    did = upload_resp.json()["id"]
    assert len(client.get(f"/api/research/{rid}/datasets").json()) == 1

    prev = client.get(f"/api/datasets/{did}/preview").json()
    assert prev["row_count"] == 10
    assert prev["duplicate_rows"] == 1

    clean_resp = client.post(
        f"/api/datasets/{did}/clean",
        json={"missing_strategy": "none", "remove_duplicates": True},
    )
    assert clean_resp.status_code == 200
    assert clean_resp.json()["cleaning_summary"]["final_row_count"] == 9

    # 3. Statistical endpoints
    desc_resp = client.post(f"/api/datasets/{did}/statistics/descriptive", json={})
    assert desc_resp.status_code == 200
    assert desc_resp.json()["summary"]["study_hours"]["mean"] == pytest.approx(5.0)

    corr_resp = client.post(
        f"/api/datasets/{did}/statistics/correlation",
        json={"method": "pearson"},
    )
    assert corr_resp.status_code == 200
    assert corr_resp.json()["correlation_matrix"]["study_hours"]["exam_score"] > 0.99

    reg_resp = client.post(
        f"/api/datasets/{did}/statistics/regression",
        json={"dependent_variable": "exam_score", "independent_variables": ["study_hours"]},
    )
    assert reg_resp.status_code == 200
    assert reg_resp.json()["r_squared"] > 0.99

    # 4. Full integrated 7-agent experimental pipeline
    exp_run = client.post(f"/api/research/{rid}/experiments/run", json={"dataset_id": did})
    assert exp_run.status_code == 200
    exp_body = exp_run.json()
    assert exp_body["literature_count"] == 1
    assert exp_body["statistical_execution_status"] == "executed"
    assert exp_body["visualization_count"] >= 5
    assert "OLS Regression" in exp_body["final_report_content"]

    assert len(client.get(f"/api/research/{rid}/experiments").json()) >= 4
    assert len(client.get(f"/api/research/{rid}/visualizations").json()) >= 5
