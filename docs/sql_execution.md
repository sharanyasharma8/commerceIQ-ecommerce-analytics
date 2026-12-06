# SQL setup and execution

## Prerequisites

- A Google Cloud project with BigQuery enabled.
- Permission to create datasets/tables in that project and query the public source dataset.
- BigQuery Standard SQL.
- Output datasets created in the same BigQuery location as the source dataset.

The source is public and is not copied into this repository. Do not commit credentials, downloaded source tables, or local service-account files.

## Configure the target project

All warehouse SQL uses the valid identifier placeholder `YOUR_GCP_PROJECT`. Replace that exact token in every `.sql` file with the GCP project ID that will own the output datasets. Keep the public source reference unchanged.

Create the output datasets by running `sql/00_setup.sql`.

## Execution order

Run the scripts in this order. Each model is a `CREATE OR REPLACE TABLE` build and can be rerun.

1. **Profile the source:** run all scripts in `sql/00_profiling/` in numeric order. Review the live column-field inventory before building the models. Profiling queries scan source rows except the metadata-only schema inventory; check BigQuery bytes-processed estimates.
2. **Stage source events:** run `sql/10_staging/stg_events.sql`.
3. **Flatten items:** run `sql/10_staging/stg_item_events.sql`.
4. **Build intermediate models:** run `int_sessions.sql`, `int_transactions.sql`, `int_transaction_items.sql`, `int_customer_purchases.sql`, and `dim_products.sql` in `sql/20_intermediate/`. The transaction-item model depends on both transactions and staged items.
5. **Build marts:** run all six SQL files in `sql/30_marts/`.
6. **Run tests:** execute `sql/95_fixtures/fixture_event_item_grain.sql`, then every query in `sql/90_tests/`. Investigate all FAIL rows and document WARN results in `docs/data_quality_report.md`.

## Source window

The source SQL filters table suffixes from `20201101` through `20210131`, consistent with the published dataset window. Keep the suffix predicate aligned in source reconciliation tests if you deliberately change the date range. If changed, update the source audit, snapshot semantics, and downstream comparison window too.

## Output tables

- `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
- `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
- `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
- `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions`
- `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transaction_items`
- `YOUR_GCP_PROJECT.commerceiq_intermediate.int_customer_purchases`
- `YOUR_GCP_PROJECT.commerceiq_intermediate.dim_products`
- Six tables in `YOUR_GCP_PROJECT.commerceiq_marts`, as specified by [the data contract](data_contract.md).

## Execution notes

- The live schema inventory is authoritative. If a source field referenced by staging is absent, update staging and the data contract before proceeding; do not substitute an assumed GA4 field.
- The source window is historical. RFM `snapshot_date` is the maximum observed source event date, not today's date.
- The item table is intentionally one row per item position. Do not sum event-level revenue after joining it to events.
- The transaction model keeps one earliest purchase event per transaction ID. Duplicate IDs are surfaced by the DQ suite.
- The `traffic_source` fields used here represent first-user acquisition dimensions, not session-attributed source/medium/campaign.
- The sample is obfuscated. It may contain placeholder dimensions and incomplete fields, and its metrics must not be compared directly with a live analytics property.
