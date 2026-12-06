# Engineering quality and release readiness

## Scope

The solution is built around one public GA4 ecommerce sample and a fixed six-mart v1.0 consumer contract plus a separate v1.1 funnel-segmentation extension. This document records the reliability safeguards and verification state of the existing implementation.

## Warehouse design

The SQL layer contains 15 transformation models:

- Two staging tables preserve source event rows and event-item positions separately.
- Five intermediate models define identified sessions, canonical transactions, transaction items, customer purchase history and product attributes.
- Six frozen v1.0 marts publish daily KPIs, general funnel performance, product performance, customer cohorts, customer RFM and device performance.
- One additive v1.1 mart publishes funnel reach by primary product category, device category and explicitly first-user source/medium.

The v1.0 contract remains fixed at 66 output columns with unchanged names, BigQuery types and table grains. The additive v1.1 segment mart has a separate 14-column contract.

## Data integrity safeguards

- Session identity is the exact pair `(user_pseudo_id, ga_session_id)`.
- Transactions require a non-empty transaction identifier.
- Repeated purchase events sharing an identifier are diagnosed. One earliest received event is retained for canonical transaction revenue.
- Exact duplicate source event rows are retained with deterministic analytical identifiers and profiled separately.
- Event-level purchase revenue is never aggregated after joining to item rows.
- Item-level revenue is used only for product performance.
- Refund values are retained for validation and are not deducted from gross purchase revenue.
- Product attribute conflicts are reported, while the dimension selects latest non-null attributes deterministically.
- Funnel metrics are session-stage reach measures. Timestamp ties and missing batch ordering fields prevent claims of exact event sequence.
- Cohort and RFM calculations use the fixed sample window and expose their observation limits.

## Reproducibility and validation

The repository includes:

- A single-run warehouse build script with all 15 model definitions, plus a focused two-model extension build.
- A single-run source profiling script with six profiler modules, including category and acquisition-scope coverage.
- A single-run validation script with one event/item regression fixture and 25 SQL checks.
- A frozen data contract and full source/model data dictionary.
- A Python package with local and BigQuery readers, explicit input validation, investigations, weekly reporting, experiment evaluation and automated tests.
- A source-controlled Power BI project with a six-table semantic model, four report pages, DAX measures and independent SQL/DAX reconciliation queries.

Static validation checks cover the contract mappings, SQL model inventory, Python fixtures, report structure and semantic-model definitions. Static validation is distinct from warehouse execution, numerical reconciliation and Power BI Desktop validation.

## Runtime evidence

The warehouse build completed in BigQuery Sandbox on 6 December 2026 with 16 successful statements: three dataset declarations and 13 table builds.

The latest source profiling and strengthened SQL validation batches, including the new funnel-segment checks, still require execution and review. The original 13 warehouse tables are the only tables with a prior materialization record; the two extension tables have not been runtime-verified. The detailed status and evidence log is maintained in `docs/data_quality_report.md`.

The SQL source validation workflow passed **125 checks** covering all 13 model build targets, five profiling queries, the regression fixture, 20 data-quality queries and the 66-column contract. The [verified main-branch run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544949) validates repository source and structure. It does not execute BigQuery queries.

The Python continuous-integration run passed **62 tests on each supported version: Python 3.10, 3.11 and 3.12**. Ruff, compilation, fixture-backed investigation and weekly-report commands, the simulated experiment command, and optional BigQuery dependency installation also passed. The [verified main-branch run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544907) uses deterministic fixtures. It does not replace source-backed report generation.

The Power BI source validator passed **671 source-level checks** covering the six mart schemas, two date dimensions, four relationships, 43 explicit measures, four pages and 36 visuals. The [verified main-branch run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544844) validates PBIP, PBIR and TMDL source definitions. A successful Desktop load, BigQuery refresh, DAX evaluation, numerical reconciliation, visual review, screenshot capture and PBIX export are separate release checks.

## Contract and change control

The six mart names, 66 column names, types and grains are governed by `docs/data_contract.md` version 1.0. Changes to that interface require an explicit contract version update, corresponding SQL schema checks and verification of the Python and Power BI consumers.

No source credentials or raw source exports belong in the repository.
