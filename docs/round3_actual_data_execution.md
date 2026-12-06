# Round 3 — actual-data execution and final Python reports

**Status:** 2026-12-07  
**Owner:** Account 2 — `work/account-2-python-analytics`  
**BigQuery project/dataset:** `commerceiq-ecommerce-analytics.commerceiq_marts`

## Current execution result

The six Account 1 mart definitions are materialised in the stated BigQuery project. Account 1's recorded build run on 2026-12-06 completed 16 statements: three dataset declarations and 13 staging/intermediate/mart table builds.

The current Account 1 SQL branch is [`work/account-1-sql-foundation`](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/tree/work/account-1-sql-foundation), head `7aa84855de2c907285861c6754ea32293289b88d`. Account 1 has added `sql/97_profile_all.sql`, a one-run wrapper for the five existing source-profiling queries. The current `sql/97_profile_all.sql` and strengthened `sql/98_validate_all.sql` have not yet been executed/reviewed against the materialised tables. The SQL build has already succeeded, so do not rerun `sql/99_build_all.sql`. The build proves that the tables were created; it does not prove every data-quality result is PASS. Account 1's `docs/data_quality_report.md` is the authority for this upstream execution status.

## BigQuery access attempted in this execution environment

The existing Python BigQuery ADC reader was reviewed, and the environment was checked for its prerequisites. A live BigQuery read could not be started here:

- The provider-native BigQuery connector is reported as `DISABLED_BY_ADMIN` and is not available to this task.
- No BigQuery tool actions are exposed to this execution runtime.
- `BIGQUERY_PROJECT`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_APPLICATION_CREDENTIALS` are unset.
- No Google ADC credential file is present.
- The `gcloud` CLI and `google-cloud-bigquery` Python package are not installed in this runtime.
- No actual CSV/Parquet export of the six marts is attached or present in the repository.

The runtime therefore cannot authenticate as a user with access to `commerceiq-ecommerce-analytics.commerceiq_marts`. No BigQuery read job was submitted, no source-backed rows were obtained, and no historical GA4 figures or report outputs are claimed. Do not use the synthetic fixtures or the simulated A/B experiment as substitutes for real source rows.

The GitHub CI now includes a dedicated job that installs and imports the optional `.[bigquery]` dependencies. This verifies package installation only; it does not authenticate to the user's Google Cloud project.

## Python calculation and contract safeguards

The Account 2 implementation consumes the exact v1.0 product fields:
- `product_view_item_rows`
- `add_to_cart_item_rows`
- `purchase_item_rows`

Those fields remain distinct from daily event-count fields `product_view_events`, `add_to_cart_events`, and `purchase_events`. Product counts are item-row counts; the contract does not publish a denominator-aligned product add-to-cart conversion rate, product price or price band.

SQL-owned funnel, cohort-retention and device purchase-conversion rates pass through unchanged. The first three funnel measures are stage-reach ratios, not probabilities: because stage session sets are not guaranteed to be nested, their ratios may exceed 1. The final Python implementation checks each rate against its published numerator/denominator within a 0.0002 tolerance; it applies a 0–1 bound only to true subset ratios (cohort retention and purchase sessions / all sessions), and raises on mismatches instead of replacing SQL values. Cohort and device calculations keep their source grains. Product mart row counts are product IDs, not daily event or session counts.

The seven-day report requires complete seven-date and metric-value coverage before publishing period totals or means. Daily SQL AOV is averaged only when all seven AOV values exist; no weighted weekly AOV is inferred because the denominator is absent from v1.0.

## One-step Windows PowerShell route

Run this after the current Account 1 validation/profile evidence has been reviewed. In PowerShell, start from the local Account 2 repository folder.

### A. Optional direct BigQuery route

Use this when the workstation has Google Cloud CLI and the querying identity has BigQuery Job User on project `commerceiq-ecommerce-analytics` and BigQuery Data Viewer (or equivalent read-only access) on `commerceiq_marts`.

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

### B. CSV/Parquet export route (works without a local BigQuery connector)

Export each actual table from BigQuery Studio to CSV or Parquet. Do not export the committed synthetic fixtures. Save the six files in `data\curated\` using the logical filenames below.

| BigQuery table | Local export filename |
|---|---|
| `mart_daily_kpis` | `daily_kpis.csv` or `daily_kpis.parquet` |
| `mart_funnel_performance` | `funnel_performance.csv` or `funnel_performance.parquet` |
| `mart_product_performance` | `product_performance.csv` or `product_performance.parquet` |
| `mart_customer_cohorts` | `customer_cohorts.csv` or `customer_cohorts.parquet` |
| `mart_customer_rfm` | `customer_rfm.csv` or `customer_rfm.parquet` |
| `mart_device_performance` | `device_performance.csv` or `device_performance.parquet` |

Then run the same existing package commands:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,parquet]"
$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
New-Item -ItemType Directory -Force data\curated | Out-Null

# Copy the six real CSV/Parquet exports into data\curated before continuing.
$exportDate = Get-Date -Format "yyyy-MM-dd"
$sourceLabel = "BigQuery mart exports: commerceiq-ecommerce-analytics.commerceiq_marts (exported $exportDate)"

python scripts\run_investigations.py --source local --input-dir data\curated --contract config\metric_contract.example.json --data-label $sourceLabel --output-dir reports\investigations
python -m commerceiq.reporting.weekly_report --source local --input-dir data\curated --contract config\metric_contract.example.json --as-of 2021-01-31 --data-label $sourceLabel --output reports\weekly_report.md

pytest
python -m compileall -q src scripts tests/python
```

If only CSV files are exported, the `parquet` extra is not needed; `pip install -e ".[dev]"` is sufficient. The local loader checks all required mart filenames and fails explicitly on missing or empty marts. The reporting code validates schema, mart grain, finite counts and SQL rate-to-count reconciliation. It writes the three final investigation files and `reports/weekly_report.md` only after those checks pass.

Keep real exports local and out of Git. Do not overwrite synthetic example reports and present them as measured results. Once source execution succeeds, inspect the row counts/date coverage and source labels in each generated report, review the SQL/Python reconciliation outcomes, and commit only the generated Markdown reports if repository policy permits storing derived data summaries.

## Current deliverables and remaining gate

- Python implementation, fixture tests, rate reconciliation safeguards, report generators and simulated A/B safeguards are implemented on the Account 2 branch.
- The repository contains synthetic example reports only; the three investigation files still say that the authenticated source read is pending.
- `reports/weekly_report.md` has not been generated from real mart rows.
- Actual source-backed figures, six-mart row counts/date coverage and live Python-vs-SQL reconciliation evidence remain outstanding because no authenticated BigQuery read or actual exports are available in this execution environment.

The completion criterion is not met until Account 1's current `97_profile_all.sql` and `98_validate_all.sql` outputs are reviewed, the six actual mart tables have been read (directly or via real exports), the report CLIs complete successfully, and their generated source-backed outputs are reviewed.
