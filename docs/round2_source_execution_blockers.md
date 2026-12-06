# Round 2 — real-data execution blocker

**Status as of 2026-12-06:** The Python integration is implemented and aligned to Account 1's frozen contract. The user has created the GCP Sandbox project `commerceiq-ecommerce-analytics`, materialised all six marts successfully (16-statement build: three datasets plus 13 tables), and run the combined validation batch to SQL completion. The individual validation output rows still need review. Account 2's remaining blocker is now the **actual Python analysis/weekly-report run against those materialised marts**, not SQL table creation.

## Current project execution state

The successful user-run BigQuery build clears the previous destination-project/materialisation blocker. The canonical tables now live under `commerceiq-ecommerce-analytics.commerceiq_marts`. The validation batch also completed with green statement execution checks; this proves the test SQL executed, but not that all returned data-quality statuses are PASS. Account 1 is recording that evidence separately.

Account 2's Python CI remains green (45 tests each on Python 3.10, 3.11 and 3.12, plus compile and fixture-backed CLI checks). These tests are not source-backed GA4 analysis. Account 2 still needs to run the three investigations and seven-day report against the actual six marts and preserve generated outputs.

## What was verified

Account 1's SQL foundation exists on branch
[`work/account-1-sql-foundation`](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/tree/work/account-1-sql-foundation)
(at branch head `d8a67739b0fc6f2aabc482cf51aa04dfddde6020`). It contains the build path, not just profiling queries:

- `sql/00_setup.sql` creates the staging, intermediate and marts datasets;
- `sql/10_staging/` builds event-grain and event-item staging tables;
- `sql/20_intermediate/` builds sessions, transactions, customer purchases, transaction items and products;
- `sql/30_marts/` contains all six contracted mart models;
- `sql/90_tests/` contains the SQL data-quality and contract suite.

The Account 1 branch's `docs/sql_execution.md` documents the build order and the public source:
`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`, with the documented sample window 2020-11-01 through 2021-01-31. The sample source is public, but BigQuery still requires a query project with the BigQuery API enabled; the SQL also materialises destination tables in that project. The Account 1 branch's `docs/data_quality_report.md` explicitly states that its live profiling/build checks have not yet been executed.

The Account 1 model branch is separate from `main` and is not merged by this Account 2 PR. Its six mart definitions can be executed from that branch in BigQuery; the Python PR does not change Account 1-owned SQL.

The final Account 1 product mart names its action columns `product_view_item_rows`, `add_to_cart_item_rows`, and `purchase_item_rows`. The Python contract adapter maps those exact source fields into the existing Python logical names. Investigation A now labels and displays them as item-row counts, not total event counts. This compatibility is covered by a regression test.

## What is still unavailable in this execution environment

- `BIGQUERY_PROJECT` is not set.
- No Google Application Default Credentials identity is available.
- The `gcloud` CLI is not installed here.
- The BigQuery connector is disabled by the account administrator, so no provider-native BigQuery query tool is available in this chat.
- No six-mart CSV/Parquet extracts have been supplied.

Therefore no BigQuery job can be launched from this execution environment, and no source-backed GA4 metrics can be produced or reconciled here. The three investigation files remain explicitly marked as awaiting source execution. The local fixtures are synthetic test data only.

## Exact steps required to finish live Python execution

1. Use the existing GCP Sandbox project `commerceiq-ecommerce-analytics`; the destination tables are already materialised in `commerceiq_marts`. The raw source remains the public dataset `bigquery-public-data.ga4_obfuscated_sample_ecommerce`.
2. Run the Python commands in an environment with Google Application Default Credentials (ADC), for example after `gcloud auth application-default login`. The identity needs BigQuery Job User on project `commerceiq-ecommerce-analytics` and BigQuery Data Viewer access to its `commerceiq_marts` dataset. No source-table write permissions are needed for the Python reader.
3. The user has already executed Account 1's `sql/99_build_all.sql` build and `sql/98_validate_all.sql` validation batch in BigQuery Studio. Do not rerun the build as part of Account 2's task. Review Account 1's output-status evidence before using the marts for final claims.
4. In the same authenticated environment, install the Python extras and run all three investigations and the seven-day report using the actual materialised marts. Save the generated report outputs and the execution evidence in the repository.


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

On Windows PowerShell, set the project with
`$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"`.

### Local-extract alternative

Instead of authorising this Python process to query BigQuery, export the six actual materialised marts as CSV or Parquet with these exact file names under `data/curated/`:

- `daily_kpis.csv`
- `funnel_performance.csv`
- `product_performance.csv`
- `customer_cohorts.csv`
- `customer_rfm.csv`
- `device_performance.csv`

Then run the same scripts with `--source local --input-dir data/curated`. These must be real outputs from Account 1's SQL models; the synthetic test fixtures are not substitutes.

## Contract and interpretation limits retained

- Product v1.0 has item-row action counts and distinct view/buyer users, but no denominator-aligned product add-to-cart rate, product price or price band. No such fields are inferred.
- Funnel rates are consumed from SQL without Python recomputation. Stage reach measures are not strict ordered transition probabilities.
- Cohort rows are sparse by design; compare only equal months-since-first-purchase. Recent cohorts are right-censored at the sample cutoff.
- RFM measures are observed-window values, not lifetime or predictive value.
- Weekly AOV is the mean of daily SQL AOV values because the marts do not publish the non-null-revenue transaction denominator needed for a valid seven-day weighted AOV. Period comparisons are suppressed unless both full seven-day windows have complete metric coverage.
- Device identifier-coverage percentages are not fields in the six marts. Use Account 1's profiling outputs to quantify excluded/unknown sessions before treating device comparisons as population-representative.

No synthetic observations or simulated-experiment outputs should be added to the historical weekly report.
