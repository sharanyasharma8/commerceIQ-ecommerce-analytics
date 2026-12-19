# Learning guide

## Project goal

This project is a practical way to learn how event data moves through an analytics system. It starts with raw ecommerce events and ends with tested data models, Python analysis and a dashboard.

The work focuses on a few connected skills. Data modelling, SQL, cloud storage, query performance, Python, experiment methods and clear reporting.

## The data

The source is a public and obfuscated ecommerce event sample. It covers 1 November 2020 to 31 January 2021.

Each row is an event. Event parameters and item details are nested inside the source record. An event, a session, a transaction and a product item are different things. The models keep those levels separate.

The sample is historical. It can contain missing identifiers and inconsistent values. The project reports those limits instead of filling them with made up values.

## How the project is built

### 1. Source and storage

The default source is the public event table. A raw source view gives the rest of the SQL a stable place to read from.

An optional storage step exports a versioned Parquet snapshot. Each run gets a new folder. A temporary external table checks the export before the source view changes. The run also writes a manifest with the source window, row count, object path and query job IDs.

### 2. Event staging

The event table has one row per source event, including exact duplicates. It is partitioned by event date and clustered by event name, user ID and session ID.

Duplicate events are grouped by a short fingerprint. Their original row count is restored after grouping. This keeps the same records while reducing the size of the grouping key.

Required event parameters are read in one array pass. The item table is built separately and keeps each item position.

### 3. Intermediate models

The next models define sessions, canonical transactions, transaction items, customer purchase history, product attributes and session category pairs.

A session uses the user ID and session ID together. A transaction needs a non empty transaction ID. Event revenue remains at event or transaction grain. Item revenue stays at item grain.

### 4. Reporting tables

Six version 1.0 marts keep their original 66 column contract. A separate version 1.1 mart adds funnel reach by date, category, device and first user source.

The segment counts are session category pairs. A session can appear in more than one category. Category totals are not unique session totals.

### 5. Python analysis

The Python package reads the curated tables from the warehouse or from local CSV and Parquet files.

It includes product analysis, device analysis, customer cohorts, repeat purchase analysis, observed window RFM, weekly reporting and experiment evaluation.

The experiment workflow uses generated data. It is a place to learn sample size, power, sample ratio checks, confidence intervals and effect sizes. It does not claim to measure a real experiment.

### 6. Dashboard

The report has four pages. Executive Overview, Product Analytics, Customer Intelligence and Funnel Diagnostics.

The model imports seven marts and uses two date dimensions with five relationships. It has 53 explicit measures and 39 visuals.

Some tables are full window snapshots. They do not respond to event date filters. The report keeps those limits visible.

## Learning checkpoints

Use these checkpoints to understand the work.

1. Trace one source event through staging and the intermediate models.
2. Compare event rows with item rows and explain why their revenue values must not be summed together.
3. Check how a session key is built and why incomplete keys are not replaced.
4. Compare the six original mart contracts with the separate version 1.1 extension.
5. Run the baseline and optimised staging queries. Check the parity output before comparing performance.
6. Read the Python analysis functions and trace each measure to its SQL source.
7. Follow the dashboard filters and explain which tables respond to event date.
8. Run the experiment simulation and explain what the confidence interval and power result mean.

## SQL performance study

The project keeps the original staging query as a baseline. The optimised query uses partitioning, clustering, compact duplicate grouping and one pass through event parameters.

The benchmark builds both versions, compares every output field and records job metrics. It only runs the filtered read comparison when all parity checks pass.

The code contains the measurement process. It does not claim a performance gain until the benchmark has run and the actual values have been reviewed.

See [the SQL benchmark guide](sql_performance_benchmark.md).

## Running the project

Start with the [main README](../README.md). It describes setup, build, validation and Python analysis.

For cloud storage and runtime setup, read the [storage guide](gcs_landing.md) and [cloud runtime guide](cloud_runtime_acceptance.md).

For the dashboard, read the [refresh guide](../powerbi/data_source_and_refresh.md) and [usage guide](../powerbi/dashboard_usage_guide.md).

## What counts as complete

The source code and automated checks are one part of the work. A complete run also needs live source profiling, a focused build of the version 1.1 tables, review of all data quality results, staging parity and query metrics.

The dashboard needs a successful desktop refresh, SQL and DAX reconciliation, visual review and real screenshots.

Record the actual results. Do not replace missing runtime evidence with estimates or sample values.
