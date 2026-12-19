# Engineering quality and release readiness

## Scope

CommerceIQ transforms the public GA4 ecommerce sample (1 November 2020 to 31 January 2021) into a governed BigQuery warehouse, Python analytics workflows and a four-page Power BI report. The warehouse preserves a frozen six-mart v1.0 consumer contract and adds funnel segmentation as a separately versioned v1.1 extension.

## Warehouse design

The SQL layer contains 15 transformation models:

- Two staging models preserve event-row and event-item-row grain separately.
- Six intermediate models define identified sessions, canonical transactions, transaction items, customer purchase history, product attributes and the session-category funnel bridge.
- Six v1.0 marts publish daily KPIs, general funnel performance, product performance, customer cohorts, customer RFM and device performance.
- One additive v1.1 mart publishes funnel reach by primary product category, device category and explicitly first-user source/medium.

The v1.0 contract remains fixed at 66 output columns with unchanged names, BigQuery types and table grains. The additive v1.1 segment mart has its own 14-column contract.

## Cloud Storage landing and SQL performance

The optional GCS landing workflow exports the bounded raw GA4 source window as Snappy-compressed Parquet. Every run receives a unique UTC snapshot folder. The workflow verifies that new snapshot through a temporary external table before updating the stable external-table reference and switching the configurable raw-source view. A failed verification does not switch the source view. Versioned folders prevent stale Parquet shards from a previous run being included in a later wildcard scan.

Event staging is partitioned by `event_date` and clustered by `event_name`, `user_pseudo_id` and `ga_session_id`. Exact duplicate source rows are grouped using a compact SHA-256 fingerprint before nested parameter extraction; the original duplicate count and deterministic ordinal IDs preserve event multiplicity. Required event parameters are aggregated in one correlated UNNEST pass.

A separate baseline staging query retains the original full-row duplicate partition and separate parameter scans. A parity query compares every staged field, including nested arrays, by event ID. A BigQuery job-metrics query exposes cache status, bytes processed/billed, slot time and duration. These assets create a reproducible measurement path; they do not establish a measured performance gain until run in BigQuery.

## Data integrity safeguards

- Session identity is the exact pair `(user_pseudo_id, ga_session_id)`.
- Transactions require a non-empty transaction identifier.
- Repeated purchase events sharing an identifier are diagnosed. One earliest received event is retained for canonical transaction revenue.
- Exact duplicate source event rows are retained with deterministic analytical identifiers and profiled separately.
- Event-level purchase revenue is never aggregated after joining to item rows.
- Item-level revenue is used only for product performance.
- Refund values are retained for validation and are not deducted from gross purchase revenue.
- Product attribute conflicts are reported; the dimension selects latest non-null attributes deterministically.
- Funnel metrics are session-stage reach measures. Timestamp ties and missing batch-order fields prevent claims of exact event sequence.
- Cohort and RFM calculations use the fixed sample window and expose their observation limits.
- The segment mart reports session-category pairs. Category totals are non-additive when a session is linked to multiple categories.
- First-user source and medium are not labelled as session attribution.

## Reproducibility and validation

The repository includes:

- A single-run warehouse build script with all 15 model definitions, plus a focused two-model extension build.
- A single-run source profiling script with six profiler modules.
- A single-run validation script with one event/item regression fixture and 25 SQL checks.
- Frozen v1.0 and versioned v1.1 data contracts, plus source/model dictionaries.
- A Python package with BigQuery, CSV and Parquet readers, explicit input validation, investigations, weekly reporting and statistical experiment evaluation.
- A source-controlled Power BI project using PBIP, PBIR and TMDL: seven imported mart tables, two date dimensions, five date relationships, 53 explicit DAX measures, four pages and 39 visuals.

Static validation and CI are not substitutes for BigQuery execution, result review, Power BI Desktop refresh or visual acceptance.

## Automated validation

The current GCS and SQL performance implementation passed CI on code revision `e291e5d` in [PR #12](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/12):

- **Python CI:** 74 tests passed on Python 3.10, 3.11 and 3.12; Ruff, compilation, CLI smoke tests and optional BigQuery/Cloud Storage dependency imports passed. [Run 50472631196](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50472631196).
- **SQL source validation:** 205 checks passed across 15 model builds, six profilers, 25 data-quality checks, the 66-column v1.0 contract and the 14-column v1.1 extension. [Run 50472631219](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50472631219).

The SQL source check validates model inventory, profiler and test-batch composition, source contracts and performance-layer assets. It explicitly reports that no BigQuery query was executed.

## Runtime acceptance status

The original 13-table warehouse build was reported as materialized in BigQuery Sandbox on 6 December 2026. The two v1.1 funnel-segmentation tables have no recorded live materialization evidence in this release record.

The GCS export, external-table query, parity result, BigQuery job metrics and measured before/after comparison still require execution with an authenticated GCP identity and a same-location bucket. The connected BigQuery tool is unavailable in this session. The detailed evidence register and historical runtime record are maintained in `docs/data_quality_report.md`.

The Power BI PBIP/PBIR/TMDL definitions are present, but a refreshed Desktop session, DAX execution, numerical SQL/DAX reconciliation, rendered screenshots and binary PBIX handoff are not recorded. The screenshot folder intentionally contains a capture procedure rather than fabricated visuals.

## Contract and change control

The six original mart names, 66 column names, types and grains remain governed by `docs/data_contract.md` version 1.0. The 14-column funnel-segment mart is a separate version 1.1 extension and does not change the existing consumer interface.

No source credentials, service-account keys or raw source exports belong in the repository.
