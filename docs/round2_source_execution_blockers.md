# Round 2 — actual-data Python execution status

**Status as of 2026-12-06:** Account 1's SQL build has now been run successfully in the user's BigQuery Sandbox project, and all six mart tables have been materialised. The combined SQL validation script has also completed at the BigQuery statement-execution level. Account 2's remaining acceptance item is to run the Python investigations and weekly report against those real marts and preserve their outputs. That live Python run cannot be started from this ChatGPT execution environment because it has no Google ADC identity and the BigQuery connector is disabled by the account administrator.

## What has been completed upstream

The current Account 1 branch is
[`work/account-1-sql-foundation`](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/tree/work/account-1-sql-foundation)
(head `d8a67739b0fc6f2aabc482cf51aa04dfddde6020)). It contains:

- `sql/99_build_all.sql`: one-run build script; 16 statements processed successfully in project `commerceiq-ecommerce-analytics` (three dataset declarations plus 13 table builds).
- Three output datasets: `commerceiq_staging`, `commerceiq_intermediate`, and `commerceiq_marts`.
- All six consumer marts: daily KPIs, funnel performance, product performance, customer cohorts, customer RFM, and device performance.
- `sql/98_validate_all.sql`: the combined event/item regression fixture and 20 numbered SQL checks. The user reports that the batch completed with green statement-execution checks.

**Important evidence limit:** successful SQL statement execution does not mean every data-quality result is PASS. Account 1's current `docs/data_quality_report.md` confirms that the returned result sets (including FAIL/WARN/REVIEW outcomes), job IDs, row counts and reconciliation deltas have not yet all been reviewed and recorded. Do not claim full source-data validation until those result rows are inspected. The original SQL-side checks are described in Account 1's data-quality report and execution guide.

## Account 2's verified implementation state

- The Python package reads the six exact v1.0 mart tables through BigQuery using Application Default Credentials (ADC), or from six CSV/Parquet exports.
- The product mart adapter uses the final frozen fields `product_view_item_rows`, `add_to_cart_item_rows`, and `purchase_item_rows`. Those aliases are scoped to `product_performance`; daily mart event counts retain their event-grain names.
- Fixture headers cover all six SQL output schemas. The Python tests exercise the product alias, daily event-field preservation, cohort/RFM, device/funnel, and weekly-report paths.
- The latest CI workflow runs the tests on Python 3.10, 3.11 and 3.12, plus compilation and fixture-backed CLI smoke tests. This is offline integration evidence, not real GA4 analysis.

## Exact blocker in this ChatGPT execution environment

The project and mart tables now exist. The remaining limitation is access from this runtime:

- `BIGQUERY_PROJECT` is not set in this runtime.
- No Google Application Default Credentials identity is available.
- The `gcloud` CLI is not installed.
- The provider-native BigQuery connector is disabled by the account administrator and cannot be enabled from this task.
- No CSV/Parquet exports of the six real mart tables are attached or otherwise available in this runtime.

I therefore cannot issue a BigQuery read job from this environment or truthfully generate numerical source-backed findings. The three committed investigation reports remain explicitly pending the Python read, not pending SQL mart creation. Synthetic fixtures and the simulated A/B experiment are not substitutes for the historical GA4 data.

## Reproducible final Python run

Run these commands in the user's authenticated environment with ADC. The project ID and dataset are known; the identity needs BigQuery Job User on project `commerceiq-ecommerce-analytics` and BigQuery Data Viewer on `commerceiq_marts` (or equivalent read-only access).

```bash
pip install -e ".[bigquery]"
export BIGQUERY_PROJECT="commerceiq-ecommerce-analytics"
gcloud auth application-default login

python scripts/run_investigations.py \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --output-dir reports/investigations

python -m commerceiq.reporting.weekly_report \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --as-of 2021-01-31 \
  --output reports/weekly_report.md
```

On Windows PowerShell:

```powershell
$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
gcloud auth application-default login
```

The investigations require these five marts: `product_performance`, `funnel_performance`, `device_performance`, `customer_rfm`, and `customer_cohorts`. The weekly report additionally requires `daily_kpis`. The scripts fail explicitly on empty/missing marts and do not generate placeholder findings.

### Export alternative

Export the six actual tables from BigQuery Studio as CSV or Parquet to `data/curated/` with these logical filenames:

- `daily_kpis.csv`
- `funnel_performance.csv`
- `product_performance.csv`
- `customer_cohorts.csv`
- `customer_rfm.csv`
- `device_performance.csv`

Then run the same commands with `--source local --input-dir data/curated`. Exported files must be the actual materialised mart results, not the committed synthetic fixtures.

## Reporting and interpretation limits

- Product v1.0 contains item-row action counts and distinct view/buyer users, but no denominator-aligned product add-to-cart rate, product price or price band. No such metric is inferred.
- Funnel rates are consumed from SQL unchanged. The stage reach measures are not strictly ordered event-transition probabilities.
- Cohort rows are sparse by design and right-censored; compare only equal months-since-first-purchase.
- RFM is bounded by the observed historical sample window, not lifetime or predictive value.
- Weekly AOV is shown as the mean of seven daily SQL AOV values only when all seven dates and values are available. The contract does not expose the non-null-revenue transaction denominator needed for valid weighted weekly AOV.
- Device identifier coverage is not published in the six marts; use Account 1's profiling results to quantify exclusions before making population-wide device claims.

Once the ADC-backed Python run or six actual mart exports are available, replace the pending reports with generated source-backed findings and retain the query/job metadata. Do not mark the live-data acceptance criterion complete merely because this source-execution guide exists.
