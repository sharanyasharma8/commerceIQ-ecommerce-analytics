"""Reusable validation helpers for canonical analytical mart inputs."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd


def require_columns(frame: pd.DataFrame, columns: Iterable[str], frame_name: str = "input") -> None:
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{frame_name} is missing required columns: {missing}")


def require_nonempty(frame: pd.DataFrame, frame_name: str = "input") -> None:
    if frame.empty:
        raise ValueError(f"{frame_name} contains no rows")


def require_non_null(frame: pd.DataFrame, columns: Iterable[str], frame_name: str = "input") -> None:
    require_columns(frame, columns, frame_name)
    bad = {column: int(frame[column].isna().sum()) for column in columns}
    bad = {column: count for column, count in bad.items() if count}
    if bad:
        raise ValueError(f"{frame_name} contains null values: {bad}")


def require_finite_numeric(
    frame: pd.DataFrame,
    columns: Iterable[str],
    frame_name: str = "input",
    *,
    allow_null: bool = False,
) -> None:
    """Validate numeric/finite source values without assuming their sign."""
    require_columns(frame, columns, frame_name)
    invalid: dict[str, int] = {}
    for column in columns:
        raw = frame[column]
        values = pd.to_numeric(raw, errors="coerce")
        missing = raw.isna()
        bad = (values.isna() & ~missing) | (values.notna() & ~np.isfinite(values))
        if not allow_null:
            bad = bad | missing
        if bad.any():
            invalid[column] = int(bad.sum())
    if invalid:
        raise ValueError(f"{frame_name} contains missing, non-finite, or non-numeric values: {invalid}")


def require_non_negative(
    frame: pd.DataFrame,
    columns: Iterable[str],
    frame_name: str = "input",
    *,
    allow_null: bool = False,
) -> None:
    require_finite_numeric(frame, columns, frame_name, allow_null=allow_null)
    invalid: dict[str, int] = {}
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        bad = values < 0
        if bad.any():
            invalid[column] = int(bad.sum())
    if invalid:
        raise ValueError(f"{frame_name} contains negative values: {invalid}")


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
    """Validate proportions while preserving SQL SAFE_DIVIDE NULLs."""
    require_columns(frame, [column], frame_name)
    values = pd.to_numeric(frame[column], errors="coerce")
    source_missing = frame[column].isna()
    invalid_numeric = values.isna() & ~source_missing
    invalid_nonfinite = (~source_missing) & ~np.isfinite(values.fillna(0))
    invalid_range = (~source_missing) & ((values < 0) | (values > 1))
    invalid = invalid_numeric | invalid_nonfinite | invalid_range
    if not allow_null:
        invalid = invalid | source_missing
    if invalid.any():
        raise ValueError(f"{frame_name}.{column} must contain finite rates in [0, 1]")


def validate_date_column(frame: pd.DataFrame, column: str, frame_name: str = "input") -> None:
    require_columns(frame, [column], frame_name)
    parsed = pd.to_datetime(frame[column], errors="coerce", utc=True)
    if parsed.isna().any():
        raise ValueError(f"{frame_name}.{column} contains missing or invalid dates")


def validate_contract_view(
    frame: pd.DataFrame, logical_view: str, required_columns: list[str]
) -> None:
    require_columns(frame, required_columns, logical_view)
