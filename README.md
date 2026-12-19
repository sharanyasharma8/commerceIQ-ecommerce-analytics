# Ecommerce Analytics Learning Project

CommerceIQ is a hands-on learning project built around ecommerce event data. It covers data modelling, SQL, cloud storage, query tuning, Python analysis and dashboard design.

The aim is to understand how raw event data becomes useful and reliable analysis. The work uses a public sample and makes the limits of that sample clear.

## Data

The project uses the public GA4 ecommerce event sample.

The source window is 1 November 2020 to 31 January 2021. Each source row represents one event. Event parameters and product items are stored in nested fields.

The sample is historical and obfuscated. It can contain missing identifiers, placeholder values and inconsistent records. Results describe this sample only.

## What is included

### Data warehouse

The SQL pipeline contains 15 models.

- Two staging models preserve event rows and event item rows separately.
- Six intermediate models build sessions, transactions, transaction items, customer purchase history, product attributes and funnel segments.
- Six version 1.0 marts provide daily metrics, funnel metrics, product metrics, customer cohorts, customer RFM and device metrics.
- One separate version 1.1 mart adds funnel reach by product category, device and first user source.

The original six marts keep their 66 column contract. The new funnel segment mart has a separate 14 column contract.

The project includes six source profiling queries, 25 data quality checks and a test for event and item revenue grain.

### Cloud storage

The public source remains the default. An optional workflow exports the source window as Snappy compressed Parquet files.

Each export uses a new snapshot folder. The workflow checks the snapshot through a temporary external table before switching the raw source view. Failed checks do not change the active view. A manifest records the source window, file path, row count and job details.

See [the storage guide](docs/gcs_landing.md).

### SQL performance

The event staging table is partitioned by event date and clustered by event name, user ID and session ID.

Exact duplicate events are grouped using a compact fingerprint. The original number of rows is preserved. Event parameters are extracted in one pass.

The project keeps the original staging query as a baseline. It compares all output fields and records job metrics. A performance gain is not claimed until the live benchmark has been run.

See [the SQL benchmark guide](docs/sql_performance_benchmark.md).

### Python analysis

The Python package reads curated tables from the warehouse or local CSV and Parquet files.

It includes product analysis, device analysis, customer cohorts, repeat purchase analysis, observed window RFM, weekly reporting and experiment evaluation.

The experiment workflow uses simulated data. It is for learning sample size, power, sample ratio checks, confidence intervals and effect sizes. It is not a result from the source sample.

### Dashboard

The report has four pages.

1. Executive Overview.
2. Product Analytics.
3. Customer Intelligence.
4. Funnel Diagnostics.

The semantic model imports seven marts. It includes two date dimensions, five date relationships and 53 explicit measures. The report definition contains 39 visuals.

The report is stored as a PBIP project. It must be refreshed and reviewed in the desktop report tool before a final PBIX file and real screenshots can be created.

See the [dashboard guide](powerbi/README.md).

## Architecture

```text
Public event sample
        |
        v
Configurable raw source view
        |
        +-----------------------+
        |                       |
        v                       v
Direct warehouse source   Optional cloud storage
                            Parquet snapshot
        |                       |
        |                 External table
        |                       |
        +-----------+-----------+
                    |
                    v
          Event and item staging
                    |
                    v
          Intermediate data models
                    |
                    v
             Seven data marts
                    |
             +------+------+
             |             |
             v             v
          Python        Dashboard
          analysis      report

Baseline query, parity check and job metrics
support the SQL performance study.
```

## Run the project

The project is configured for the existing warehouse project and US location. Replace the project ID in the SQL files if you use another project.

### 1. Set up the Python environment

```bash
python -m pip install -e ".[dev]"
```

For warehouse access.

```bash
python -m pip install -e ".[bigquery]"
gcloud auth application-default login
```

Set the project.

PowerShell.

```powershell
$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
```

macOS or Linux.

```bash
export BIGQUERY_PROJECT="commerceiq-ecommerce-analytics"
```

### 2. Build the warehouse

Run `sql/99_build_all.sql` in the SQL console using GoogleSQL. It creates the staging, intermediate and mart tables.

For an existing warehouse, use `sql/99_build_funnel_segment_performance.sql` to build only the two version 1.1 tables.

### 3. Check the source and models

Run `sql/97_profile_all.sql` to review the source fields and data coverage.

Run `sql/98_validate_all.sql` to execute the 25 data quality checks. Review every result set. A successful query run does not mean every data quality check passed.

### 4. Run Python analysis

```bash
python scripts/run_investigations.py \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --output-dir reports/investigations
```

Generate the weekly report.

```bash
python -m commerceiq.reporting.weekly_report \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --as-of 2021-01-31 \
  --output reports/weekly_report.md
```

For local extracts, use `--source local --input-dir data/curated`.

### 5. Open the dashboard

Build the version 1.1 funnel segment mart before refreshing the report. Open `CommerceIQ.pbip` in the desktop report tool. Confirm the project and dataset settings, authenticate, then refresh all seven tables.

See [the refresh guide](powerbi/data_source_and_refresh.md).

## Automated checks

The latest completed checks on the learning branch report 83 Python tests passed on Python 3.10, 3.11 and 3.12, 216 SQL source checks passed and 767 dashboard source checks passed.

- [Python test run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484522)
- [SQL source check run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484536)
- [Dashboard source check run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50480484530)

These checks validate code, query structure, contracts and report definitions. They do not replace live warehouse execution, data quality review, query parity, performance measurement or a desktop report refresh.

## Learning guide

See [the project learning guide](docs/learning_guide.md) for the project flow, design choices and practical checkpoints.
