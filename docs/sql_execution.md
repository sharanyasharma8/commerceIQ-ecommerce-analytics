# BigQuery SQL execution

## Prerequisites

- A Google Cloud project with BigQuery enabled and permission to create datasets/tables.
- Permission to query the public BigQuery sample dataset.
- BigQuery Standard SQL enabled in the query editor.
- Output datasets created in the same BigQuery location as the public source dataset.
- For the optional GCS path, a Cloud Storage bucket in that same location and the required BigQuery/GCS permissions.

The raw source is public and is not copied into this repository. The default raw-source view reads the public wildcard tables directly; an optional workflow can land the same source window as Parquet in Cloud Storage. Do not commit service identity JSON files, access tokens, local credentials, or downloaded raw data.

## Configure the target project

The three one-run scripts are already configured for the current project, `commerceiq-ecommerce-analytics`:

- `sql/97_profile_all.sql` reads the public source tables and does not write to a project dataset.
- `commerceiq_raw.ga4_events_source` defaults to a view over the public GA4 tables. Run `scripts/land_ga4_source_to_gcs.py` to switch it to a verified GCS-backed Parquet external table before building.
- `sql/99_build_all.sql` creates the three output datasets and builds all 15 warehouse models: two staging tables, six intermediate tables and seven marts.
- `sql/98_validate_all.sql` checks the existing staging, intermediate and mart tables.

For this configured project, do not replace the project ID in those one-run scripts.

When using a different GCP project:

1. Replace `YOUR_GCP_PROJECT` in `sql/00_setup.sql` and in the standalone model and test files that contain that placeholder.
2. Replace `commerceiq-ecommerce-analytics` with the destination project ID in the combined build and validation scripts, `sql/99_build_all.sql` and `sql/98_validate_all.sql`.
3. Keep the public source reference and the fixed source date range unchanged unless the source audit, contract and reconciliation tests are updated together.

Run `sql/00_setup.sql` only when executing the modular model files individually. The combined build script creates the datasets itself.

## Optional Cloud Storage landing

For a reproducible raw-data landing layer, follow [docs/gcs_landing.md](gcs_landing.md).
Each CLI run exports the fixed GA4 window to Snappy Parquet under a unique UTC
snapshot folder, verifies it through a temporary external table, then updates
`commerceiq_raw.ga4_events_gcs` and switches
`commerceiq_raw.ga4_events_source` only after verification. Older snapshot
folders remain available until removed by a configured GCS lifecycle policy.
The standard staging build consumes the latest verified snapshot without
changing the remaining SQL models. The profiler continues to inspect the
original public source independently.

## SQL performance controls

The event staging table is partitioned by `event_date` and clustered by
`event_name`, `user_pseudo_id` and `ga_session_id`. Exact duplicates are
grouped on a compact SHA-256 fingerprint before event-parameter extraction;
the required GA4 parameters are aggregated in one correlated scan. These
changes are designed to reduce duplicate-grouping shuffle width, avoid repeated
array scans and support partition pruning and clustered filters.

For a reproducible baseline-versus-optimized run, follow
[docs/sql_performance_benchmark.md](sql_performance_benchmark.md). It includes
a separate baseline table, an all-column parity check and representative
filtered reads. Inspect job statistics with
`sql/96_performance/01_staging_job_metrics.sql`; record bytes processed/billed,
slot time and duration. Static SQL checks do not establish a measured gain.

## Cost controls

1. Run the metadata-only schema inventory and required-source-field check first; they read INFORMATION_SCHEMA, not event payload rows.
2. Profiling and model SQL filters _TABLE_SUFFIX between 20201101 and 20210131. Keep this predicate in every raw source query.
3. Use BigQuery's query validator or dry-run/bytes-processed estimate before executing full profiling, staging, or reconciliation queries.
4. Run each profile once and save result exports for the source audit. Avoid repeatedly scanning the wildcard source for single-field questions; combine field coverage into the provided profiling queries.
5. The exact duplicate and parameter duplicate diagnostics serialize source rows and may process more bytes than simple counts. Run them only when needed and review the estimate first.
6. The GCS export creates a second copy of the source window. Review the export query estimate and bucket storage cost before starting the landing workflow.

## One-run build for the current CommerceIQ project

For the portfolio project configured in Google Cloud project `commerceiq-ecommerce-analytics`, use `sql/99_build_all.sql` as the primary build entry point. It creates the three project datasets in the US location and builds the two staging tables, six intermediate tables, and seven marts in dependency order. The six original marts remain the frozen v1.0 contract; the seventh is the additive v1.1 funnel-segmentation mart. The project ID is already filled in; no global find-and-replace is required.

Open the file in BigQuery Studio, select the full script, and run it once using GoogleSQL. The script uses `CREATE OR REPLACE TABLE` and is safe to rerun. It creates the raw, staging, intermediate and marts datasets, then creates the public-source view only if it does not already exist. A GCS-backed view created by the landing CLI is therefore preserved. Do not run the individual model files as well unless you are debugging a specific model. The modular SQL files remain the source definitions; update the one-run script whenever those definitions change.

Sandbox limits: BigQuery Sandbox does not require a credit card or paid billing, but it has a lifetime 10 GiB storage limit, a 1 TiB monthly query-processing allowance, and a default 60-day expiration for tables. The seven marts and intermediate outputs are temporary portfolio data under those limits. Do not click Upgrade or enable billing merely to run this project. If the Sandbox reports a storage or unsupported-feature limit, stop rather than enabling paid billing; capture the exact error and use it to choose a no-cost alternative.

## One-run BigQuery scripts

For the current configured project `commerceiq-ecommerce-analytics`, `sql/99_build_all.sql` creates the three output datasets and builds all 15 staging/intermediate/mart tables in one GoogleSQL script. `sql/98_validate_all.sql` runs the fixture and all 25 SQL test queries as separate result sets. Both scripts target the project name embedded in their table references; replace every occurrence of that project ID before running them in another project. Review each returned result set, not only the overall query-completed status. The modular files below remain the maintainable model definitions and are suitable for independently rerunning individual stages.

## Final validation of existing tables

The original 13 model tables were previously materialized in the configured project. The two additive funnel-segmentation tables are created separately by the focused extension script. For the final quality pass, do not rerun the full build script. First run the source profiler to inspect actual field availability and coverage. Then run the focused extension build, followed by the validation batch in BigQuery Studio with GoogleSQL and project `commerceiq-ecommerce-analytics` selected:

1. `sql/97_profile_all.sql`: one multi-statement script containing six source profiler modules. The new category/acquisition profiler returns two result sets, so review all seven result sets.
2. `sql/99_build_funnel_segment_performance.sql`: create only the new session-category bridge and funnel-segment mart.
3. `sql/98_validate_all.sql`: one multi-statement script containing the regression fixture and all 25 checks. Review every returned result set in the All results panel.

Keep the BigQuery location aligned with the existing US datasets. Review the bytes-processed estimate for the two source-reconciliation checks in the validation batch. If the Sandbox reports a quota, storage, or unsupported-feature error, stop and record the exact error rather than enabling paid billing.

For the release record, capture each query job ID; source event/item counts; identifier coverage; canonical transaction counts; source, transaction, and daily-mart revenue totals and differences; session/transaction key-set differences; item parent/offset results; six mart key-uniqueness outputs; live 66-column schema output; and cohort/RFM cutoff results. Record the actual result rows and classify them as PASS, FAIL, WARN, REVIEW, or UNAVAILABLE in `docs/data_quality_report.md`. An overall “Query completed” message is not data-quality acceptance.


## Focused funnel-segmentation extension

The original 13 warehouse tables may remain materialized. To add the category/device/first-user funnel segmentation without rebuilding those tables, run `sql/99_build_funnel_segment_performance.sql` in BigQuery Studio with GoogleSQL, project `commerceiq-ecommerce-analytics`, and the existing US dataset location. This focused script creates only:

1. `commerceiq_intermediate.int_session_funnel_segments`
2. `commerceiq_marts.mart_funnel_segment_performance`

It depends on the already-materialized `stg_events`, `stg_item_events`, and `int_sessions` tables. The full `sql/99_build_all.sql` entry point also contains the two additive models for a clean full build, but it is not needed for this extension run.

The segment mart uses primary `items.item_category` and explicitly named first-user source/medium dimensions. It does not claim session attribution. Run the six-module source profiler and the 25-check validation batch after the focused build. Inspect each output and preserve the actual BigQuery job IDs. The new validation checks 21 through 25 cover the extension schema, segment grain, category/null preservation, metric and acquisition coverage, and reconciliation with the original general funnel.

## Build order

Run with Standard SQL in the following order:

1. Source profiling: execute sql/00_profiling/00_schema_inventory.sql, then 01_event_inventory.sql, 02_identifier_coverage.sql, 03_nested_parameter_item_coverage.sql, 04_source_duplicate_rows.sql, and 05_funnel_segment_source_coverage.sql. Execute sql/90_tests/19_required_source_field_schema.sql as a schema gate. Do not build if a referenced source field is absent; reconcile the SQL to the live schema first.
2. Event staging: execute sql/10_staging/stg_events.sql.
3. Item staging: execute sql/10_staging/stg_item_events.sql.
4. Intermediate entities: execute int_sessions.sql and int_transactions.sql. Then execute int_transaction_items.sql, int_customer_purchases.sql, dim_products.sql, and int_session_funnel_segments.sql. The session-category bridge depends on sessions, event staging, and item staging; the transaction-item model depends on transactions and item staging; the customer rollup depends on transactions; the product dimension depends on item staging.
5. Seven analytical marts: execute the six original files in sql/30_marts/ and the additive mart_funnel_segment_performance.sql. The latter depends on the new session-category bridge.
6. Synthetic regression fixture: execute sql/95_fixtures/fixture_event_item_grain.sql. This fixture tests the event/item revenue-grain hazard and is not a source-data validation.
7. Data-quality suite: execute each query in sql/90_tests/ in numeric order. Investigate all FAIL rows and document WARN/REVIEW results. Execute the independent source-to-transaction-to-daily revenue reconciliation after the marts exist.

## Model dependencies

- stg_events: raw source only.
- stg_item_events: stg_events.
- int_sessions: stg_events.
- int_session_funnel_segments: int_sessions + stg_events + stg_item_events.
- int_transactions: stg_events.
- int_transaction_items: int_transactions + stg_item_events.
- int_customer_purchases: int_transactions.
- dim_products: stg_item_events.
- mart_daily_kpis: stg_events + int_sessions + int_transactions.
- mart_funnel_performance: int_sessions.
- mart_funnel_segment_performance: int_session_funnel_segments.
- mart_product_performance: dim_products + stg_item_events + int_transaction_items.
- mart_customer_cohorts: int_customer_purchases + int_transactions.
- mart_customer_rfm: int_customer_purchases + stg_events.
- mart_device_performance: int_sessions + int_transactions.

## Output datasets and consumers

The six original consumer-facing marts remain frozen in docs/data_contract.md v1.0 with 66 columns. The additive mart_funnel_segment_performance table is documented separately as extension v1.1 with 14 columns. The original Python and Power BI consumers retain their existing v1.0 schemas. Upstream model fields are described in docs/data_dictionary.md.

## One-run data-quality validation

After `sql/99_build_all.sql` completes successfully, execute the complete `sql/98_validate_all.sql` file in BigQuery Studio as one GoogleSQL multi-statement script. It is configured for project `commerceiq-ecommerce-analytics`, runs the event/item regression fixture, and then executes all 25 numbered checks in order.

BigQuery's All results panel will contain separate result sets for the checks that return rows. Interpret them according to each query's documented semantics:
- `FAIL` rows/statuses require investigation.
- `WARN` indicates data-quality limitations (for example, missing identifiers or ambiguous event ordering) and should be recorded, not silently converted to PASS.
- `REVIEW` indicates item/order revenue differences that are diagnostic rather than automatically a failure.
- Exception-only checks (duplicate transaction IDs, invalid cohort rows, exact schema differences, and required source-field gaps) passing with no returned rows is the expected clean outcome.
- The regression fixture uses `ASSERT`; successful completion without an assertion error means the event/item revenue-grain behavior passed.

The validation batch includes two source-reconciliation checks that read the three-month public GA4 source range. Review the bytes-processed estimate before running. If Sandbox reports a quota or storage error, stop and record the exact message; do not upgrade billing just to force the run.

After the batch finishes, record the real BigQuery job ID(s), output row counts, PASS/FAIL/WARN/REVIEW observations, source-to-model revenue deltas, and any exception rows in `docs/data_quality_report.md`. Never mark warning-bearing checks as unconditional PASS.

## Execution and limitations

- Date fields preserve the GA4 property's event_date calendar; event_timestamp is a UTC received timestamp.
- Session identity is the pair user_pseudo_id and ga_session_id. Missing identifiers do not create sessions.
- Transaction ID duplication is diagnosed; the earliest received purchase event is canonical for aggregation.
- Gross purchase revenue is not net of refunds. Refund values are retained for QA but not subtracted from the revenue mart.
- Item-level and order-level revenue are reported separately. A mismatch is a diagnostic unless a specific business reconciliation rule is agreed.
- Funnel rates are session reach ratios, not sequential transition probabilities. Equal event timestamps are ambiguous in this sample.
- Cohort membership is based on first purchase observed within the three-month sample. January cohorts have limited future observation.
- RFM is raw historical sample-window R/F/M; no score bands are included.
- The source is obfuscated and may contain placeholder dimensions and incomplete fields. Do not compare its values directly with a live Analytics property.

## Runtime sign-off

After execution, populate docs/data_quality_report.md with the actual job date, row counts, key coverage, reconciliation deltas, and test outcomes. Link to or preserve BigQuery query job IDs. Never mark a check PASS merely because its SQL file exists.
