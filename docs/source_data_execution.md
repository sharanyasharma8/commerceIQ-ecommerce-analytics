# Source data execution and report generation

## Current source status

The six curated BigQuery marts are materialised in project `commerceiq-ecommerce-analytics`, dataset `commerceiq_marts`. Python investigations, the weekly report generator, metric checks and experiment evaluation are implemented.

Reports in this repository are templates or examples until generated from the actual curated marts. CI fixtures are synthetic test data and must not be reported as GA4 business findings. The simulated recommendation-placement experiment is a separate hypothetical exercise and must not be mixed into the historical GA4 reports.

The current `mart_funnel_performance` contract contains date and device dimensions. It does not publish product category or acquisition source/medium. Category and acquisition funnel comparisons cannot be generated from that mart without the corresponding segmented SQL output. Product-category units and item-level revenue can be summarized from `mart_product_performance`, but item revenue is not transaction gross revenue.

Do not run `sql/99_build_all.sql` for a reporting refresh. The marts already exist. Run it only for an intentional warehouse rebuild.

## Required source files

The following six marts are needed for the historical investigation and weekly reporting workflow:

| BigQuery table | Local export filename |
|---|---|
| `mart_daily_kpis` | `daily_kpis.csv` or `daily_kpis.parquet` |
| `mart_funnel_performance` | `funnel_performance.csv` or `funnel_performance.parquet` |
| `mart_product_performance` | `product_performance.csv` or `product_performance.parquet` |
| `mart_customer_cohorts` | `customer_cohorts.csv` or `customer_cohorts.parquet` |
| `mart_customer_rfm` | `customer_rfm.csv` or `customer_rfm.parquet` |
| `mart_device_performance` | `device_performance.csv` or `device_performance.parquet` |

Keep genuine exports under `data\curated\` locally. Do not commit raw customer-level exports or credentials.

## Direct BigQuery reads

The existing table reader uses Application Default Credentials and the BigQuery table-data API. It needs table read access (`bigquery.tables.getData`) on the required marts. It does not submit query jobs.

From Windows PowerShell:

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

## Local CSV or Parquet exports

Install the Parquet extra only when Parquet files are used:

```powershell
python -m pip install -e ".[dev,parquet]"
```

For CSV-only exports, install `.[dev]` instead.

Generate the three historical investigations:

```powershell
$sourceLabel = "GA4 sample mart exports: commerceiq-ecommerce-analytics.commerceiq_marts"
python scripts\run_investigations.py --source local --input-dir data\curated --contract config\metric_contract.example.json --data-label $sourceLabel --output-dir reports\investigations
```

Generate the seven-day report:

```powershell
$asOfDate = "2021-01-31"
python -m commerceiq.reporting.weekly_report --source local --input-dir data\curated --contract config\metric_contract.example.json --as-of $asOfDate --data-label $sourceLabel --output reports\weekly_report.md
```

For a later reporting week, change `$asOfDate` to the final calendar date of that week and regenerate from refreshed daily, product, funnel and customer mart exports. The report checks that all seven calendar dates and metric values are present before publishing period totals or means. The current public sample only covers 1 November 2020 through 31 January 2021, so later dates require a new source extract and compatible mart build.

The three investigation outputs are:

- `reports/investigations/01_product_engagement_vs_conversion.md`
- `reports/investigations/02_device_funnel_differences.md`
- `reports/investigations/03_customer_retention_and_repeat_purchase.md`

The customer report includes cohort retention at equal observed ages, one-time versus repeat customers (more than one canonical transaction), descriptive RFM summaries, and product-category units and item-level revenue. Product-category values are full-window aggregates because the product mart has no event-date field. They are not a seven-day slice. Item revenue can differ from canonical transaction gross revenue.

The weekly report is written to `reports/weekly_report.md`. Do not accept a report unless the data label, source row counts, date bounds and output values reflect the genuine source used for the run.

## Simulated recommendation-placement experiment

This experiment is hypothetical. It uses one randomized row per synthetic session. Control is the standard product presentation without recommendation placement. Treatment is a product presentation with a simulated placement. Purchase conversion is the primary outcome. Add-to-cart is a secondary diagnostic and revenue per assigned session is the commercial guardrail.

When `--baseline` is omitted, the command reads `mart_daily_kpis` and computes the observed GA4 sample session purchase rate as the session-weighted mean of the SQL-published daily purchase-conversion rates. The observed rate is used only as a planning baseline. The treatment MDE is a simulation assumption, not an estimated effect.

Read the baseline directly from BigQuery:

```powershell
python -m commerceiq.experimentation.evaluation --source bigquery --contract config\metric_contract.example.json --sessions 50000 --mde 0.005 --alpha 0.05 --power 0.80 --allocation 0.50 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

Or use the genuine local `daily_kpis.csv` / Parquet export:

```powershell
python -m commerceiq.experimentation.evaluation --source local --input-dir data\curated --contract config\metric_contract.example.json --sessions 50000 --mde 0.005 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

For a deliberate smoke test or assumption-only scenario, supply `--baseline` and a clear label. Do not describe that value as measured GA4 data:

```powershell
python -m commerceiq.experimentation.evaluation --baseline 0.025 --baseline-label "Illustrative assumption only, not GA4 source data" --sessions 30000 --mde 0.005 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

The generated JSON and Markdown remain under `reports/examples/` and are labelled simulated. They must not be copied into the historical business reports.

## Review and acceptance checks

Before accepting historical reports, review:

- The six mart row counts and available date coverage.
- The product action measures as item rows, not event or session counts.
- Funnel stage denominators and reconciliation to the SQL-published rates.
- Cohort first-observed purchase definition, censoring and comparison at equal cohort ages.
- RFM snapshot date, transaction frequency, recency and observed-window monetary values.
- Weekly date completeness, NULL handling and the calculation basis for each published period metric.
- Data provenance labels and the separation of historical GA4 observations from the simulated experiment.

Run the automated checks:

```powershell
python -m pytest
ruff check --select E4,E7,E9,F src scripts tests/python
python -m compileall -q src scripts tests/python
```

These checks validate code and deterministic fixtures. They do not authenticate to BigQuery, verify the current warehouse contents or execute a Power BI Desktop refresh.
