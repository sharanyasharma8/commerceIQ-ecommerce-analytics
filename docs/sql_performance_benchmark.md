# BigQuery staging performance benchmark

## Goal

Compare the original event-staging implementation with the partitioned,
clustered and consolidated-parameter implementation using the same source
view and the same GA4 date window. The comparison records both output parity
and BigQuery job statistics. Do not claim a speed or cost improvement until
the measured values have been captured.

## Preconditions

- The raw-source view `commerceiq_raw.ga4_events_source` must be configured
  once and left unchanged for the complete comparison.
- Choose either the direct public BigQuery source or the GCS-backed Parquet
  external table. Do not switch source mode between baseline and optimized runs.
- Use the same project, US dataset location, date range and access identity.
- Review BigQuery dry-run/bytes estimates before running the source scans.
- The baseline writes a second full copy of the staging data. Check remaining
  BigQuery Sandbox storage before running it; remove the baseline table after
  preserving the measurements and parity result if space is constrained.

## Automated run (recommended)

The repository now includes `scripts/run_staging_benchmark.py` and the manual
manual runtime workflow **BigQuery runtime acceptance**. The Python runner
selects the source mode explicitly, applies a per-query maximum-bytes-billed
setting, dry-runs the two staging builds, runs both builds with query caching
disabled, enforces the all-column parity gate, then runs the same filtered read
against each table only when parity passes. It writes
`staging_benchmark.json` and `staging_benchmark.md` with actual BigQuery job
IDs and job metrics.

For keyless CI execution, follow [the one-time GCP runtime acceptance setup](gcp_runtime_acceptance.md)
and dispatch the workflow. Choose `public` to reset the source view to the
public GA4 sample, or `gcs_snapshot` to first create and verify a new GCS
snapshot. The workflow stores the optional manifest and benchmark reports in a
downloadable Actions artifact.

The per-query cap is applied to both dry-run checks and submitted BigQuery
jobs. Dry-run estimates are not a full cost guarantee when using GCS external
tables because BigQuery may report a lower-bound estimate for federated
external-source bytes. Review actual bytes processed/billed in the report.

## Run the comparison

Run these three SQL files in order in BigQuery Studio using GoogleSQL:

1. `sql/96_performance/00_baseline_stg_events.sql` creates the original
   transformation in `commerceiq_staging.stg_events_baseline`. It uses the
   configured source view but retains the original full-row duplicate
   partition and separate nested-parameter scans.
2. `sql/10_staging/stg_events.sql` creates the optimized output in
   `commerceiq_staging.stg_events`, with event-date partitioning, clustering,
   compact fingerprint grouping and a single nested-parameter aggregation.
3. `sql/96_performance/02_staging_parity.sql` compares the two output tables
   by deterministic event ID and JSON representation of every field, including
   nested source items.

The parity result should show equal baseline and optimized row counts, zero
optimized-only rows, zero baseline-only rows and zero mismatched rows. A
nonzero result means the optimization is not accepted until investigated.

## Measure build and downstream-read performance

Run `sql/96_performance/01_staging_job_metrics.sql` after both builds. It
returns destination table, cache status, bytes processed/billed, slot time,
elapsed milliseconds and a query excerpt for jobs that reference the staging
tables.

For clustering and partition-pruning benefits, also run the same representative
filtered read against both tables, changing only the table name:

```sql
SELECT
  event_date,
  event_name,
  user_pseudo_id,
  ga_session_id,
  COUNT(*) AS event_rows
FROM `your-project.commerceiq_staging.stg_events_baseline`
WHERE event_date BETWEEN DATE '2021-01-01' AND DATE '2021-01-31'
  AND event_name IN ('purchase', 'add_to_cart')
  AND user_pseudo_id IS NOT NULL
GROUP BY event_date, event_name, user_pseudo_id, ga_session_id;
```

Repeat with `stg_events`. The metric query records both reads because their SQL
references the respective staging table.

Compare:
- Build: total bytes processed/billed, slot milliseconds and elapsed time.
- Filtered read: bytes processed/billed and elapsed time.
- Correctness: the four parity counters.
- Cache status: compare uncached runs; do not attribute cached-query results to
  a layout improvement.

Partitioning and clustering are expected to help eligible downstream filters;
they do not guarantee a faster full-table build. Fingerprint grouping and
consolidated event-parameter extraction are intended to improve the build
transformation, but the result must be established by the recorded jobs.

## Record results

Add the actual job IDs and metrics to the release notes or a new benchmark
record. Record the source mode, project location, run date, date window,
parity output and exact comparison query. Report measured deltas only, with
the baseline and optimized values alongside one another.

The SQL files and CI checks validate source structure, not BigQuery runtime
behaviour. A successful SQL job, without the parity result and job metrics,
is not a completed performance benchmark.
