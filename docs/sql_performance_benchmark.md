# BigQuery staging performance benchmark

## Purpose

Compare the original event-staging transformation with the partitioned and clustered implementation using the same public GA4 source and fixed date window. The benchmark checks every output column before comparing a representative filtered read.

No performance gain is claimed until a live BigQuery run records job IDs, bytes processed and billed, slot time, and elapsed time.

## Scope

This benchmark uses the existing public GA4 wildcard source directly. It does not create a Cloud Storage bucket, Parquet snapshot, new source dataset, or source-view abstraction. It keeps the current staging, intermediate, and marts dataset layout unchanged.

The source contract remains event grain: one row per source event, including exact duplicate source rows. Event-level revenue remains at event grain, and nested items remain in the source array. The six original v1.0 mart names and grains, additive v1.1 extension, and Power BI model are not changed by this benchmark.

## Preconditions

- Use the existing Google Cloud project and US BigQuery location.
- Confirm enough BigQuery Sandbox/table storage is available for both staging tables.
- Use the same project, principal, public source, and source window for both builds.
- Review the configured per-query bytes-billed limit before running.
- Ensure the existing commerceiq_staging dataset exists by running sql/00_setup.sql once if needed.

## Run

With Application Default Credentials configured and the optional BigQuery dependencies installed:

~~~bash
python -m pip install -e ".[bigquery]"
python scripts/run_staging_benchmark.py \
  --project commerceiq-ecommerce-analytics \
  --location US \
  --read-start-date 2021-01-01 \
  --read-end-date 2021-01-31 \
  --maximum-bytes-billed 100000000000 \
  --output-dir artifacts/bigquery-runtime
~~~

The runner dry-runs both builds first, disables query caching for all submitted jobs, creates two temporary sibling tables (`stg_events_baseline` and `stg_events_optimized_benchmark`) inside the existing staging dataset, then runs the full-row parity query. The optimized table is generated from the isolated candidate SQL; it does not replace the canonical `stg_events` table or alter the normal build wrapper. Filtered-read comparisons execute only when row counts match and both anti-join and mismatch counts are zero.

The runner writes a machine-readable JSON report and a Markdown summary containing the run parameters, preflight estimates, BigQuery job IDs, and measured job metrics.

## Manual SQL review

The comparison uses these four SQL assets:

1. `sql/96_performance/00_baseline_stg_events.sql` creates a copy of the original transformation.
2. `sql/96_performance/03_optimized_stg_events_candidate.sql` contains the isolated partitioned and clustered candidate. It is not called by the standard build wrapper.
3. `sql/96_performance/02_staging_parity.sql` compares every column by deterministic event ID, including nested source items. The optimized copy is named `stg_events_optimized_benchmark`.
4. `sql/96_performance/01_staging_job_metrics.sql` reads BigQuery job metadata for bytes processed and billed, slot milliseconds, elapsed time, and cache status.

## Authenticated BigQuery run from GitHub Actions

The repository includes a public-source-only manual workflow at `.github/workflows/bigquery-staging-benchmark.yml`. See [the runtime setup guide](bigquery_staging_benchmark_runtime.md) for the required Workload Identity Federation configuration and least-privilege BigQuery roles. After the workflow and benchmark code are merged to the default branch, run it from GitHub Actions using:

- Project: `commerceiq-ecommerce-analytics`.
- Location: `US`.
- Per-query bytes-billed limit: choose a value appropriate for the project; the workflow refuses values above 1 TB.
- Workload identity: configure the existing `cloud-runtime` environment with `CLOUD_IDENTITY_PROVIDER` and `CLOUD_SERVICE_ACCOUNT`.

The workflow authenticates through Workload Identity Federation, runs the baseline and optimized staging SQL against the public GA4 source, enforces full-row parity before filtered-read comparisons, and uploads JSON/Markdown evidence. It does not create or use a Cloud Storage bucket, Parquet snapshot, new data source, or additional infrastructure. It does create two temporary tables inside the existing staging dataset: `stg_events_baseline` and `stg_events_optimized_benchmark`.

A successful workflow run is the required evidence for output parity and live BigQuery performance. Do not merge the optimized staging model or claim a speedup until the resulting artifact shows zero row/field mismatches and contains actual job IDs, bytes processed/billed, slot time, and elapsed time. Remove both temporary tables after retaining the artifact if storage is constrained.

## Interpretation

Compare full-table build metrics separately from filtered-read metrics. Partitioning and clustering may improve eligible downstream filters; they do not guarantee a faster full-table build. Consolidated parameter extraction and duplicate grouping are hypotheses to measure, not established improvements.

Keep the candidate isolated until baseline and optimized row counts match, optimized-only and baseline-only rows are both zero, full-row mismatches are zero, and the existing SQL source validator and Python tests pass. Only then propose a separate implementation change to the canonical staging model.

Do not publish a speedup or cost reduction until measured values are available. A passing source validator, dry-run estimate, or local unit test is not runtime evidence.

The baseline and optimized benchmark tables are temporary experiment artifacts in the existing dataset, not new marts. Remove both after retaining the benchmark report if storage is constrained.
