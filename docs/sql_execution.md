# BigQuery execution guide

This guide covers the warehouse build, source profiling and data-quality validation for the public GA4 ecommerce sample.

## Requirements

- A Google Cloud project with BigQuery enabled. BigQuery Sandbox can be used for supported queries without adding a billing method.
- Access to the public source dataset `bigquery-public-data.ga4_obfuscated_sample_ecommerce`.
- Permission to create BigQuery query jobs and create tables in the destination datasets.
- BigQuery Studio with GoogleSQL selected.

The configured project is `commerceiq-ecommerce-analytics`. The combined build and profiling scripts use this project ID. If a different project is required, update the project ID in the combined scripts before execution. The modular model files use the `YOUR_GCP_PROJECT` placeholder.

## Build the warehouse

1. Open BigQuery Studio and select project `commerceiq-ecommerce-analytics`.
2. Open `sql/99_build_all.sql`.
3. Select the entire script and execute it with GoogleSQL.
4. Confirm all statements finish successfully and inspect the Explorer for the three datasets.

The script creates:
- `commerceiq_staging`
- `commerceiq_intermediate`
- `commerceiq_marts`

It then builds 13 tables in dependency order: two staging tables, five intermediate models and six analytical marts.

The build completed successfully in BigQuery Sandbox on 6 December 2026 with 16 successful statements. This is execution evidence for the build. It is not a data-quality sign-off.

## Profile the source

Run the complete `sql/97_profile_all.sql` script after the warehouse build. It contains five profiling queries:

1. Live source schema inventory.
2. Event names, counts and date coverage.
3. User, session, transaction, device, acquisition and revenue coverage.
4. Event-parameter and item-field value coverage.
5. Exact duplicate source-row diagnostics.

Review query estimates before execution. The queries read the public source over the documented three-month window. Save their result sets and record observed values in `docs/source_audit.md` and `docs/data_quality_report.md`.

## Validate the warehouse

Run the complete `sql/98_validate_all.sql` script after the build. It contains the event/item regression fixture and all 20 numbered data-quality checks.

Review every result set:
- **PASS:** the stated rule passed.
- **FAIL:** stop use of the affected output and investigate.
- **WARN:** document the source limitation and its effect.
- **REVIEW:** investigate the difference and preserve the stated metric semantics.
- **UNAVAILABLE:** the source values needed for the comparison were absent.

Some checks return exception rows. An empty result from an exception-only check is the expected clean result. A green query execution check only confirms that the statement ran; it does not mean every returned row is a PASS.

Record actual BigQuery job IDs, result values, row counts and revenue differences in `docs/data_quality_report.md`. Do not record estimates or fabricate missing evidence.

## BigQuery Sandbox limits

Sandbox use is subject to Google's current quotas and feature limits. Before a source scan, inspect BigQuery's bytes-processed estimate. The destination tables are temporary exploration outputs and may expire under Sandbox rules. Stop if a Sandbox limit prevents a required validation. Do not enable paid billing solely to force a check to run.

## Data and credential handling

The source dataset is public and is not copied into the repository. Do not commit credentials, access tokens, service-account JSON files, local authentication files or downloaded raw source rows. Use Google-supported authentication and keep credentials in the local credential store.

## Troubleshooting

- **Access denied for query jobs:** confirm the signed-in identity can create BigQuery jobs in the selected project.
- **Access denied for destination tables:** confirm the identity can create or replace tables in the three destination datasets.
- **Dataset location mismatch:** use the US location for the three destination datasets to match the source dataset.
- **Missing source field:** inspect `sql/00_profiling/00_schema_inventory.sql` and `sql/90_tests/19_required_source_field_schema.sql` before changing staging logic.
- **Revenue mismatch:** compare the public source, canonical transaction model and daily mart using the same date window and canonical event rule. Keep item revenue separate from transaction revenue.
- **Validation warning:** inspect the check definition and source limitation. A warning is not automatically a model defect.
