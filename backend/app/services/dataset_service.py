"""Secure CSV dataset upload, inspection, cleaning, and preprocessing service."""

from __future__ import annotations

import io
import math
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, StandardScaler

from app.core.settings import settings


class DatasetValidationError(ValueError):
    """Raised when an uploaded CSV file or cleaning request fails validation."""


def _safe_json_value(value: Any) -> Any:
    """Convert Pandas/NumPy scalar values to strict JSON-safe Python objects."""
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        fval = float(value)
        return None if (math.isnan(fval) or math.isinf(fval)) else fval
    if isinstance(value, (np.bool_,)):
        return bool(value)
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _sanitize_original_filename(filename: str) -> str:
    """Strip any directory components and restrict filename characters."""
    base = Path(filename.replace("\\", "/")).name.strip()
    if not base:
        raise DatasetValidationError("Uploaded file must have a valid filename.")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", base)
    if not cleaned.lower().endswith(".csv"):
        raise DatasetValidationError("Only CSV (.csv) files are supported in Phase 3.")
    return cleaned[:200]


def resolve_safe_upload_path(filename: str, upload_dir: str | None = None) -> Path:
    """Resolve a path strictly inside the configured upload directory."""
    base = Path(upload_dir or settings.UPLOAD_DIR).resolve()
    base.mkdir(parents=True, exist_ok=True)
    candidate = (base / filename).resolve()
    if not candidate.is_relative_to(base):
        raise DatasetValidationError("Unsafe file path detected.")
    return candidate


def load_dataframe_from_path(file_path: str | Path) -> pd.DataFrame:
    """Load a CSV dataset safely using UTF-8 with latin-1 fallback."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise DatasetValidationError("Dataset file could not be found on disk.")
    try:
        return pd.read_csv(path, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="latin-1")
    except pd.errors.EmptyDataError as exc:
        raise DatasetValidationError("The CSV file is empty and contains no columns.") from exc
    except Exception as exc:
        raise DatasetValidationError(f"Unable to parse CSV file: {exc}") from exc


def detect_semantic_column_types(df: pd.DataFrame) -> dict[str, str]:
    """Classify DataFrame columns as numeric, boolean, datetime, or categorical."""
    col_types: dict[str, str] = {}
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            col_types[str(col)] = "boolean"
        elif pd.api.types.is_numeric_dtype(series):
            col_types[str(col)] = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(series):
            col_types[str(col)] = "datetime"
        else:
            non_null = series.dropna()
            if len(non_null) > 0:
                parsed_num = pd.to_numeric(non_null, errors="coerce")
                if parsed_num.notna().mean() >= 0.9:
                    col_types[str(col)] = "numeric_candidate"
                    continue
                try:
                    parsed_dt = pd.to_datetime(non_null, errors="coerce", format="mixed")
                    if parsed_dt.notna().mean() >= 0.9:
                        col_types[str(col)] = "datetime_candidate"
                        continue
                except (ValueError, TypeError):
                    pass
            col_types[str(col)] = "categorical"
    return col_types


def inspect_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Extract metadata, missing counts/percentages, duplicates, and semantic types."""
    row_count = int(len(df))
    col_count = int(len(df.columns))
    missing_counts = {str(col): int(df[col].isna().sum()) for col in df.columns}
    missing_pct = {
        str(col): round((missing_counts[str(col)] / row_count) * 100.0, 2) if row_count > 0 else 0.0
        for col in df.columns
    }
    duplicate_rows = int(df.duplicated().sum()) if row_count > 0 else 0
    return {
        "row_count": row_count,
        "column_count": col_count,
        "columns": [str(c) for c in df.columns],
        "column_types": detect_semantic_column_types(df),
        "raw_dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": missing_counts,
        "missing_percentages": missing_pct,
        "duplicate_rows": duplicate_rows,
    }


def save_uploaded_csv(
    *,
    research_id: int,
    original_filename: str,
    content_bytes: bytes,
    max_size_mb: int | None = None,
    upload_dir: str | None = None,
) -> dict[str, Any]:
    """Validate and persist an uploaded CSV file safely without executing its contents."""
    safe_orig = _sanitize_original_filename(original_filename)
    size_bytes = len(content_bytes)
    if size_bytes == 0:
        raise DatasetValidationError("Uploaded CSV file is empty.")
    if b"\x00" in content_bytes[:8192]:
        raise DatasetValidationError("Uploaded file appears to contain binary data rather than plain-text CSV.")

    limit_mb = max_size_mb if max_size_mb is not None else settings.MAX_UPLOAD_SIZE_MB
    max_bytes = max(1, int(limit_mb)) * 1024 * 1024
    if size_bytes > max_bytes:
        raise DatasetValidationError(
            f"File exceeds the maximum allowed size of {limit_mb} MB."
        )

    # Validate CSV structure in memory before persisting to disk.
    try:
        try:
            text_stream = io.StringIO(content_bytes.decode("utf-8-sig"))
        except UnicodeDecodeError:
            text_stream = io.StringIO(content_bytes.decode("latin-1"))
        df = pd.read_csv(text_stream)
    except pd.errors.EmptyDataError as exc:
        raise DatasetValidationError("Uploaded CSV contains no readable data or headers.") from exc
    except Exception as exc:
        raise DatasetValidationError(f"Uploaded file is not a valid CSV: {exc}") from exc

    if len(df.columns) == 0:
        raise DatasetValidationError("Uploaded CSV must contain at least one column header.")

    stored_filename = f"research_{research_id}_{uuid4().hex}.csv"
    target_path = resolve_safe_upload_path(stored_filename, upload_dir=upload_dir)
    target_path.write_bytes(content_bytes)

    metadata = inspect_dataframe(df)
    return {
        "original_filename": safe_orig,
        "stored_filename": stored_filename,
        "file_path": str(target_path),
        "file_size_bytes": size_bytes,
        **metadata,
    }


def preview_dataframe(df: pd.DataFrame, max_rows: int = 20) -> dict[str, Any]:
    """Return metadata and a JSON-safe head preview without mutating data."""
    head_df = df.head(max(1, min(max_rows, 100)))
    records = [
        {str(k): _safe_json_value(v) for k, v in row.items()}
        for row in head_df.to_dict(orient="records")
    ]
    return {
        **inspect_dataframe(df),
        "preview_rows": records,
    }


def _apply_safe_filter(df: pd.DataFrame, flt: dict[str, Any]) -> tuple[pd.DataFrame, str]:
    col = str(flt.get("column", ""))
    op = str(flt.get("op", "")).lower()
    value = flt.get("value")
    if col not in df.columns:
        raise DatasetValidationError(f"Filter column '{col}' does not exist.")
    series = df[col]
    if op == "eq":
        mask = series == value
    elif op == "neq":
        mask = series != value
    elif op == "gt":
        mask = pd.to_numeric(series, errors="coerce") > float(value)
    elif op == "gte":
        mask = pd.to_numeric(series, errors="coerce") >= float(value)
    elif op == "lt":
        mask = pd.to_numeric(series, errors="coerce") < float(value)
    elif op == "lte":
        mask = pd.to_numeric(series, errors="coerce") <= float(value)
    elif op == "contains":
        mask = series.astype(str).str.contains(str(value), case=False, na=False, regex=False)
    else:
        raise DatasetValidationError(f"Unsupported filter operator '{op}'.")
    return df.loc[mask].copy(), f"Filtered '{col}' {op} {value!r}"


def clean_and_save_dataset(
    *,
    original_file_path: str | Path,
    dataset_id: int,
    missing_strategy: str = "none",
    fill_value: Any = None,
    remove_duplicates: bool = True,
    convert_types: bool = True,
    selected_columns: list[str] | None = None,
    filters: list[dict[str, Any]] | None = None,
    normalize_columns: list[str] | None = None,
    normalization_method: str = "standard",
    encode_categorical_columns: list[str] | None = None,
    encoding_method: str = "one_hot",
    upload_dir: str | None = None,
) -> dict[str, Any]:
    """Execute explicit, auditable cleaning & preprocessing while preserving the raw CSV."""
    df_orig = load_dataframe_from_path(original_file_path)
    original_info = inspect_dataframe(df_orig)
    df = df_orig.copy()

    transformations: list[str] = []
    warnings_list: list[str] = []

    # 1. Column selection (explicit)
    if selected_columns:
        missing_cols = [c for c in selected_columns if c not in df.columns]
        if missing_cols:
            raise DatasetValidationError(f"Selected column(s) not found: {missing_cols}")
        df = df[selected_columns].copy()
        transformations.append(f"Selected {len(selected_columns)} column(s): {selected_columns}")

    # 2. Safe structured row filters (never uses eval/query strings)
    for flt in filters or []:
        df, desc = _apply_safe_filter(df, flt)
        transformations.append(desc)

    # 3. Safe type conversion for candidate numeric/datetime columns
    if convert_types:
        detected = detect_semantic_column_types(df)
        for col, kind in detected.items():
            if kind == "numeric_candidate":
                converted = pd.to_numeric(df[col], errors="coerce")
                new_nans = int(converted.isna().sum() - df[col].isna().sum())
                df[col] = converted
                msg = f"Converted '{col}' to numeric."
                if new_nans > 0:
                    msg += f" ({new_nans} invalid value(s) coerced to missing)"
                    warnings_list.append(
                        f"Column '{col}' had {new_nans} non-numeric entry(ies) coerced to NaN."
                    )
                transformations.append(msg)
            elif kind == "datetime_candidate":
                converted_dt = pd.to_datetime(df[col], errors="coerce", format="mixed")
                new_nans = int(converted_dt.isna().sum() - df[col].isna().sum())
                df[col] = converted_dt
                msg = f"Converted '{col}' to datetime."
                if new_nans > 0:
                    warnings_list.append(
                        f"Column '{col}' had {new_nans} unparseable date(s) coerced to NaT."
                    )
                transformations.append(msg)

    # 4. Duplicate detection and optional removal
    dup_detected = int(df.duplicated().sum()) if len(df) > 0 else 0
    dup_removed = 0
    if remove_duplicates and dup_detected > 0:
        df = df.drop_duplicates().copy()
        dup_removed = dup_detected
        transformations.append(f"Removed {dup_removed} duplicate row(s).")

    # 5. Missing-value handling (explicit policy)
    missing_before = {str(col): int(df[col].isna().sum()) for col in df.columns}
    missing_total_before = sum(missing_before.values())
    strategy = (missing_strategy or "none").strip().lower()

    if strategy == "none":
        if missing_total_before > 0:
            warnings_list.append(
                f"{missing_total_before} missing value(s) were retained (missing_strategy='none')."
            )
    elif strategy == "drop_rows":
        before_rows = len(df)
        df = df.dropna().copy()
        dropped = before_rows - len(df)
        transformations.append(f"Dropped {dropped} row(s) containing missing values.")
    elif strategy in {"mean", "median"}:
        for col in df.columns:
            if df[col].isna().any() and pd.api.types.is_numeric_dtype(df[col]):
                non_null = df[col].dropna()
                if len(non_null) == 0:
                    warnings_list.append(f"Skipped '{strategy}' imputation for all-empty column '{col}'.")
                    continue
                stat_val = float(non_null.mean()) if strategy == "mean" else float(non_null.median())
                df[col] = df[col].fillna(stat_val)
                transformations.append(f"Imputed missing values in '{col}' using {strategy}={round(stat_val, 4)}.")
        warnings_list.append(
            f"Note: {strategy} imputation may reduce variance and alter statistical inference; verify sensitivity."
        )
    elif strategy == "mode":
        for col in df.columns:
            if df[col].isna().any():
                modes = df[col].mode(dropna=True)
                if len(modes) > 0:
                    df[col] = df[col].fillna(modes.iloc[0])
                    transformations.append(f"Imputed missing values in '{col}' using mode.")
    elif strategy == "constant":
        if fill_value is None:
            raise DatasetValidationError("fill_value is required when missing_strategy='constant'.")
        df = df.fillna(fill_value)
        transformations.append(f"Filled missing values with constant {fill_value!r}.")
    else:
        raise DatasetValidationError(
            "Unsupported missing_strategy. Use one of: none, drop_rows, mean, median, mode, constant."
        )

    missing_after = {str(col): int(df[col].isna().sum()) for col in df.columns}
    missing_handled = max(0, missing_total_before - sum(missing_after.values()))

    # 6. Optional numerical normalization (only when explicitly requested)
    if normalize_columns:
        valid_norm_cols = [c for c in normalize_columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        invalid_norm = [c for c in normalize_columns if c not in valid_norm_cols]
        if invalid_norm:
            raise DatasetValidationError(f"Normalization requires existing numeric column(s): {invalid_norm}")
        if valid_norm_cols and len(df) > 0:
            method = normalization_method.strip().lower()
            scaler = MinMaxScaler() if method == "minmax" else StandardScaler()
            non_null_mask = df[valid_norm_cols].notna().all(axis=1)
            if non_null_mask.any():
                df.loc[non_null_mask, valid_norm_cols] = scaler.fit_transform(
                    df.loc[non_null_mask, valid_norm_cols]
                )
                transformations.append(f"Applied {method} scaling to columns: {valid_norm_cols}")
                warnings_list.append(
                    "Scaling changes variable units; interpret regression coefficients in scaled units."
                )

    # 7. Optional categorical encoding (only when explicitly requested)
    if encode_categorical_columns:
        missing_enc = [c for c in encode_categorical_columns if c not in df.columns]
        if missing_enc:
            raise DatasetValidationError(f"Encoding column(s) not found: {missing_enc}")
        enc_method = encoding_method.strip().lower()
        if enc_method == "one_hot":
            df = pd.get_dummies(df, columns=encode_categorical_columns, dummy_na=False)
            transformations.append(f"One-hot encoded categorical columns: {encode_categorical_columns}")
        elif enc_method == "label":
            for col in encode_categorical_columns:
                codes, _uniques = pd.factorize(df[col], sort=True)
                df[col] = np.where(codes == -1, np.nan, codes)
            transformations.append(f"Label encoded categorical columns: {encode_categorical_columns}")
            warnings_list.append("Label encoding assigns arbitrary integers; avoid treating nominal categories as ordinal.")
        else:
            raise DatasetValidationError("Unsupported encoding_method. Use 'one_hot' or 'label'.")

    cleaned_filename = f"dataset_{dataset_id}_cleaned_{uuid4().hex[:10]}.csv"
    cleaned_path = resolve_safe_upload_path(cleaned_filename, upload_dir=upload_dir)
    df.to_csv(cleaned_path, index=False)

    final_info = inspect_dataframe(df)
    summary = {
        "original_row_count": original_info["row_count"],
        "final_row_count": final_info["row_count"],
        "original_column_count": original_info["column_count"],
        "final_column_count": final_info["column_count"],
        "missing_values_detected": original_info["missing_values"],
        "missing_values_percentages": original_info["missing_percentages"],
        "missing_values_handled": missing_handled,
        "missing_values_remaining": final_info["missing_values"],
        "duplicate_rows_detected": dup_detected,
        "duplicate_rows_removed": dup_removed,
        "transformations_performed": transformations,
        "warnings_and_limitations": warnings_list,
        "column_types_after_cleaning": final_info["column_types"],
        "cleaned_filename": cleaned_filename,
        "original_preserved": True,
    }
    return {
        "cleaned_file_path": str(cleaned_path),
        "cleaning_summary": summary,
        "cleaned_info": final_info,
    }
