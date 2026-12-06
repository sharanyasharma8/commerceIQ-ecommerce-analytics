"""Reusable validation helpers for curated analytical inputs."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd


def require_columns(frame: pd.DataFrame, columns: Iterable[str], frame_name: str = "input") -> None:
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{frame_name} is missing required columns: {missing}")


def require_non_null(frame: pd.DataFrame, columns: Iterable[str], frame_name: str = "input") -> None:
    require_columns(frame, columns, frame_name)
    bad = {column: int(frame[column].isna().sum()) for column in columns}
    bad = {column: count for column, count in bad.items() if count}
    if bad:
        raise ValueError(f"{frame_name} contains null values: {bad}")


def require_non_negative(
    frame: pd.DataFrame,
    columns: Iterable[str],
    frame_name: str = "input",
    *,
    allow_null: bool = False,
) -> None:
    require_columns(frame, columns, frame_name)
    invalid: dict[str, int] = {}
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        source_missing = frame[column].isna()
        non_numeric = values.isna() & ~source_missing
        bad = (values < 0) | non_numeric
        if not allow_null:
            bad = bad | source_missing
        if bad.any():
            invalid[column] = int(bad.sum())
    if invalid:
        raise ValueError(f"{frame_name} contains negative or non-numeric values: {invalid}")


def require_unique(frame: pd.DataFrame, columns: list[str], frame_name: str = "input") -> None:
    require_columns(frame, columns, frame_name)
    duplicates = int(frame.duplicated(columns).sum())
    if duplicates:
        raise ValueError(f"{frame_name} has {duplicates} duplicate rows for key {columns}")


def validate_rate(
    frame: pd.DataFrame,
    column: str,
    frame_name: str = "input",
    *,
    allow_null: bool = True,
) -> None:
    """Validate proportions while preserving source NULLs for undefined denominators.

    Account 1 uses SAFE_DIVIDE semantics: an unavailable denominator is NULL,
    not zero. Nulls are therefore accepted by default, while malformed,
    infinite, or out-of-range non-null values are rejected.
    """
    require_columns(frame, [column], frame_name)
    values = pd.to_numeric(frame[column], errors="coerce")
    source_missing = frame[column].isna()
    invalid_numeric = values.isna() & ~source_missing
    invalid_range = (~source_missing) & (
        ~np.isfinite(values.fillna(0)) | (values < 0) | (values > 1)
    )
    invalid = invalid_numeric | invalid_range
    if not allow_null:
        invalid = invalid | source_missing
    if invalid.any():
        suffix = " or NULL" if allow_null else ""
        raise ValueError(f"{frame_name}.{column} must contain finite rates in [0, 1]{suffix}")


def validate_date_column(frame: pd.DataFrame, column: str, frame_name: str = "input") -> None:
    require_columns(frame, [column], frame_name)
    parsed = pd.to_datetime(frame[column], errors="coerce", utc=True)
    if parsed.isna().any():
        raise ValueError(f"{frame_name}.{column} contains missing or invalid dates")


def validate_contract_view(
    frame: pd.DataFrame, logical_view: str, required_columns: list[str]
) -> None:
    require_columns(frame, required_columns, logical_view)