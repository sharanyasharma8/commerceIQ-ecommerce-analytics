# CommerceIQ E-commerce Analytics

A SQL-first analytics foundation for the public GA4 obfuscated sample e-commerce dataset. The project turns nested event exports into documented warehouse models and six consumer-facing marts, with companion Python analytics and Power BI reporting work maintained in dedicated branches.

## Project components

- **SQL foundation:** two staging tables, five intermediate models, six marts, source profiling, and a 20-check data-quality suite.
- **Python analytics:** reusable analysis and reporting work is tracked in [PR #1](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/1).
- **Power BI reporting:** the report and semantic-model work is tracked in [PR #3](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/3).

The Python and Power BI pull requests are separate workstreams; their presence here does not imply that they have already been merged into the default branch.

## SQL architecture

Public GA4 `events_*` → `stg_events` / `stg_item_events` → sessions, transactions, transaction items, customers, products → six analytical marts.

The six consumer-facing marts are:

- `mart_daily_kpis`
- `mart_funnel_performance`
- `mart_product_performance`
- `mart_customer_cohorts`
- `mart_customer_rfm`
- `mart_device_performance`

## Start here

1. Read [the source audit](docs/source_audit.md) and the frozen [v1.0 data contract](docs/data_contract.md).
2. Review the [model data dictionary](docs/data_dictionary.md) and [metric dictionary](docs/metric_dictionary.md).
3. Follow the [SQL execution guide](docs/sql_execution.md) for the configured BigQuery project.
4. Run `sql/97_profile_all.sql` to collect the five source-profiling result sets.
5. Run `sql/98_validate_all.sql` to execute the event/item regression fixture and all 20 data-quality checks against the already-built tables.
6. Record actual result values and job IDs in [the data-quality report](docs/data_quality_report.md).

Do not rebuild the marts when only repeating profiling or validation. The build entry point `sql/99_build_all.sql` is for initial materialization or an intentional model rebuild.

## Important definitions

Event counts, event-item rows, sessions, users, transactions, and item units are distinct counting units. Event-level purchase revenue is not summed after item unnesting. Gross revenue is not net of refunds. Missing IDs are not fabricated. Funnel metrics are session reach measures rather than strictly sequenced transition probabilities. Customer cohorts represent first purchases observed in the short sample window; the RFM mart exposes raw measures without an invented scoring scheme.

## Repository structure

- `sql/00_profiling/`: modular source schema, event inventory, field coverage, and duplicate-row profilers.
- `sql/10_staging/`: event-grain staging and event-item flattening.
- `sql/20_intermediate/`: sessions, transactions, transaction items, customers, and product dimension.
- `sql/30_marts/`: six contracted analytical outputs.
- `sql/90_tests/`: source, transaction, session, product, funnel, cohort, finance, grain, and contract checks.
- `sql/95_fixtures/`: event/item revenue-grain regression fixture.
- `sql/97_profile_all.sql`: one-run wrapper for the five existing source profilers.
- `sql/98_validate_all.sql`: one-run fixture and 20-check validation batch.
- `sql/99_build_all.sql`: one-run build for the 13 warehouse tables.
- `docs/`: source audit, frozen contract, data/metric dictionaries, data-quality report, and execution guide.

## Data-quality status

Source-level SQL consistency and the frozen mart schema are checked in the repository. A successful BigQuery script completion is not the same as passing every data-quality check. Review each result set, retain the job IDs, and record actual PASS, FAIL, WARN, REVIEW, or UNAVAILABLE outcomes before declaring runtime acceptance.
