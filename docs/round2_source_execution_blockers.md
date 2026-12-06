# Round 2 — real-data execution blocker

**Status: the Python integration is implemented and aligned to Account 1's frozen contract; live source execution is blocked on authenticated BigQuery access and target-project setup.**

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

## Exact steps required to finish live execution

1. Use a GCP project with the BigQuery API enabled. The source dataset is public; no copy of the raw GA4 source is required. Set `BIGQUERY_PROJECT` to this project ID because it owns the destination datasets/tables.
2. Authenticate in an environment that has ADC, for example with `gcloud auth application-default login`. To build the marts, the identity needs BigQuery Job User on the project and permission to create/replace tables in `commerceiq_staging`, `commerceiq_intermediate`, and `commerceiq_marts` (for example, BigQuery Data Editor on those destination datasets). To run the Python reader later, it needs BigQuery Job User and Data Viewer access to `commerceiq_marts`.
3. Execute Account 1's SQL in the order in `work/account-1-sql-foundation/docs/sql_execution.md`: setup; profiling/schema gate; staging; intermediate models; six files in `sql/30_marts/`; then the SQL quality/reconciliation suite in `sql/90_tests/`. Keep the source date filter and do not skip the schema gate.
4. In the same authenticated environment, install the Python extras and run the investigations and weekly report.

```bash
pip install -e ".[bigquery]"
export BIGQUERY_PROJECT="your-gcp-project"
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
`$env:BIGQUERY_PROJECT = "your-gcp-project"`.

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
