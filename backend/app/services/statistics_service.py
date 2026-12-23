"""Real statistical analysis service powered by Pandas, NumPy, SciPy, and Statsmodels.

Strict integrity rules:
- All numbers are computed exclusively by Python scientific libraries (never by an LLM).
- Distinguishes correlation from causation.
- Never reports p-values as proving a null hypothesis or guaranteeing scientific validity.
- Handles empty columns, NaN/Inf values, constant variables, and low sample sizes safely.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.stattools import durbin_watson, jarque_bera


class StatisticalAnalysisError(ValueError):
    """Raised when inputs are invalid or insufficient for a requested statistical test."""


def _safe_float(value: Any, ndigits: int | None = 6) -> float | None:
    if value is None:
        return None
    try:
        fval = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(fval) or math.isinf(fval):
        return None
    return round(fval, ndigits) if ndigits is not None else fval


def _strength_label(abs_r: float | None) -> str:
    if abs_r is None:
        return "undefined"
    if abs_r < 0.1:
        return "negligible"
    if abs_r < 0.3:
        return "weak"
    if abs_r < 0.5:
        return "moderate"
    if abs_r < 0.7:
        return "strong"
    return "very strong"


def get_numeric_columns(df: pd.DataFrame) -> list[str]:
    return [str(col) for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]


def compute_descriptive_statistics(
    df: pd.DataFrame,
    columns: list[str] | None = None,
) -> dict[str, Any]:
    """Calculate comprehensive descriptive statistics for numeric columns."""
    numeric_cols = get_numeric_columns(df)
    target_cols = columns if columns else numeric_cols
    warnings_list: list[str] = []
    summaries: dict[str, dict[str, Any]] = {}

    for col in target_cols:
        if col not in df.columns:
            warnings_list.append(f"Column '{col}' was not found in the dataset.")
            continue
        series_raw = df[col]
        if not pd.api.types.is_numeric_dtype(series_raw):
            warnings_list.append(f"Column '{col}' is non-numeric and was skipped.")
            continue

        missing_count = int(series_raw.isna().sum())
        clean = series_raw.replace([np.inf, -np.inf], np.nan).dropna()
        count = int(len(clean))
        if count == 0:
            summaries[col] = {
                "count": 0,
                "missing_count": missing_count,
                "mean": None,
                "median": None,
                "mode": None,
                "min": None,
                "max": None,
                "range": None,
                "variance": None,
                "std_dev": None,
                "q1": None,
                "q3": None,
                "iqr": None,
            }
            warnings_list.append(f"Column '{col}' has no finite numeric observations.")
            continue

        q1 = float(clean.quantile(0.25))
        q3 = float(clean.quantile(0.75))
        min_v = float(clean.min())
        max_v = float(clean.max())
        mode_series = clean.mode(dropna=True)
        mode_val = _safe_float(mode_series.iloc[0]) if len(mode_series) > 0 else None
        var_val = float(clean.var(ddof=1)) if count > 1 else None
        std_val = float(clean.std(ddof=1)) if count > 1 else None

        summaries[col] = {
            "count": count,
            "missing_count": missing_count,
            "mean": _safe_float(clean.mean()),
            "median": _safe_float(clean.median()),
            "mode": mode_val,
            "min": _safe_float(min_v),
            "max": _safe_float(max_v),
            "range": _safe_float(max_v - min_v),
            "variance": _safe_float(var_val),
            "std_dev": _safe_float(std_val),
            "q1": _safe_float(q1),
            "q3": _safe_float(q3),
            "iqr": _safe_float(q3 - q1),
        }

    return {
        "analysis_type": "descriptive_statistics",
        "columns_analyzed": list(summaries.keys()),
        "summary": summaries,
        "warnings": warnings_list,
    }


def compute_correlation_analysis(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    method: str = "pearson",
    significance_level: float = 0.05,
) -> dict[str, Any]:
    """Compute Pearson or Spearman correlation matrix, pairwise p-values, and cautious notes."""
    corr_method = method.strip().lower()
    if corr_method not in {"pearson", "spearman"}:
        raise StatisticalAnalysisError("Correlation method must be 'pearson' or 'spearman'.")

    numeric_cols = get_numeric_columns(df)
    selected = columns if columns else numeric_cols
    missing_cols = [c for c in selected if c not in df.columns]
    if missing_cols:
        raise StatisticalAnalysisError(f"Column(s) not found: {missing_cols}")
    non_numeric = [c for c in selected if c not in numeric_cols]
    if non_numeric:
        raise StatisticalAnalysisError(f"Correlation requires numeric column(s): {non_numeric}")
    if len(selected) < 2:
        raise StatisticalAnalysisError("Select at least two numeric columns for correlation analysis.")

    warnings_list: list[str] = []
    matrix: dict[str, dict[str, float | None]] = {c: {} for c in selected}
    p_value_matrix: dict[str, dict[str, float | None]] = {c: {} for c in selected}
    pairwise: list[dict[str, Any]] = []

    for i, col_a in enumerate(selected):
        for j, col_b in enumerate(selected):
            if i == j:
                matrix[col_a][col_b] = 1.0
                p_value_matrix[col_a][col_b] = 0.0
                continue
            if j < i:
                matrix[col_a][col_b] = matrix[col_b][col_a]
                p_value_matrix[col_a][col_b] = p_value_matrix[col_b][col_a]
                continue

            pair_df = (
                df[[col_a, col_b]]
                .replace([np.inf, -np.inf], np.nan)
                .dropna()
            )
            n = int(len(pair_df))
            if n < 3:
                r_val, p_val = None, None
                note = f"Insufficient paired observations (n={n}; requires at least 3)."
                warnings_list.append(f"{col_a} vs {col_b}: {note}")
            elif pair_df[col_a].nunique() < 2 or pair_df[col_b].nunique() < 2:
                r_val, p_val = None, None
                note = "Undefined because at least one variable is constant."
                warnings_list.append(f"{col_a} vs {col_b}: {note}")
            else:
                if corr_method == "pearson":
                    raw_r, raw_p = stats.pearsonr(pair_df[col_a], pair_df[col_b])
                else:
                    raw_r, raw_p = stats.spearmanr(pair_df[col_a], pair_df[col_b])
                r_val = _safe_float(raw_r)
                p_val = _safe_float(raw_p)
                strength = _strength_label(abs(r_val) if r_val is not None else None)
                direction = "positive" if (r_val or 0) > 0 else ("negative" if (r_val or 0) < 0 else "zero")
                sig_note = (
                    f"statistically significant at alpha={significance_level}"
                    if (p_val is not None and p_val < significance_level)
                    else f"not statistically significant at alpha={significance_level}"
                )
                note = (
                    f"{strength.capitalize()} {direction} linear/monotonic association ({sig_note}). "
                    "Correlation does NOT establish causation."
                )

            matrix[col_a][col_b] = r_val
            p_value_matrix[col_a][col_b] = p_val
            pairwise.append(
                {
                    "variable_x": col_a,
                    "variable_y": col_b,
                    "n": n,
                    "coefficient": r_val,
                    "p_value": p_val,
                    "strength": _strength_label(abs(r_val) if r_val is not None else None),
                    "interpretation": note,
                }
            )

    return {
        "analysis_type": "correlation_analysis",
        "method": corr_method,
        "significance_level": significance_level,
        "columns": selected,
        "correlation_matrix": matrix,
        "p_value_matrix": p_value_matrix,
        "pairwise_results": pairwise,
        "causation_disclaimer": (
            "Correlation measures statistical association only and does not prove a causal relationship."
        ),
        "warnings": warnings_list,
    }


def compute_ols_regression(
    df: pd.DataFrame,
    dependent_variable: str,
    independent_variables: list[str],
    *,
    missing_policy: str = "drop",
    significance_level: float = 0.05,
) -> dict[str, Any]:
    """Fit an OLS regression using Statsmodels with diagnostics and assumption checks."""
    if not independent_variables:
        raise StatisticalAnalysisError("At least one independent variable is required for OLS regression.")
    if dependent_variable in independent_variables:
        raise StatisticalAnalysisError("Dependent variable cannot also be listed as an independent variable.")

    dedup_indep = list(dict.fromkeys(independent_variables))
    required_cols = [dependent_variable, *dedup_indep]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise StatisticalAnalysisError(f"Column(s) not found: {missing_cols}")

    numeric_cols = set(get_numeric_columns(df))
    non_numeric = [c for c in required_cols if c not in numeric_cols]
    if non_numeric:
        raise StatisticalAnalysisError(f"OLS regression requires numeric column(s): {non_numeric}")

    work_df = df[required_cols].replace([np.inf, -np.inf], np.nan)
    raw_missing_rows = int(work_df.isna().any(axis=1).sum())
    policy = (missing_policy or "drop").strip().lower()
    if policy == "raise" and raw_missing_rows > 0:
        raise StatisticalAnalysisError(
            f"Found {raw_missing_rows} row(s) with missing/non-finite values (missing_policy='raise')."
        )
    if policy not in {"drop", "raise"}:
        raise StatisticalAnalysisError("missing_policy must be 'drop' or 'raise'.")

    work_df = work_df.dropna()
    n = int(len(work_df))
    k = len(dedup_indep)
    if n <= k + 1:
        raise StatisticalAnalysisError(
            f"Insufficient complete observations (n={n}) for OLS with {k} predictor(s); requires n > {k + 1}."
        )

    warnings_list: list[str] = []
    if raw_missing_rows > 0:
        warnings_list.append(
            f"Dropped {raw_missing_rows} row(s) containing missing or non-finite values (missing_policy='drop')."
        )

    for col in dedup_indep:
        if work_df[col].nunique() < 2:
            raise StatisticalAnalysisError(f"Predictor '{col}' is constant and cannot be used in OLS regression.")

    y = work_df[dependent_variable].astype(float)
    X = sm.add_constant(work_df[dedup_indep].astype(float), has_constant="add")
    model = sm.OLS(y, X).fit()

    conf_int = model.conf_int(alpha=significance_level)
    coefficients: dict[str, float | None] = {}
    std_errors: dict[str, float | None] = {}
    t_values: dict[str, float | None] = {}
    p_values: dict[str, float | None] = {}
    confidence_intervals: dict[str, list[float | None]] = {}

    for name in model.params.index:
        key = str(name)
        coefficients[key] = _safe_float(model.params[name])
        std_errors[key] = _safe_float(model.bse[name])
        t_values[key] = _safe_float(model.tvalues[name])
        p_values[key] = _safe_float(model.pvalues[name])
        confidence_intervals[key] = [
            _safe_float(conf_int.loc[name, 0]),
            _safe_float(conf_int.loc[name, 1]),
        ]

    residuals = np.asarray(model.resid, dtype=float)
    fitted = np.asarray(model.fittedvalues, dtype=float)

    jb_stat, jb_p, skew, kurt = jarque_bera(residuals)
    dw_stat = durbin_watson(residuals)
    cond_num = _safe_float(model.condition_number, ndigits=2)

    bp_lm_stat = None
    bp_lm_p = None
    if n >= k + 3:
        try:
            bp_lm, bp_p, _, _ = het_breuschpagan(residuals, model.model.exog)
            bp_lm_stat = _safe_float(bp_lm)
            bp_lm_p = _safe_float(bp_p)
        except Exception:
            warnings_list.append("Breusch-Pagan heteroscedasticity test could not be computed.")

    jb_p_safe = _safe_float(jb_p)
    heteroscedastic = bp_lm_p is not None and bp_lm_p < significance_level
    if jb_p_safe is not None and jb_p_safe < significance_level:
        warnings_list.append(
            f"Residuals may violate normality (Jarque-Bera p={jb_p_safe} < {significance_level})."
        )
    if heteroscedastic:
        warnings_list.append(
            f"Potential heteroscedasticity detected (Breusch-Pagan p={bp_lm_p} < {significance_level}); "
            "HC3 robust standard errors were computed alongside classical OLS estimates."
        )
    if cond_num is not None and cond_num > 1000:
        warnings_list.append(
            f"High condition number ({cond_num}): indicates possible multicollinearity between predictors "
            "and/or large differences in variable scales (e.g., unstandardized units). Individual coefficient "
            "estimates and standard errors can become unstable — consider centering/standardizing predictors and checking VIF."
        )
    if n < 30:
        warnings_list.append(
            f"Small sample size (n={n} < 30): statistical power is limited, confidence intervals are wide, "
            "and normality/heteroscedasticity tests are fragile. Interpret findings as exploratory rather than generalizable."
        )

    # Compute HC3 heteroscedasticity-consistent robust covariance estimates when appropriate.
    robust_hc3: dict[str, Any] | None = None
    if heteroscedastic and n > k + 1:
        try:
            hc3_model = model.get_robustcov_results(cov_type="HC3")
            hc3_ci = hc3_model.conf_int(alpha=significance_level)
            param_names = [str(name) for name in model.params.index]
            robust_hc3 = {
                "covariance_type": "HC3",
                "applied_reason": (
                    f"Computed because Breusch-Pagan p={bp_lm_p} < alpha={significance_level} "
                    "indicated potential heteroscedasticity. HC3 adjusts standard errors, t-values, p-values, and CIs without altering point estimates."
                ),
                "std_errors": {param_names[i]: _safe_float(hc3_model.bse[i]) for i in range(len(param_names))},
                "t_values": {param_names[i]: _safe_float(hc3_model.tvalues[i]) for i in range(len(param_names))},
                "p_values": {param_names[i]: _safe_float(hc3_model.pvalues[i]) for i in range(len(param_names))},
                "confidence_intervals": {
                    param_names[i]: [_safe_float(hc3_ci[i, 0]), _safe_float(hc3_ci[i, 1])]
                    for i in range(len(param_names))
                },
                "f_statistic": _safe_float(hc3_model.fvalue),
                "f_pvalue": _safe_float(hc3_model.f_pvalue),
            }
        except Exception:
            warnings_list.append("HC3 robust standard errors could not be computed for this design matrix.")

    return {
        "analysis_type": "ols_regression",
        "dependent_variable": dependent_variable,
        "independent_variables": dedup_indep,
        "sample_size": n,
        "missing_rows_dropped": raw_missing_rows,
        "missing_policy": policy,
        "significance_level": significance_level,
        "coefficients": coefficients,
        "std_errors": std_errors,
        "t_values": t_values,
        "p_values": p_values,
        "confidence_intervals": confidence_intervals,
        "robust_hc3": robust_hc3,
        "r_squared": _safe_float(model.rsquared),
        "adjusted_r_squared": _safe_float(model.rsquared_adj),
        "f_statistic": _safe_float(model.fvalue),
        "f_pvalue": _safe_float(model.f_pvalue),
        "residual_diagnostics": {
            "residual_mean": _safe_float(np.mean(residuals)),
            "residual_std": _safe_float(np.std(residuals, ddof=1)) if n > 1 else None,
            "skewness": _safe_float(skew),
            "kurtosis": _safe_float(kurt),
            "jarque_bera_stat": _safe_float(jb_stat),
            "jarque_bera_pvalue": jb_p_safe,
            "durbin_watson": _safe_float(dw_stat),
            "breusch_pagan_stat": bp_lm_stat,
            "breusch_pagan_pvalue": bp_lm_p,
            "condition_number": cond_num,
            "fitted_values_preview": [_safe_float(v) for v in fitted[:200]],
            "residuals_preview": [_safe_float(v) for v in residuals[:200]],
            "actual_values_preview": [_safe_float(v) for v in y.to_numpy()[:200]],
        },
        "summary_text": str(model.summary()),
        "model_warnings": warnings_list,
        "validity_disclaimer": (
            "Fitting an OLS model does not establish causal validity or confirm model assumptions. "
            "Distinguish statistical significance (p-value < alpha) from practical significance (effect size / R²). "
            "Review diagnostic tests, HC3 robust errors when flagged, and domain theory before drawing conclusions."
        ),
    }


def evaluate_hypothesis_with_results(
    *,
    null_hypothesis: str,
    alternative_hypothesis: str,
    primary_p_value: float | None,
    effect_size_label: str | None = None,
    effect_size_value: float | None = None,
    significance_level: float = 0.05,
    method_used: str = "unspecified",
) -> dict[str, Any]:
    """Evaluate H0/H1 cautiously using an actual computed p-value."""
    if primary_p_value is None:
        return {
            "evaluation_status": "cannot_evaluate",
            "method_used": method_used,
            "significance_level": significance_level,
            "p_value": None,
            "decision": "inconclusive",
            "null_hypothesis": null_hypothesis,
            "alternative_hypothesis": alternative_hypothesis,
            "interpretation": (
                "No valid p-value was computed from the available dataset; "
                "the hypothesis could not be statistically evaluated."
            ),
            "limitations": [
                "Ensure numeric independent/dependent variables and sufficient observations are available."
            ],
        }

    reject_null = primary_p_value < significance_level
    decision = "reject_null" if reject_null else "fail_to_reject_null"
    if reject_null:
        interpretation = (
            f"At alpha={significance_level}, the observed p-value ({primary_p_value}) is below the threshold, "
            "providing evidence to reject the null hypothesis (H0). Statistical significance does NOT "
            "automatically imply practical importance or causation."
        )
    else:
        interpretation = (
            f"At alpha={significance_level}, the observed p-value ({primary_p_value}) does not fall below the threshold, "
            "so we fail to reject the null hypothesis (H0). Failing to reject H0 does NOT prove H0 is true."
        )

    return {
        "evaluation_status": "evaluated",
        "method_used": method_used,
        "significance_level": significance_level,
        "p_value": _safe_float(primary_p_value),
        "decision": decision,
        "effect_size_label": effect_size_label,
        "effect_size_value": _safe_float(effect_size_value),
        "null_hypothesis": null_hypothesis,
        "alternative_hypothesis": alternative_hypothesis,
        "interpretation": interpretation,
        "limitations": [
            "Statistical significance depends on sample size, model assumptions, and data quality.",
            "Distinguish p-value thresholds from domain-specific practical effect size.",
        ],
    }
