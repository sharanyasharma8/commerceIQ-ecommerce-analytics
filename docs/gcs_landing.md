# Cloud Storage raw-data landing

## Purpose

The staging model can run its GA4 staging model from either the public BigQuery wildcard
source or a Parquet snapshot stored in Cloud Storage. The default source
view remains pointed at the public sample. Each landing run exports the bounded
source window into a unique UTC-stamped snapshot folder, verifies that snapshot
through a temporary external table, updates the stable external-table reference,
and then switches the source view. Downstream staging, intermediate and mart
models do not need to change. Separate folders prevent stale Parquet shards from
a previous run being included by the external-table wildcard.

The exported record preserves the original nested GA4 row as a STRUCT and
stores the source wildcard suffix separately. Parquet uses Snappy compression.
A JSON manifest records the source window, object URI, external table, row
count, export job ID and verification job ID.

## Prerequisites

- A cloud project with BigQuery enabled.
- A Cloud Storage bucket in the same location as the BigQuery datasets (the
  default dataset location is US).
- Application Default Credentials configured for the account running the CLI.
- BigQuery permissions for the identity running the workflow: create query jobs, create/update the raw dataset's external table and view, and export the public source table.
- Cloud Storage permissions for the identity submitting the export: `storage.objects.create` and `storage.objects.delete` on the bucket. The CLI also needs `storage.buckets.get`, `storage.objects.list` and `storage.objects.create` to inspect the bucket, verify Parquet objects and upload the manifest.
- Cloud Storage read permissions for identities that query the external table: `storage.buckets.get`, `storage.objects.get` and `storage.objects.list` (the last permission is required because the external table uses a wildcard URI). Also grant the query identity permission to read the BigQuery external table and create query jobs.
- Prefer narrowly scoped custom IAM roles where appropriate. Predefined roles that include these permissions include BigQuery Job User, BigQuery Data Editor, Storage Object Admin for export, and Storage Object Viewer for external-table reads. Do not grant project-wide Owner or Editor solely for this workflow.
- Install the cloud extra: `python -m pip install -e ".[cloud]"`.
- The default export cap is 100 GB per query. Use `--maximum-bytes-billed` to set a different limit.

## Run the landing workflow

From the repository root:

```powershell
$env:BIGQUERY_PROJECT = "your-gcp-project"
gcloud auth application-default login

python scripts/land_ga4_source_to_gcs.py `
  --bucket your-us-region-bucket `
  --prefix commerceiq/raw `
  --start-date 2020-11-01 `
  --end-date 2021-01-31 `
  --location US `
  --maximum-bytes-billed 100000000000
```

The command:

1. Checks the bucket and BigQuery dataset locations.
2. Runs a bounded EXPORT DATA query against the public GA4 wildcard tables.
3. Writes Snappy-compressed Parquet objects under a unique folder:
   `gs://bucket/prefix/ga4/events_YYYYMMDD_YYYYMMDD/YYYYMMDDTHHMMSSffffffZ/`.
4. Creates a temporary Parquet external table pointing only at that snapshot.
5. Verifies the row count, source suffix range and presence of Parquet objects.
6. Updates the stable `commerceiq_raw.ga4_events_gcs` external table to the
   verified snapshot and switches `commerceiq_raw.ga4_events_source` to it.
7. Removes the temporary validation table and writes `manifest.json` beside
   the versioned Parquet files.

Each invocation gets a new snapshot ID, so a later export cannot accidentally
mix old Parquet shards with a new export when the number of output files changes.
The previous snapshot is retained and the stable source view is switched only
after the new snapshot passes its external-table verification. Configure a GCS
lifecycle rule for the snapshot prefix to expire old versions according to your
retention needs. The bucket is not automatically pruned by the CLI.

## Build from the landed data

After a successful landing run, execute `sql/99_build_all.sql` as usual.
The build script creates the raw dataset if needed and creates the default
public-source view only when it does not already exist. Therefore, an existing
GCS-backed view remains in place and `stg_events` reads the external Parquet
data through the same source-view contract.

To return to the public BigQuery source, recreate the view in BigQuery Studio:

```sql
CREATE OR REPLACE VIEW `your-gcp-project.commerceiq_raw.ga4_events_source` AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record;
```

Source-profiling scripts continue to query the public sample directly so their
schema and coverage diagnostics remain anchored to the original source. They
do not measure the landed GCS copy. The staging build is the step that consumes
the configured source view.

## Cost and data-integrity notes

- The export scans the requested public source date range and writes a second
  copy to GCS. The CLI accepts `--maximum-bytes-billed` and applies that cap to
  the export and external-table verification jobs. Review query estimates and
  storage cost before running it. The cap does not limit GCS storage charges.
- The GCS bucket and BigQuery dataset must be colocated. The CLI checks the
  location labels before starting the export.
- Each run uses a new unique snapshot folder, so it does not overwrite older
  Parquet shards. Do not manually reuse a snapshot ID or object prefix while
  Bucket Lock or Soft Delete retention policies protect existing objects. 
  retention can prevent rewrites or incur additional storage charges.
- The identity querying the external table must have access to both the
  BigQuery table and the underlying Cloud Storage objects. An external table
  is not a permission boundary around the bucket. Use a delegated table when
  delegated access when table-only access is a requirement.
- Keep the raw snapshot out of Git. The repository contains only code and
  instructions. It does not contain source records, service-account keys or
  exported Parquet.
- GCS landing is a raw-source transport option, not evidence of production
  ingestion or live customer data.
- Each successful run retains a separate versioned snapshot and manifest.
  Configure a bucket lifecycle policy to control storage growth after deciding
  how long old snapshots should remain available.
- The manifest is operational lineage metadata. Preserve it with the Parquet
  snapshot when using the export for a reproducible rebuild.
