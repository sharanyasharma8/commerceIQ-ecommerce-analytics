# Python analysis and reporting

The Python package reads the six curated tables in `commerceiq_marts` and produces three investigation reports and a seven-day commerce report. It supports BigQuery through Google Application Default Credentials (ADC), plus local CSV or Parquet extracts.

## Requirements

- Python 3.10 or later.
- Access to the six curated tables in `commerceiq-ecommerce-analytics.commerceiq_marts`.
- For BigQuery access, an identity that can create query jobs in the project and read the six curated tables.
- For Parquet extracts, the optional Parquet dependency.

## Install

From the repository root:

```bash
python -m pip install -e ".[dev]"
```

For BigQuery access:

```bash
python -m pip install -e ".[bigquery]"
```

For Parquet extracts without BigQuery:

```bash
python -m pip install -e ".[parquet]"
```

## Run against BigQuery

Authenticate with Google ADC and set the query project.

Windows PowerShell:

```powershell
gcloud auth application-default login
$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"

python scripts/run_investigations.py --source bigquery --contract config/metric_contract.example.json --output-dir reports/investigations

python -m commerceiq.reporting.weekly_report --source bigquery --contract config/metric_contract.example.json --as-of 2021-01-31 --output reports/weekly_report.md
```

macOS or Linux:

```bash
gcloud auth application-default login
export BIGQUERY_PROJECT="commerceiq-ecommerce-analytics"

python scripts/run_investigations.py --source bigquery --contract config/metric_contract.example.json --output-dir reports/investigations

python -m commerceiq.reporting.weekly_report --source bigquery --contract config/metric_contract.example.json --as-of 2021-01-31 --output reports/weekly_report.md
```

The investigation command reads product performance, funnel performance, device performance, customer RFM and customer cohorts. The weekly report also reads daily KPIs. The reader reports the specific table that cannot be loaded and fails on a missing or empty required mart.

## Run from local extracts

Export the six materialised tables as CSV or Parquet into `data/curated/` using these filenames:

- `daily_kpis.csv`
- `funnel_performance.csv`
- `product_performance.csv`
- `customer_cohorts.csv`
- `customer_rfm.csv`
- `device_performance.csv`

Parquet files with the same base names are also accepted. If both formats are present, Parquet takes precedence.

Run:

```powershell
python scripts/run_investigations.py --source local --input-dir data/curated --contract config/metric_contract.example.json --output-dir reports/investigations

python -m commerceiq.reporting.weekly_report --source local --input-dir data/curated --contract config/metric_contract.example.json --as-of 2021-01-31 --output reports/weekly_report.md
```

The extracts must contain actual rows exported from the six BigQuery marts. The synthetic files under `tests/fixtures/` are for automated tests and are not substitutes for the historical sample.

## Output

The investigation command writes:

- `reports/investigations/01_product_engagement_vs_conversion.md`
- `reports/investigations/02_device_funnel_differences.md`
- `reports/investigations/03_customer_retention_and_repeat_purchase.md`

The weekly command writes `reports/weekly_report.md`.

The reports preserve the published SQL rates and distinguish source event counts from product item-row counts. They do not infer unsupported product conversion rates, price bands, lifetime value or sequential funnel transitions.

## Validation

Run the tests and compilation check:

```bash
python -m pytest
python -m compileall -q src scripts tests/python
```

The experiment evaluation command uses explicitly simulated observations. Its output is a methods demonstration, not a finding from the GA4 sample.
