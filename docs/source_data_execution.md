# Source data execution and report generation

## Current status

The six frozen v1.0 marts were previously reported materialised in project `commerceiq-ecommerce-analytics`, dataset `commerceiq_marts`. The additive v1.1 funnel-segmentation bridge and mart have not been shown as built. The Python analytics package reads the six v1.0 marts; report generators and automated tests are implemented.

The v1.1 session-category bridge and segment mart still require the focused BigQuery build. The latest source profiling and 25-check SQL validation outputs require execution and review. The three investigation reports are pending templates, and the weekly report in `reports/examples/` is labelled synthetic fixture data. None is a measured finding from the GA4 sample. No synthetic fixture or simulated experiment output may be presented as historical commerce performance.

Complete the source-backed workflow in this order:

1. Run `sql/97_profile_all.sql` and retain all seven result sets from its six profiler modules.
2. Run `sql/99_build_funnel_segment_performance.sql` once to create only the v1.1 session-category bridge and funnel-segmentation mart. Do not rebuild the original 13 tables.
3. Run `sql/98_validate_all.sql` and review all 25 numbered checks plus the four fixture assertions. Record actual job IDs and result rows.
4. Read the six original v1.0 marts through BigQuery or export them as CSV/Parquet.
5. Generate the three investigations and `reports/weekly_report.md` from those actual six mart inputs.
6. Review source date coverage, row counts, SQL-to-Python rate checks, metric values and report interpretation before accepting the outputs.

The Python reader currently consumes the six v1.0 marts. The v1.1 segment mart is an additional SQL and Power BI input. Do not run `sql/99_build_all.sql` again for this validation pass.

## Option A: Direct BigQuery access from Windows PowerShell

Use this route when Google Cloud CLI is installed and the signed-in identity can read the six tables in `commerceiq-ecommerce-analytics.commerceiq_marts`. The Python reader uses the BigQuery table-data API and does not submit SQL query jobs. BigQuery Data Viewer on the six tables, or the equivalent `bigquery.tables.getData` permission, is sufficient for this read path.

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,bigquery]"

$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
gcloud auth application-default login

$sourceLabel = "BigQuery: commerceiq-ecommerce-analytics.commerceiq_marts"

python scripts\run_investigations.py --source bigquery --contract config\metric_contract.example.json --data-label $sourceLabel --output-dir reports\investigations

python -m commerceiq.reporting.weekly_report --source bigquery --contract config\metric_contract.example.json --as-of 2021-01-31 --data-label $sourceLabel --output reports\weekly_report.md
```

The Python reader uses Application Default Credentials and reads existing tables through the BigQuery table-data API. The identity needs BigQuery Data Viewer access, or the equivalent `bigquery.tables.getData` permission, on the six curated tables. This Python read path does not create query jobs. The separate SQL profiling and validation scripts run in BigQuery Studio and require permission to create query jobs.

## Option B: Export the six actual marts

Use this route when a local BigQuery connector or Google Cloud CLI is unavailable. In BigQuery Studio, export the six existing tables as CSV or Parquet. Place the exported files in `data\curated\` with these exact filenames:

| BigQuery table | Local export file |
|---|---|
| `mart_daily_kpis` | `daily_kpis.csv` or `daily_kpis.parquet` |
| `mart_funnel_performance` | `funnel_performance.csv` or `funnel_performance.parquet` |
| `mart_product_performance` | `product_performance.csv` or `product_performance.parquet` |
| `mart_customer_cohorts` | `customer_cohorts.csv` or `customer_cohorts.parquet` |
| `mart_customer_rfm` | `customer_rfm.csv` or `customer_rfm.parquet` |
| `mart_device_performance` | `device_performance.csv` or `device_performance.parquet` |

Do not use the small files under `tests/fixtures/`. Those are synthetic test data. Do not commit raw customer-level exports or credential files to Git.

Then run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,parquet]"

$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
$sourceLabel = "BigQuery mart exports: commerceiq-ecommerce-analytics.commerceiq_marts"

python scripts\run_investigations.py --source local --input-dir data\curated --contract config\metric_contract.example.json --data-label $sourceLabel --output-dir reports\investigations

python -m commerceiq.reporting.weekly_report --source local --input-dir data\curated --contract config\metric_contract.example.json --as-of 2021-01-31 --data-label $sourceLabel --output reports\weekly_report.md
```

The Parquet extra is not needed when all six files are CSV. Install `.[dev]` instead in that case.

## Checks performed by the Python package

Before producing reports, the package checks required mart presence, expected columns, non-empty data, date validity, logical key uniqueness, finite numeric values and valid count ranges.

It also checks SQL-published rates against their numerator and denominator within the documented comparison tolerance. Funnel stage reach ratios are allowed to exceed 1 because the stage session sets are not guaranteed to be nested. The 0 to 1 bound is applied only to true subset rates such as cohort retention and purchase sessions divided by all identified sessions. A mismatch raises an error rather than silently replacing the SQL rate.

The weekly report requires all seven calendar dates and all seven metric values before publishing a period total or mean. It reports the unweighted mean of daily SQL AOV values, not a weighted weekly AOV, because the frozen mart does not expose the denominator needed for a valid weighted calculation.

## Output review and acceptance

The investigation command writes:

- `reports/investigations/01_product_engagement_vs_conversion.md`
- `reports/investigations/02_device_funnel_differences.md`
- `reports/investigations/03_customer_retention_and_repeat_purchase.md`

The weekly command writes `reports/weekly_report.md`.

Review the source label, observed date range, number of source rows, and table grain in each file. Confirm the product section uses item-row measures, the funnel section retains source SQL rates, and the customer section describes the bounded observation window rather than lifetime value. Compare the outputs with the corresponding SQL result sets before accepting the reports.

The synthetic examples under `reports/examples/` remain separate from source-backed outputs. Do not overwrite them with unlabelled fixture results.

## Local regression checks

Run the complete automated test suite and source checks:

```powershell
python -m pytest
ruff check --select E4,E7,E9,F src scripts tests/python
python -m compileall -q src scripts tests/python
```

These tests use deterministic fixtures and an injected test client. They do not authenticate to Google Cloud or validate the contents of the live BigQuery tables.
