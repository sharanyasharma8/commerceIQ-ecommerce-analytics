from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from commerceiq.benchmarking.staging import (
    _benchmark_staging_sql,
    _parity_passed,
    _parity_values,
    _read_sql,
    _validate_date,
    _validate_project,
)


def test_project_validation_accepts_standard_project_id() -> None:
    _validate_project("commerceiq-ecommerce-analytics")


@pytest.mark.parametrize(
    "project",
    ["", "bad project", "project_with_underscores", "a" * 31],
)
def test_project_validation_rejects_invalid_project_id(project: str) -> None:
    with pytest.raises(ValueError):
        _validate_project(project)


def test_date_validation_returns_date() -> None:
    assert _validate_date("2021-01-31", "end_date") == date(2021, 1, 31)


def test_date_validation_rejects_non_iso_date() -> None:
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        _validate_date("31-01-2021", "end_date")


def test_sql_reader_replaces_project_placeholder(tmp_path: Path) -> None:
    sql_file = tmp_path / "benchmark.sql"
    sql_file.write_text(
        "SELECT * FROM `YOUR_GCP_PROJECT.dataset.table`",
        encoding="utf-8",
    )

    assert _read_sql(tmp_path, "benchmark.sql", "commerceiq-project") == (
        "SELECT * FROM `commerceiq-project.dataset.table`"
    )


def test_parity_gate_requires_exact_row_and_field_equality() -> None:
    matched = {
        "baseline_row_count": 10,
        "optimized_row_count": 10,
        "optimized_only_rows": 0,
        "baseline_only_rows": 0,
        "mismatched_rows": 0,
    }
    assert _parity_passed(matched)
    assert not _parity_passed({**matched, "mismatched_rows": 1})
    assert not _parity_passed({**matched, "baseline_row_count": 9})


def test_parity_values_normalize_null_counters_to_zero() -> None:
    class Row:
        def __getitem__(self, key: str) -> int | None:
            values = {
                "baseline_row_count": 4,
                "optimized_row_count": 4,
                "optimized_only_rows": None,
                "baseline_only_rows": 0,
                "mismatched_rows": None,
            }
            return values[key]

    assert _parity_values([Row()]) == {
        "baseline_row_count": 4,
        "optimized_row_count": 4,
        "optimized_only_rows": 0,
        "baseline_only_rows": 0,
        "mismatched_rows": 0,
    }


def test_benchmark_candidate_targets_sibling_not_canonical() -> None:
    candidate = (
        "CREATE OR REPLACE TABLE "
        "`commerceiq-project.commerceiq_staging.stg_events_optimized_benchmark` AS SELECT 1"
    )
    safe_sql = _benchmark_staging_sql(candidate, "commerceiq-project")
    assert safe_sql == candidate
    assert "`commerceiq-project.commerceiq_staging.stg_events`" not in safe_sql


def test_benchmark_candidate_rejects_canonical_table_target() -> None:
    unsafe = (
        "CREATE OR REPLACE TABLE "
        "`commerceiq-project.commerceiq_staging.stg_events` AS SELECT 1"
    )
    with pytest.raises(ValueError, match="must not target the canonical"):
        _benchmark_staging_sql(unsafe, "commerceiq-project")


def test_benchmark_candidate_rejects_unexpected_sql() -> None:
    with pytest.raises(ValueError, match="does not target the benchmark table"):
        _benchmark_staging_sql("SELECT 1", "commerceiq-project")
