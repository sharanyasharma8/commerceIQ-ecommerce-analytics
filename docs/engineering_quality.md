# Engineering quality and release readiness

## Scope

The solution is built around one public GA4 ecommerce sample and a fixed six-mart v1.0 consumer contract plus a separate v1.1 funnel-segmentation extension. This document records the reliability safeguards and verification state of the existing implementation.

## Warehouse design

The SQL layer contains 15 transformation models:

- Two staging tables preserve source event rows and event-item positions separately.
- Six intermediate models define identified sessions, canonical transactions, transaction items, customer purchase history, product attributes and the session-category funnel bridge.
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
- A source-controlled Power BI project with seven imported mart tables, two date dimensions, five date relationships, four report pages, 53 explicit DAX measures, 39 visuals and independent SQL/DAX reconciliation queries.

Static validation checks cover the contract mappings, SQL model inventory, Python fixtures, report structure and semantic-model definitions. Static validation is distinct from warehouse execution, numerical reconciliation and Power BI Desktop validation.

## Runtime evidence

The original 13 warehouse tables were reported successful in BigQuery Sandbox on 6 December 2026. That historical record does not include the two v1.1 session-category extension tables.

PR #8 was merged into `main` at `9e81f0dae5e298da9b8865392915c3c2741c84cd`. PR #9 was merged at `1936adbbb7337c6e4f09398aaf8180426ce524f3`. The six original v1.0 mart names, grains, types and 66 columns remain unchanged.

The merged `main` SQL source validation passed **185 checks** in [run 47709553646](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553646). Python CI passed **62 tests on each supported version: Python 3.10, 3.11 and 3.12** in [run 47709553621](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553621). The Power BI source validator passed **767 checks** in [run 47709553647](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553647), covering the six v1.0 schemas, the v1.1 extension, two date dimensions, five relationships, 53 explicit measures, four pages and 39 visuals.

These workflows validate source structure and automated tests only. No current BigQuery profiling or validation job IDs and result sets have been recorded. The three investigation files remain pending templates, and the weekly report under `reports/examples/` is explicitly synthetic. No source-backed historical findings are claimed.

Power BI Desktop load and refresh, DAX query execution, SQL/DAX numerical reconciliation, rendered visual review, four genuine screenshots and the genuine PBIX handoff remain uncompleted. The detailed status is maintained in `docs/data_quality_report.md`. This project is not yet runtime accepted.

## Contract and change control

The six original mart names, 66 column names, types and grains remain governed by `docs/data_contract.md` version 1.0. The new 14-column funnel-segment mart is a separate version 1.1 extension and does not alter the existing consumer interface.

No source credentials or raw source exports belong in the repository.
