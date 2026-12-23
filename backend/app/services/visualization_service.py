"""Interactive Plotly visualization generator producing JSON-compatible chart specs."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go


def _figure_to_dict(fig: go.Figure) -> dict[str, Any]:
    """Serialize a Plotly Figure into a strict JSON-compatible dictionary."""
    return json.loads(fig.to_json())


def build_descriptive_bar_chart(desc_stats: dict[str, Any]) -> dict[str, Any]:
    summary = desc_stats.get("summary") or {}
    cols = [c for c, s in summary.items() if s.get("mean") is not None]
    means = [summary[c]["mean"] for c in cols]
    stds = [summary[c]["std_dev"] or 0.0 for c in cols]

    fig = go.Figure(
        data=[
            go.Bar(
                x=cols,
                y=means,
                error_y={"type": "data", "array": stds, "visible": True},
                name="Mean ± SD",
                marker_color="#2563EB",
            )
        ]
    )
    fig.update_layout(
        title="Descriptive Statistics: Mean ± Standard Deviation",
        xaxis_title="Numeric Variable",
        yaxis_title="Value",
        template="plotly_white",
    )
    return {"chart_type": "descriptive_bar", "title": fig.layout.title.text, "chart_data": _figure_to_dict(fig)}


def build_histogram(df: pd.DataFrame, column: str, nbins: int = 20) -> dict[str, Any]:
    if column not in df.columns or not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError(f"Histogram requires an existing numeric column: '{column}'.")
    values = df[column].replace([np.inf, -np.inf], np.nan).dropna().tolist()
    fig = go.Figure(
        data=[
            go.Histogram(
                x=values,
                nbinsx=nbins,
                name=column,
                marker_color="#2563EB",
                opacity=0.85,
            )
        ]
    )
    fig.update_layout(
        title=f"Distribution Histogram: {column}",
        xaxis_title=column,
        yaxis_title="Frequency",
        template="plotly_white",
    )
    return {"chart_type": "histogram", "title": fig.layout.title.text, "chart_data": _figure_to_dict(fig)}


def build_box_plot(df: pd.DataFrame, column: str) -> dict[str, Any]:
    if column not in df.columns or not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError(f"Box plot requires an existing numeric column: '{column}'.")
    values = df[column].replace([np.inf, -np.inf], np.nan).dropna().tolist()
    fig = go.Figure(
        data=[
            go.Box(
                y=values,
                name=column,
                boxpoints="outliers",
                marker_color="#7C3AED",
            )
        ]
    )
    fig.update_layout(
        title=f"Box Plot: {column}",
        yaxis_title=column,
        template="plotly_white",
    )
    return {"chart_type": "box_plot", "title": fig.layout.title.text, "chart_data": _figure_to_dict(fig)}


def build_scatter_plot(
    df: pd.DataFrame,
    x_column: str,
    y_column: str,
    *,
    regression_line: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    if x_column not in df.columns or y_column not in df.columns:
        raise ValueError("Scatter plot columns must exist in the dataset.")
    pair = (
        df[[x_column, y_column]]
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )
    xs = pair[x_column].astype(float).tolist()
    ys = pair[y_column].astype(float).tolist()

    traces: list[Any] = [
        go.Scatter(
            x=xs,
            y=ys,
            mode="markers",
            name="Observed Data",
            marker={"color": "#2563EB", "size": 7, "opacity": 0.75},
        )
    ]

    if regression_line and xs:
        slope = regression_line.get("slope")
        intercept = regression_line.get("intercept")
        if slope is not None and intercept is not None:
            x_min, x_max = min(xs), max(xs)
            traces.append(
                go.Scatter(
                    x=[x_min, x_max],
                    y=[intercept + slope * x_min, intercept + slope * x_max],
                    mode="lines",
                    name="OLS Fit",
                    line={"color": "#7C3AED", "width": 2.5},
                )
            )

    fig = go.Figure(data=traces)
    title = f"Scatter Plot: {y_column} vs {x_column}"
    fig.update_layout(
        title=title,
        xaxis_title=x_column,
        yaxis_title=y_column,
        template="plotly_white",
    )
    return {"chart_type": "scatter_plot", "title": title, "chart_data": _figure_to_dict(fig)}


def build_correlation_heatmap(correlation_result: dict[str, Any]) -> dict[str, Any]:
    cols = list(correlation_result.get("columns") or [])
    matrix = correlation_result.get("correlation_matrix") or {}
    z_values = [[matrix.get(row, {}).get(col) for col in cols] for row in cols]
    text_vals = [
        [f"{val:.2f}" if isinstance(val, (int, float)) else "N/A" for val in row]
        for row in z_values
    ]
    method = str(correlation_result.get("method", "pearson")).capitalize()
    title = f"{method} Correlation Heatmap"
    fig = go.Figure(
        data=[
            go.Heatmap(
                z=z_values,
                x=cols,
                y=cols,
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
                text=text_vals,
                texttemplate="%{text}",
                hoverongaps=False,
            )
        ]
    )
    fig.update_layout(
        title=title,
        xaxis_title="Variable",
        yaxis_title="Variable",
        template="plotly_white",
    )
    return {"chart_type": "correlation_heatmap", "title": title, "chart_data": _figure_to_dict(fig)}


def build_regression_diagnostics_chart(ols_result: dict[str, Any]) -> dict[str, Any]:
    diag = ols_result.get("residual_diagnostics") or {}
    fitted = list(diag.get("fitted_values_preview") or [])
    residuals = list(diag.get("residuals_preview") or [])
    dep = ols_result.get("dependent_variable", "Outcome")
    title = f"OLS Residual Diagnostics: {dep}"

    fig = go.Figure(
        data=[
            go.Scatter(
                x=fitted,
                y=residuals,
                mode="markers",
                name="Residuals",
                marker={"color": "#2563EB", "size": 7, "opacity": 0.75},
            ),
            go.Scatter(
                x=[min(fitted), max(fitted)] if fitted else [0, 1],
                y=[0, 0],
                mode="lines",
                name="Zero Residual Line",
                line={"color": "#DC2626", "dash": "dash"},
            ),
        ]
    )
    fig.update_layout(
        title=title,
        xaxis_title="Fitted (Predicted) Values",
        yaxis_title="Residuals",
        template="plotly_white",
    )
    return {"chart_type": "regression_residuals", "title": title, "chart_data": _figure_to_dict(fig)}
