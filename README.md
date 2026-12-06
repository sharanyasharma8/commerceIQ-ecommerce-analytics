# CommerceIQ E-commerce Analytics

A SQL-first analytical foundation for the public GA4 obfuscated sample e-commerce dataset. The repository turns event-level GA4 exports into reusable staging models, intermediate entities, six analytical marts, and SQL data-quality checks.

## Architecture

Public GA4 `events_*` → `stg_events` / `stg_item_events` → sessions, transactions, transaction items, customers, products → six marts.

The six consumer-facing marts are:

- `mart_daily_kpis`
- `mart_funnel_performance`
- `mart_product_performance`
- `mart_customer_cohorts`
- `mart_customer_rfm`
- `mart_device_performance`

## Start here

1. Read [the source audit](docs/source_audit.md) and [the shared data contract](docs/data_contract.md).
2. Configure your BigQuery project and execute the pipeline using [SQL setup and execution](docs/sql_execution.md).
3. Review KPI semantics in the [metric dictionary](docs/metric_dictionary.md).
4. Run the validations and record measured outcomes in the [data-quality report](docs/data_quality_report.md).

## Scope and limitations

The source is an obfuscated historical sample. Event rows, item rows, sessions, users, customers, and transactions are distinct counting units. Event-level revenue is never aggregated after item unnesting. Missing identifiers are not fabricated. Customer keys do not provide guaranteed cross-device identity stitching, and customer monetary value is historical observed revenue rather than predicted lifetime value.

## Repository structure

- `sql/00_profiling/`: source schema, event counts, date and identifier coverage.
- `sql/10_staging/`: event-grain staging and event-item flattening.
- `sql/20_intermediate/`: sessions, transactions, transaction items, customers, and product dimension.
- `sql/30_marts/`: six contracted analytical outputs.
- `sql/90_tests/`: runnable source, model, financial, funnel, and grain checks.
- `sql/95_fixtures/`: small event/item revenue-grain regression fixture.
- `docs/`: source audit, shared data contract, metric dictionary, DQ report, and execution guide.
