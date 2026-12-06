# CommerceIQ E-commerce Analytics

A SQL-first analytical foundation for the public GA4 obfuscated sample e-commerce dataset. The repository converts nested event-level GA4 export records into reusable staging models, intermediate entities, six analytical marts, and a reproducible SQL data-quality suite.

## Architecture

Public GA4 events_* → stg_events / stg_item_events → sessions, transactions, transaction items, customers, products → six analytical marts.

The six consumer-facing marts are:
- mart_daily_kpis
- mart_funnel_performance
- mart_product_performance
- mart_customer_cohorts
- mart_customer_rfm
- mart_device_performance

## Start here

1. Read the source audit and the frozen v1.0 analytical data contract.
2. Review the complete model/source data dictionary.
3. Configure your BigQuery project and follow the SQL execution guide.
4. Review KPI semantics in the metric dictionary.
5. Execute the SQL fixture and validation suite, then record measured outcomes in the data-quality report.

## Important definitions

Event counts, event-item rows, sessions, users, transactions, and item units are distinct counting units. Event-level purchase revenue is not summed after item unnesting. Gross revenue is not net of refunds. Missing IDs are not fabricated. Funnel metrics are session reach measures rather than strictly sequenced transition probabilities. Customer cohorts represent first purchases observed in the short sample window; RFM mart exposes raw measures without an invented scoring scheme.

## Repository structure

- sql/00_profiling/: live source schema, event inventory, field coverage, duplicate source profiling.
- sql/10_staging/: event-grain staging and event-item flattening.
- sql/20_intermediate/: sessions, transactions, transaction items, customers, product dimension.
- sql/30_marts/: six contracted analytical outputs.
- sql/90_tests/: source, transaction, session, product, funnel, cohort, finance, grain, and contract checks.
- sql/95_fixtures/: a small event/item revenue-grain regression fixture.
- docs/: source audit, frozen data contract, model data dictionary, metric dictionary, DQ report, execution guide.
