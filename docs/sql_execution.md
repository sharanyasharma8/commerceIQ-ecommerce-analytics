# SQL setup and execution

## Prerequisites

- A Google Cloud project with BigQuery enabled and permission to create datasets/tables.
- Permission to query the public BigQuery sample dataset.
- BigQuery Standard SQL enabled in the query editor.
- Output datasets created in the same BigQuery location as the public source dataset.

The raw source is public and is not copied into this repository. Do not commit service-account JSON files, access tokens, local credentials, or downloaded raw data.

## Configure the target project

All destination table references use the identifier placeholder YOUR_GCP_PROJECT. Replace that exact token in every SQL file with the GCP project ID that will own the output datasets. Do not change the public source reference or source date suffix range unless the source audit, contract, and all reconciliation tests are updated together.

Run sql/00_setup.sql to create commerceiq_staging, commerceiq_intermediate, and commerceiq_marts.

## Cost controls

1. Run the metadata-only schema inventory and required-source-field check first; they read INFORMATION_SCHEMA, not event payload rows.
2. Profiling and model SQL filters _TABLE_SUFFIX between 20201101 and 20210131. Keep this predicate in every raw source query.
3. Use BigQuery's query validator or dry-run/bytes-processed estimate before executing full profiling, staging, or reconciliation queries.
4. Run each profile once and save result exports for the source audit. Avoid repeatedly scanning the wildcard source for single-field questions; combine field coverage into the provided profiling queries.
5. The exact duplicate and parameter duplicate diagnostics serialize source rows and may process more bytes than simple counts. Run them only when needed and review the estimate first.

## Build order

Run with Standard SQL in the following order:

1. **Source profiling:** execute sql/00_profiling/00_schema_inventory.sql, then 01_event_inventory.sql, 02_identifier_coverage.sql, 03_nested_parameter_item_coverage.sql, and 04_source_duplicate_rows.sql. Execute sql/90_tests/19_required_source_field_schema.sql as a schema gate. Do not build if a referenced source field is absent; reconcile the SQL to the live schema first.
2. **Event staging:** execute sql/10_staging/stg_events.sql.
3. **Item staging:** execute sql/10_staging/stg_item_events.sql.
4. **Intermediate entities:** execute int_sessions.sql and int_transactions.sql. Then execute int_transaction_items.sql, int_customer_purchases.sql, and dim_products.sql. The transaction-item model depends on transactions and item staging; the customer rollup depends on transactions; the product dimension depends on item staging.
5. **Six analytical marts:** execute all six files in sql/30_marts/. Each is a CREATE OR REPLACE TABLE build and may be rerun.
6. **Synthetic regression fixture:** execute sql/95_fixtures/fixture_event_item_grain.sql. This fixture tests the event/item revenue-grain hazard and is not a source-data validation.
7. **Data-quality suite:** execute each query in sql/90_tests/ in numeric order. Investigate all FAIL rows and document WARN/REVIEW results. Execute the independent source-to-transaction-to-daily revenue reconciliation after the marts exist.

## Model dependencies

- stg_events: raw source only.
- stg_item_events: stg_events.
- int_sessions: stg_events.
- int_transactions: stg_events.
- int_transaction_items: int_transactions + stg_item_events.
- int_customer_purchases: int_transactions.
- dim_products: stg_item_events.
- mart_daily_kpis: stg_events + int_sessions + int_transactions.
- mart_funnel_performance: int_sessions.
- mart_product_performance: dim_products + stg_item_events + int_transaction_items.
- mart_customer_cohorts: int_customer_purchases + int_transactions.
- mart_customer_rfm: int_customer_purchases + stg_events.
- mart_device_performance: int_sessions + int_transactions.

## Output datasets and consumers

All six consumer-facing mart names, types, grains, and metric definitions are frozen in docs/data_contract.md v1.0. Python and Power BI implementations should consume those exact columns. Upstream model fields are described in docs/data_dictionary.md.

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
