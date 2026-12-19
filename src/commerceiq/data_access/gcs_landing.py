"""Optional versioned Cloud Storage landing for the public GA4 sample."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any, Sequence

_BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]$")
_PREFIX_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
_SNAPSHOT_RE = re.compile(r"^[A-Za-z0-9_]{1,40}$")


def _suffix(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y%m%d")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Date must use YYYY-MM-DD format: {value!r}") from exc


def build_landing_paths(
    bucket: str,
    prefix: str,
    start_date: str,
    end_date: str,
    snapshot_id: str | None = None,
) -> dict[str, str]:
    """Validate input and build a version-specific Parquet/manifest object path."""
    if not isinstance(bucket, str) or not _BUCKET_RE.fullmatch(bucket):
        raise ValueError("bucket must be a valid lowercase Cloud Storage bucket name")
    clean_prefix = prefix.strip("/") if isinstance(prefix, str) else ""
    if (
        not clean_prefix
        or not _PREFIX_RE.fullmatch(clean_prefix)
        or any(part in {"", ".", ".."} for part in clean_prefix.split("/"))
    ):
        raise ValueError("prefix must be a safe relative Cloud Storage object prefix")

    start_suffix = _suffix(start_date)
    end_suffix = _suffix(end_date)
    if start_suffix > end_suffix:
        raise ValueError("start_date must be on or before end_date")
    if snapshot_id is not None and not _SNAPSHOT_RE.fullmatch(snapshot_id):
        raise ValueError("snapshot_id must contain 1-40 letters, digits or underscores")

    object_prefix = f"{clean_prefix}/ga4/events_{start_suffix}_{end_suffix}"
    if snapshot_id:
        object_prefix = f"{object_prefix}/{snapshot_id}"
    return {
        "start_suffix": start_suffix,
        "end_suffix": end_suffix,
        "snapshot_id": snapshot_id or "",
        "object_prefix": object_prefix,
        "parquet_uri": f"gs://{bucket}/{object_prefix}/part-*.parquet",
        "manifest_uri": f"gs://{bucket}/{object_prefix}/manifest.json",
        "manifest_object": f"{object_prefix}/manifest.json",
    }


def build_export_sql(parquet_uri: str, start_suffix: str, end_suffix: str) -> str:
    """Build a bounded Parquet export preserving the nested GA4 source record."""
    if (
        not parquet_uri.startswith("gs://")
        or not parquet_uri.endswith("*.parquet")
        or parquet_uri.count("*") != 1
    ):
        raise ValueError("parquet_uri must be a wildcard Parquet URI in Cloud Storage")
    if not re.fullmatch(r"\d{8}", start_suffix) or not re.fullmatch(r"\d{8}", end_suffix):
        raise ValueError("GA4 date suffixes must contain exactly eight digits")
    if start_suffix > end_suffix:
        raise ValueError("start suffix must be on or before end suffix")
    if "'" in parquet_uri or "\\" in parquet_uri:
        raise ValueError("parquet_uri contains an unsupported character")

    return f"""EXPORT DATA OPTIONS (
  uri = '{parquet_uri}',
  format = 'PARQUET',
  compression = 'SNAPPY',
  overwrite = true
) AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record
WHERE _TABLE_SUFFIX BETWEEN '{start_suffix}' AND '{end_suffix}'"""


def land_ga4_source_to_gcs(
    *,
    project: str,
    bucket: str,
    prefix: str = "commerceiq/raw",
    start_date: str = "2020-11-01",
    end_date: str = "2021-01-31",
    location: str = "US",
    snapshot_id: str | None = None,
    maximum_bytes_billed: int | None = None,
    bigquery_client: Any | None = None,
    storage_client: Any | None = None,
) -> dict[str, Any]:
    """Export to a unique snapshot, verify it, then switch the stable raw-source view."""
    if not project or not re.fullmatch(r"[A-Za-z0-9-]+", project):
        raise ValueError("project must be a valid Google Cloud project ID")
    if maximum_bytes_billed is not None and maximum_bytes_billed <= 0:
        raise ValueError("maximum_bytes_billed must be a positive integer")
    run_snapshot_id = snapshot_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    paths = build_landing_paths(
        bucket, prefix, start_date, end_date, snapshot_id=run_snapshot_id
    )

    try:
        from google.api_core.exceptions import NotFound
        from google.cloud import bigquery, storage
    except ImportError as exc:
        raise ImportError("Cloud Storage landing requires pip install -e '.[cloud]'.") from exc

    bq = bigquery_client or bigquery.Client(project=project)
    gcs = storage_client or storage.Client(project=project)
    bucket_handle = gcs.bucket(bucket)
    bucket_handle.reload()
    if (bucket_handle.location or "").upper() != location.upper():
        raise ValueError(
            f"Bucket {bucket} is in {bucket_handle.location}; BigQuery location is {location}. "
            "Use a bucket in the same location as the CommerceIQ datasets."
        )

    dataset_id = f"{project}.commerceiq_raw"
    try:
        dataset = bq.get_dataset(dataset_id)
    except NotFound:
        dataset = bigquery.Dataset(dataset_id)
        dataset.location = location
        bq.create_dataset(dataset, exists_ok=True)
    else:
        if (dataset.location or "").upper() != location.upper():
            raise ValueError(
                f"{dataset_id} is in {dataset.location}, but the requested location is {location}"
            )

    export_sql = build_export_sql(
        paths["parquet_uri"], paths["start_suffix"], paths["end_suffix"]
    )
    export_config = (
        bigquery.QueryJobConfig(maximum_bytes_billed=maximum_bytes_billed)
        if maximum_bytes_billed is not None
        else None
    )
    if export_config is None:
        export_job = bq.query(export_sql, location=location)
    else:
        export_job = bq.query(export_sql, location=location, job_config=export_config)
    export_job.result()

    parquet_objects = [
        blob.name
        for blob in gcs.list_blobs(bucket, prefix=paths["object_prefix"])
        if blob.name.endswith(".parquet")
    ]
    if not parquet_objects:
        raise RuntimeError("BigQuery export completed but no Parquet objects were found in GCS")

    external_config = bigquery.ExternalConfig("PARQUET")
    external_config.source_uris = [paths["parquet_uri"]]
    external_config.max_bad_records = 0

    # Verify the new immutable snapshot before changing the stable table/view.
    validation_suffix = run_snapshot_id.replace("-", "_")
    validation_table_id = (
        f"{project}.commerceiq_raw.ga4_events_validation_{validation_suffix}"
    )
    validation_table = bigquery.Table(validation_table_id)
    validation_table.external_data_configuration = external_config
    validation_table.description = "Temporary validation table for a versioned GA4 GCS snapshot."
    bq.create_table(validation_table)

    try:
        count_sql = f"""SELECT
  COUNT(*) AS row_count,
  MIN(source_table_suffix) AS first_source_table_suffix,
  MAX(source_table_suffix) AS last_source_table_suffix
FROM `{validation_table_id}`
WHERE source_table_suffix BETWEEN '{paths["start_suffix"]}' AND '{paths["end_suffix"]}'"""
        if export_config is None:
            count_job = bq.query(count_sql, location=location)
        else:
            count_job = bq.query(count_sql, location=location, job_config=export_config)
        count_rows = list(count_job.result())
        if not count_rows:
            raise RuntimeError("GCS external-table verification returned no result row")
        counts = count_rows[0]
        row_count = int(counts["row_count"])
        first_suffix = counts["first_source_table_suffix"]
        last_suffix = counts["last_source_table_suffix"]
        if row_count <= 0 or first_suffix is None or last_suffix is None:
            raise RuntimeError("The GCS external table is empty or has no source-table suffixes")
        if first_suffix < paths["start_suffix"] or last_suffix > paths["end_suffix"]:
            raise RuntimeError("External-table suffixes fall outside the requested date window")
    except Exception:
        try:
            bq.delete_table(validation_table_id, not_found_ok=True)
        except Exception:
            pass
        raise

    external_table_id = f"{project}.commerceiq_raw.ga4_events_gcs"
    try:
        external_table = bq.get_table(external_table_id)
        external_table.external_data_configuration = external_config
        external_table.description = "Latest verified GA4 Parquet source snapshot in Cloud Storage."
        bq.update_table(external_table, ["external_data_configuration", "description"])
    except NotFound:
        external_table = bigquery.Table(external_table_id)
        external_table.external_data_configuration = external_config
        external_table.description = "Latest verified GA4 Parquet source snapshot in Cloud Storage."
        bq.create_table(external_table)

    source_view_id = f"{project}.commerceiq_raw.ga4_events_source"
    view_query = f"SELECT source_table_suffix, source_record FROM `{external_table_id}`"
    try:
        source_view = bq.get_table(source_view_id)
        source_view.view_query = view_query
        source_view.view_use_legacy_sql = False
        bq.update_table(source_view, ["view_query", "view_use_legacy_sql"])
    except NotFound:
        source_view = bigquery.Table(source_view_id)
        source_view.view_query = view_query
        source_view.view_use_legacy_sql = False
        bq.create_table(source_view)

    cleanup_warning = None
    try:
        bq.delete_table(validation_table_id, not_found_ok=True)
    except Exception as exc:  # The verified snapshot remains usable if cleanup is denied.
        cleanup_warning = str(exc)[:500]

    manifest: dict[str, Any] = {
        "source": "bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*",
        "snapshot_id": run_snapshot_id,
        "date_window": {
            "start": start_date,
            "end": end_date,
            "start_table_suffix": paths["start_suffix"],
            "end_table_suffix": paths["end_suffix"],
        },
        "format": "PARQUET",
        "compression": "SNAPPY",
        "gcs_uri": paths["parquet_uri"],
        "manifest_uri": paths["manifest_uri"],
        "external_table": external_table_id,
        "source_view": source_view_id,
        "row_count": row_count,
        "first_source_table_suffix": first_suffix,
        "last_source_table_suffix": last_suffix,
        "parquet_object_count": len(parquet_objects),
        "export_job_id": export_job.job_id,
        "verification_job_id": count_job.job_id,
        "bigquery_location": location,
        "bucket_location": bucket_handle.location,
        "validation_table_cleanup_warning": cleanup_warning,
    }
    bucket_handle.blob(paths["manifest_object"]).upload_from_string(
        json.dumps(manifest, indent=2, sort_keys=True),
        content_type="application/json",
    )
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Land the public GA4 sample in Cloud Storage as a versioned Parquet snapshot."
    )
    parser.add_argument("--project", default=os.getenv("BIGQUERY_PROJECT"))
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--prefix", default="commerceiq/raw")
    parser.add_argument("--start-date", default="2020-11-01")
    parser.add_argument("--end-date", default="2021-01-31")
    parser.add_argument("--location", default="US")
    parser.add_argument("--maximum-bytes-billed", type=int)
    args = parser.parse_args(argv)
    if not args.project:
        parser.error("Set BIGQUERY_PROJECT or pass --project")

    try:
        manifest = land_ga4_source_to_gcs(
            project=args.project,
            bucket=args.bucket,
            prefix=args.prefix,
            start_date=args.start_date,
            end_date=args.end_date,
            location=args.location,
            maximum_bytes_billed=args.maximum_bytes_billed,
        )
    except Exception as exc:
        print(f"Cloud Storage landing failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0
