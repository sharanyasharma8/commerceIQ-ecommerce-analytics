from types import ModuleType, SimpleNamespace
import sys

import pytest

from commerceiq.data_access.gcs_landing import (
    build_export_sql,
    build_landing_paths,
    land_ga4_source_to_gcs,
)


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


def test_build_landing_paths_uses_a_separate_prefix_for_each_snapshot():
    first = build_landing_paths(
        "commerceiq-raw-data",
        "commerceiq/raw",
        "2020-11-01",
        "2021-01-31",
        snapshot_id="20261219T120000000000Z",
    )
    second = build_landing_paths(
        "commerceiq-raw-data",
        "commerceiq/raw",
        "2020-11-01",
        "2021-01-31",
        snapshot_id="20261219T120100000000Z",
    )
    assert first["object_prefix"] != second["object_prefix"]
    assert first["parquet_uri"].endswith(
        "/20261219T120000000000Z/part-*.parquet"
    )
    with pytest.raises(ValueError, match="snapshot_id"):
        build_landing_paths(
            "commerceiq-raw-data",
            "commerceiq/raw",
            "2020-11-01",
            "2021-01-31",
            snapshot_id="../unsafe",
        )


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


class FakeNotFound(Exception):
    pass


class FakeJob:
    def __init__(self, job_id, rows=None):
        self.job_id = job_id
        self.rows = rows or []

    def result(self):
        return self.rows


class FakeBigQuery:
    def __init__(self, row_count=42):
        self.row_count = row_count
        self.queries = []
        self.created_tables = []
        self.updated_tables = []
        self.created_datasets = []
        self.deleted_tables = []

    def get_dataset(self, dataset_id):
        return SimpleNamespace(location="US")

    def create_dataset(self, dataset, exists_ok=False):
        self.created_datasets.append((dataset, exists_ok))
        return dataset

    def query(self, sql, location, job_config=None):
        self.queries.append((sql, location, job_config))
        if sql.startswith("EXPORT DATA"):
            return FakeJob("export-job-123")
        return FakeJob(
            "verification-job-456",
            [
                {
                    "row_count": self.row_count,
                    "first_source_table_suffix": "20201101" if self.row_count else None,
                    "last_source_table_suffix": "20210131" if self.row_count else None,
                }
            ],
        )

    def get_table(self, table_id):
        raise FakeNotFound(table_id)

    def create_table(self, table):
        self.created_tables.append(table)
        return table

    def update_table(self, table, fields):
        self.updated_tables.append((table, fields))
        return table

    def delete_table(self, table_id, not_found_ok=False):
        self.deleted_tables.append((table_id, not_found_ok))


class FakeBucket:
    def __init__(self, location="US"):
        self.location = location
        self.reload_called = False
        self.uploads = []

    def reload(self):
        self.reload_called = True

    def blob(self, name):
        bucket = self

        class FakeBlob:
            def upload_from_string(self, value, content_type):
                bucket.uploads.append((name, value, content_type))

        return FakeBlob()


class FakeStorage:
    def __init__(self, bucket):
        self.bucket_handle = bucket
        self.listed = []

    def bucket(self, bucket_name):
        return self.bucket_handle

    def list_blobs(self, bucket_name, prefix):
        self.listed.append((bucket_name, prefix))
        return [SimpleNamespace(name=f"{prefix}/part-000000.parquet")]


def install_cloud_stubs(monkeypatch):
    google = ModuleType("google")
    google.__path__ = []
    api_core = ModuleType("google.api_core")
    exceptions = ModuleType("google.api_core.exceptions")
    exceptions.NotFound = FakeNotFound
    cloud = ModuleType("google.cloud")
    bigquery = ModuleType("google.cloud.bigquery")
    storage = ModuleType("google.cloud.storage")

    class Dataset:
        def __init__(self, dataset_id):
            self.dataset_id = dataset_id
            self.location = None

    class ExternalConfig:
        def __init__(self, source_format):
            self.source_format = source_format
            self.source_uris = []
            self.max_bad_records = None

    class Table:
        def __init__(self, table_id):
            self.table_id = table_id
            self.external_data_configuration = None
            self.description = None
            self.view_query = None
            self.view_use_legacy_sql = None

    bigquery.Dataset = Dataset
    bigquery.ExternalConfig = ExternalConfig
    class QueryJobConfig:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    bigquery.Table = Table
    bigquery.QueryJobConfig = QueryJobConfig
    cloud.bigquery = bigquery
    cloud.storage = storage
    google.api_core = api_core
    google.cloud = cloud

    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.api_core", api_core)
    monkeypatch.setitem(sys.modules, "google.api_core.exceptions", exceptions)
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", bigquery)
    monkeypatch.setitem(sys.modules, "google.cloud.storage", storage)


def test_landing_workflow_exports_verifies_and_switches_source_view(monkeypatch):
    install_cloud_stubs(monkeypatch)
    bq = FakeBigQuery()
    bucket = FakeBucket()
    gcs = FakeStorage(bucket)

    manifest = land_ga4_source_to_gcs(
        project="commerceiq-ecommerce-analytics",
        bucket="commerceiq-raw-data",
        prefix="commerceiq/raw",
        start_date="2020-11-01",
        end_date="2021-01-31",
        location="US",
        snapshot_id="20261219T091500000000Z",
        bigquery_client=bq,
        storage_client=gcs,
    )

    assert len(bq.queries) == 2
    assert "EXPORT DATA OPTIONS" in bq.queries[0][0]
    assert bq.queries[0][1] == "US"
    assert manifest["row_count"] == 42
    assert manifest["snapshot_id"] == "20261219T091500000000Z"
    assert manifest["gcs_uri"].endswith(
        "/20261219T091500000000Z/part-*.parquet"
    )
    assert manifest["export_job_id"] == "export-job-123"
    assert manifest["verification_job_id"] == "verification-job-456"
    assert manifest["parquet_object_count"] == 1
    assert len(bq.created_tables) == 3
    assert "ga4_events_validation_20261219T091500000000Z" in bq.created_tables[0].table_id
    assert bq.created_tables[0].external_data_configuration.source_format == "PARQUET"
    assert bq.queries[1][0].find("ga4_events_validation_") >= 0
    assert bq.created_tables[1].external_data_configuration.source_format == "PARQUET"
    assert bq.created_tables[1].table_id.endswith(".ga4_events_gcs")
    assert bq.created_tables[2].view_query.endswith(
        "`commerceiq-ecommerce-analytics.commerceiq_raw.ga4_events_gcs`"
    )
    assert bq.deleted_tables == [
        ("commerceiq-ecommerce-analytics.commerceiq_raw.ga4_events_validation_20261219T091500000000Z", True)
    ]
    assert bucket.reload_called
    assert len(bucket.uploads) == 1
    assert bucket.uploads[0][2] == "application/json"


def test_landing_workflow_fails_closed_when_external_table_is_empty(monkeypatch):
    install_cloud_stubs(monkeypatch)
    bq = FakeBigQuery(row_count=0)
    bucket = FakeBucket()
    gcs = FakeStorage(bucket)

    snapshot_id = "20261219T091600000000Z"
    with pytest.raises(RuntimeError, match="empty"):
        land_ga4_source_to_gcs(
            project="commerceiq-ecommerce-analytics",
            bucket="commerceiq-raw-data",
            snapshot_id=snapshot_id,
            bigquery_client=bq,
            storage_client=gcs,
        )

    assert len(bq.created_tables) == 1
    assert bq.deleted_tables == [
        (
            "commerceiq-ecommerce-analytics.commerceiq_raw."
            f"ga4_events_validation_{snapshot_id}",
            True,
        )
    ]
    assert not bucket.uploads


def test_landing_workflow_rejects_bucket_location_mismatch(monkeypatch):
    install_cloud_stubs(monkeypatch)
    bq = FakeBigQuery()
    bucket = FakeBucket(location="EU")
    gcs = FakeStorage(bucket)

    with pytest.raises(ValueError, match="same location"):
        land_ga4_source_to_gcs(
            project="commerceiq-ecommerce-analytics",
            bucket="commerceiq-raw-data",
            location="US",
            bigquery_client=bq,
            storage_client=gcs,
        )

    assert not bq.queries


def test_landing_workflow_applies_a_bigquery_bytes_billed_cap(monkeypatch):
    install_cloud_stubs(monkeypatch)
    bq = FakeBigQuery()
    bucket = FakeBucket()
    gcs = FakeStorage(bucket)

    land_ga4_source_to_gcs(
        project="commerceiq-ecommerce-analytics",
        bucket="commerceiq-raw-data",
        snapshot_id="20261219T091700000000Z",
        maximum_bytes_billed=50_000_000_000,
        bigquery_client=bq,
        storage_client=gcs,
    )

    assert bq.queries[0][2].maximum_bytes_billed == 50_000_000_000
    assert bq.queries[1][2].maximum_bytes_billed == 50_000_000_000


def test_landing_workflow_rejects_non_positive_bytes_billed_cap():
    with pytest.raises(ValueError, match="positive integer"):
        land_ga4_source_to_gcs(
            project="commerceiq-ecommerce-analytics",
            bucket="commerceiq-raw-data",
            maximum_bytes_billed=0,
        )
