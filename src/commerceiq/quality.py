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



def validate_rate_matches_counts(
    frame: pd.DataFrame,
    numerator: str,
    denominator: str,
    rate: str,
    frame_name: str = "input",
    tolerance: float = 0.0002,
    max_rate: float | None = None,
) -> None:
    """Check a SQL-published ratio against its counts without changing the source value.

    Stage-reach ratios may exceed one because the stage session sets are not
    guaranteed to be nested. Set max_rate=1 only for a true subset measure.
    """
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Rate reconciliation tolerance must be finite and non-negative")
    if max_rate is not None and (
        not np.isfinite(max_rate) or max_rate < 0
    ):
        raise ValueError("max_rate must be finite and non-negative when supplied")

    require_non_null(frame, [numerator, denominator], frame_name)
    require_non_negative(frame, [numerator, denominator], frame_name)
    require_finite_numeric(frame, [rate], frame_name, allow_null=True)

    numerator_values = pd.to_numeric(frame[numerator], errors="coerce")
    denominator_values = pd.to_numeric(frame[denominator], errors="coerce")
    source_rates = pd.to_numeric(frame[rate], errors="coerce")
    has_denominator = denominator_values > 0
    expected_rates = numerator_values.div(denominator_values.where(has_denominator))
    difference = (source_rates - expected_rates).abs()

    mismatches = (
        (source_rates.notna() & (source_rates < 0))
        | (has_denominator & (source_rates.isna() | (difference > tolerance)))
        | (~has_denominator & source_rates.notna())
        | ((~has_denominator) & (numerator_values > 0))
    )
    if max_rate is not None:
        mismatches = mismatches | (has_denominator & (expected_rates > max_rate))
    if mismatches.any():
        raise ValueError(
            f"{frame_name}.{rate} does not reconcile with {numerator}/{denominator} "
            f"within {tolerance}; mismatched rows: {int(mismatches.sum())}"
        )


def validate_contract_view(
    frame: pd.DataFrame, logical_view: str, required_columns: list[str]
) -> None:
    require_columns(frame, required_columns, logical_view)
