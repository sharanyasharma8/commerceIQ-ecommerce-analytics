# Engineering notes

## Project purpose

This project is a practical study of ecommerce event data. It brings together SQL modelling, cloud storage, query tuning, Python analysis and dashboard design.

The source is a public sample covering 1 November 2020 to 31 January 2021. The data is historical and obfuscated. The results describe this sample only.

## Data model

The warehouse has 15 transformation models.

- Two staging models keep event rows and item rows separate.
- Six intermediate models build sessions, transactions, transaction items, customer purchase history, product attributes and session category pairs.
- Six version 1.0 marts provide daily, funnel, product, cohort, RFM and device measures.
- One version 1.1 mart adds funnel reach by product category, device and first user source.

The six original marts keep their 66 column contract. The additional mart has its own 14 column contract.

## Data quality

The models keep event, session, transaction and item grain separate.

Session identity uses the user ID and session ID together. Transactions need a non empty transaction ID. Event revenue remains at event or transaction grain. Item revenue remains at item grain.

Exact duplicate events are preserved. Missing IDs and source inconsistencies are measured instead of silently replaced. Funnel measures describe stage reach. They do not prove event order.

## Storage and query design

The default source is the public event table. An optional workflow writes versioned Parquet snapshots to cloud storage. Each run uses a new folder. A temporary external table checks the snapshot before the active source view changes.

Event staging is partitioned by event date and clustered by event name, user ID and session ID. Duplicate rows are grouped by a compact fingerprint and then restored to their original count. Event parameters are read in one array pass.

The original staging query is kept as a baseline. The benchmark compares all output fields before running the same filtered read against both tables. It records job IDs, bytes processed, bytes billed, slot time and duration.

The query design is in place. A performance gain is not claimed until the live benchmark has passed and the recorded values have been reviewed.

## Python and dashboard

The Python package reads curated tables from the warehouse or local CSV and Parquet files. It includes product, device and customer analysis, weekly reporting and experiment evaluation.

The experiment workflow uses generated data. It is intended to practise sample size, power, sample ratio checks, confidence intervals and effect sizes.

The dashboard has four pages and imports seven marts. It uses two date dimensions, five relationships and 53 explicit measures. The report definition contains 39 visuals.

Full window snapshots are not presented as date filtered tables. Funnel segment counts are session category pairs. First user source is not described as session attribution.

## Automated checks

The latest completed branch checks report:

- 83 Python tests passed on Python 3.10, 3.11 and 3.12.
- 216 SQL source checks passed across 15 model builds, six profilers, 25 data quality checks and both data contracts.
- 767 dashboard source checks passed across seven marts, two date dimensions, five relationships, 53 measures, four pages and 39 visuals.

See the [Python tests](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484522), [SQL checks](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484536) and [dashboard checks](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484530).

These checks validate code and source definitions. They do not run the warehouse queries or refresh the dashboard in the desktop tool.

## Runtime status

The original 13 table warehouse build was reported successful on 6 December 2026. The two version 1.1 tables still need a focused live build.

The storage export, source profiling, 25 data quality queries, staging parity and query metrics need to be run with an authenticated cloud identity.

The dashboard still needs a desktop refresh, SQL and DAX reconciliation, visual review, real screenshots and a saved PBIX file.

Use the [cloud runtime guide](cloud_runtime_acceptance.md), [storage guide](gcs_landing.md), [SQL benchmark guide](sql_performance_benchmark.md) and [dashboard refresh guide](../powerbi/data_source_and_refresh.md) for those steps.

## Change control

The six version 1.0 mart names, columns, types and grains remain unchanged. The version 1.1 segment mart is a separate extension.

No credentials, access keys or raw source exports belong in the repository.
