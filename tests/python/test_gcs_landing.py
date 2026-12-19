import pytest

from commerceiq.data_access.gcs_landing import build_export_sql, build_landing_paths


def test_build_landing_paths_returns_stable_parquet_and_manifest_uris():
    paths = build_landing_paths(
        "commerceiq-raw-data", "commerceiq/raw", "2020-11-01", "2021-01-31"
    )
    assert paths["start_suffix"] == "20201101"
    assert paths["end_suffix"] == "20210131"
    assert paths["parquet_uri"] == (
        "gs://commerceiq-raw-data/commerceiq/raw/ga4/events_20201101_20210131/part-*.parquet"
    )
    assert paths["manifest_uri"].endswith("/manifest.json")


@pytest.mark.parametrize(
    ("bucket", "prefix", "start", "end"),
    [
        ("UPPERCASE", "commerceiq/raw", "2020-11-01", "2021-01-31"),
        ("valid-bucket", "../unsafe", "2020-11-01", "2021-01-31"),
        ("valid-bucket", "commerceiq//raw", "2020-11-01", "2021-01-31"),
        ("valid-bucket", "commerceiq/raw", "2021-02-01", "2021-01-31"),
        ("valid-bucket", "commerceiq/raw", "01-11-2020", "2021-01-31"),
    ],
)
def test_invalid_landing_inputs_fail_before_cloud_clients_are_created(
    bucket, prefix, start, end
):
    with pytest.raises(ValueError):
        build_landing_paths(bucket, prefix, start, end)


def test_export_query_preserves_ga4_source_rows_and_bounds_the_wildcard_scan():
    uri = "gs://commerceiq-raw-data/commerceiq/raw/ga4/events_20201101_20210131/part-*.parquet"
    sql = build_export_sql(uri, "20201101", "20210131")
    assert "EXPORT DATA OPTIONS" in sql
    assert "format = 'PARQUET'" in sql
    assert "_TABLE_SUFFIX BETWEEN '20201101' AND '20210131'" in sql
    assert "source_table_suffix" in sql
    assert "source_record AS source_record" in sql
    assert "events_*" in sql


def test_export_query_rejects_non_wildcard_or_unsafe_uris():
    with pytest.raises(ValueError, match="wildcard Parquet"):
        build_export_sql("gs://bucket/path/file.parquet", "20201101", "20210131")
    with pytest.raises(ValueError, match="unsupported character"):
        build_export_sql("gs://bucket/path/'bad/*.parquet", "20201101", "20210131")
