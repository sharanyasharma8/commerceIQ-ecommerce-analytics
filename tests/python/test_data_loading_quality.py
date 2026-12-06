from pathlib import Path

import pandas as pd
import pytest

from commerceiq.contracts import MetricContract
from commerceiq.data_access.bigquery import BigQueryReader
from commerceiq.data_loading import load_local_views, read_frame
from commerceiq.quality import (
    require_non_negative,
    require_non_null,
    require_unique,
    validate_date_column,
    validate_rate,
)

ROOT = Path(__file__).resolve().parents[2]


def test_read_csv_and_local_views():
    frame = read_frame(ROOT / "tests/fixtures/product_performance.csv")
    assert len(frame) == 8
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    loaded = load_local_views(ROOT / "tests/fixtures", contract, required=["product_performance"])
    assert "product_performance" in loaded
    assert len(loaded["product_performance"]) == 8


def test_missing_local_file_is_reported():
    contract = MetricContract(views={"missing_view": "p.d.t"}, columns={})
    with pytest.raises(FileNotFoundError, match="No CSV/Parquet"):
        load_local_views(ROOT / "tests/fixtures", contract)


def test_quality_validators_reject_bad_values():
    frame = pd.DataFrame({"id": [1, 1], "count": [3, -1], "rate": [0.5, 1.2], "date": ["2026-01-01", "bad"]})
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


def test_bigquery_identifier_validation():
    with pytest.raises(ValueError, match="fully qualified"):
        BigQueryReader._validate_table("dataset.table")
    BigQueryReader._validate_table("project_1.dataset.table_1")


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


def test_rate_validator_preserves_source_null_but_rejects_malformed_values():
    # SAFE_DIVIDE can produce NULL when a source denominator is unavailable.
    validate_rate(pd.DataFrame({"rate": [0.25, None, 1.0]}), "rate")
    with pytest.raises(ValueError, match="finite rates"):
        validate_rate(pd.DataFrame({"rate": [0.25, "not-a-rate"]}), "rate")
    with pytest.raises(ValueError, match="finite rates"):
        validate_rate(pd.DataFrame({"rate": [0.25, None]}), "rate", allow_null=False)