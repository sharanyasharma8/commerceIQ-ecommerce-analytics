import json
from pathlib import Path

import pandas as pd
import pytest

from commerceiq.contracts import MetricContract
from commerceiq.data_access.bigquery import BigQueryReader
from commerceiq.data_loading import (
    load_local_views,
    read_frame,
    require_nonempty_views,
)
from commerceiq.quality import (
    require_finite_numeric,
    require_non_negative,
    require_non_null,
    require_unique,
    validate_date_column,
    validate_rate,
    validate_rate_matches_counts,
)

ROOT = Path(__file__).resolve().parents[2]


def test_read_csv_and_local_views():
    frame = read_frame(ROOT / "tests/fixtures/product_performance.csv")
    assert len(frame) == 8
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    loaded = load_local_views(
        ROOT / "tests/fixtures", contract, required=["product_performance"]
    )
    assert "product_performance" in loaded
    assert len(loaded["product_performance"]) == 8


def test_missing_local_file_and_unknown_contract_view_are_reported():
    contract = MetricContract(views={"missing_view": "p.d.t"}, columns={"id": "id"})
    with pytest.raises(FileNotFoundError, match="No CSV/Parquet"):
        load_local_views(ROOT / "tests/fixtures", contract)
    with pytest.raises(KeyError, match="does not define requested"):
        load_local_views(
            ROOT / "tests/fixtures",
            contract,
            required=["another_view"],
        )


def test_headerless_empty_csv_is_rejected(tmp_path):
    source = tmp_path / "empty.csv"
    source.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty file with no header"):
        read_frame(source)


def test_quality_validators_reject_bad_values_and_keep_sql_null_semantics():
    frame = pd.DataFrame(
        {
            "id": [1, 1],
            "count": [3, -1],
            "rate": [0.5, 1.2],
            "date": ["2026-01-01", "bad"],
        }
    )
    with pytest.raises(ValueError, match="duplicate"):
        require_unique(frame, ["id"])
    with pytest.raises(ValueError, match="negative"):
        require_non_negative(frame, ["count"])
    with pytest.raises(ValueError, match="finite rates"):
        validate_rate(frame, "rate")
    with pytest.raises(ValueError, match="invalid dates"):
        validate_date_column(frame, "date")
    with pytest.raises(ValueError, match="null"):
        require_non_null(pd.DataFrame({"x": [1, None]}), ["x"])

    validate_rate(pd.DataFrame({"rate": [0.25, None, 1.0]}), "rate")
    with pytest.raises(ValueError, match="finite rates"):
        validate_rate(pd.DataFrame({"rate": [0.25, "not-a-rate"]}), "rate")
    with pytest.raises(ValueError, match="finite rates"):
        validate_rate(pd.DataFrame({"rate": [0.25, None]}), "rate", allow_null=False)


def test_sql_rate_count_reconciliation_allows_stage_reach_ratio_above_one():
    frame = pd.DataFrame(
        {"cart_sessions": [11], "view_sessions": [10], "view_to_cart_rate": [1.1]}
    )
    validate_rate_matches_counts(
        frame, "cart_sessions", "view_sessions", "view_to_cart_rate"
    )
    with pytest.raises(ValueError, match="does not reconcile"):
        validate_rate_matches_counts(
            frame,
            "cart_sessions",
            "view_sessions",
            "view_to_cart_rate",
            max_rate=1.0,
        )


def test_finite_numeric_validation_does_not_assume_financial_values_are_positive():
    frame = pd.DataFrame({"revenue": [-10.0, None, 25.0]})
    require_finite_numeric(frame, ["revenue"], allow_null=True)
    with pytest.raises(ValueError, match="non-finite"):
        require_finite_numeric(pd.DataFrame({"revenue": [10.0, float("inf")]}), ["revenue"])


def test_bigquery_identifier_validation():
    with pytest.raises(ValueError, match="fully qualified"):
        BigQueryReader._validate_table("dataset.table")
    BigQueryReader._validate_table("project-1.dataset.table_1")


def test_metric_contract_resolves_project_from_environment(monkeypatch):
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    monkeypatch.delenv("BIGQUERY_PROJECT", raising=False)
    with pytest.raises(ValueError, match="YOUR_GCP_PROJECT"):
        contract.view("daily_kpis")
    monkeypatch.setenv("BIGQUERY_PROJECT", "project-1")
    assert contract.view("daily_kpis") == "project-1.commerceiq_marts.mart_daily_kpis"


def test_metric_contract_rejects_malformed_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"views": ', encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        MetricContract.from_file(path)


def test_bigquery_reader_uses_injected_client_without_credentials():
    expected = pd.DataFrame({"metric": [1]})

    class Rows:
        def to_dataframe(self):
            return expected

    class Client:
        def list_rows(self, table):
            assert table == "project.dataset.view"
            return Rows()

    result = BigQueryReader(client=Client()).read_table("project.dataset.view")
    pd.testing.assert_frame_equal(result, expected)


def test_bigquery_reader_wraps_read_errors_with_mart_context():
    class Client:
        def list_rows(self, table):
            raise PermissionError("forbidden")

    reader = BigQueryReader(client=Client())
    with pytest.raises(RuntimeError, match="Unable to read BigQuery mart"):
        reader.read_table("project.dataset.view")


def test_empty_mart_query_results_are_reported_explicitly():
    frames = {
        "daily_kpis": pd.DataFrame({"event_date": ["2021-01-01"]}),
        "funnel_performance": pd.DataFrame(),
    }
    with pytest.raises(ValueError, match="funnel_performance"):
        require_nonempty_views(frames, ["daily_kpis", "funnel_performance"])
