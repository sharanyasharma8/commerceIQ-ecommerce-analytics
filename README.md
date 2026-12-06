# CommerceIQ E-commerce Analytics

A reusable Python analytics package for Account 1's curated GA4 BigQuery marts, descriptive customer and product analysis, statistical experimentation, and repeatable seven-day reporting.

## Shared SQL contract and source data

The canonical downstream interface is **Account 1's frozen version 1.0 contract** in [the Account 1 SQL foundation branch](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_contract.md). The package is aligned to its six marts:

- `mart_daily_kpis`
- `mart_funnel_performance`
- `mart_product_performance`
- `mart_customer_cohorts`
- `mart_customer_rfm`
- `mart_device_performance`

`config/metric_contract.example.json` maps those mart names and exact column names. Set `BIGQUERY_PROJECT` to the GCP project that hosts `commerceiq_marts` (or replace `YOUR_GCP_PROJECT` in a private contract copy); do not rename or redefine source KPIs in Python. The example adapter resolves `YOUR_GCP_PROJECT` from `BIGQUERY_PROJECT`. The source audit is in [Account 1's SQL foundation branch](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/source_audit.md). It documents the GA4 obfuscated sample ecommerce export and the 2020-11-01 through 2021-01-31 published observation window. Account 1's SQL foundation is on the separate [`work/account-1-sql-foundation` branch](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/tree/work/account-1-sql-foundation). The latest Account 1 branch is `32846ccaa3464ed175a919c706185a091df5d159`. Its 16-statement build successfully materialised all six marts in BigQuery Sandbox project `commerceiq-ecommerce-analytics`. The validation batch and item profiler were most recently extended again (including null refund/item-price coverage) and the newest `sql/98_validate_all.sql` still needs to be rerun and reviewed; the five source-profiling queries also remain pending. A successful SQL statement is not the same as data-quality PASS. After that, the remaining Account 2 source-data step is the Python read and report run against the real tables. This ChatGPT execution environment has no ADC identity and the BigQuery connector is disabled by the account administrator. Details and exact commands are in [`docs/round2_source_execution_blockers.md`](docs/round2_source_execution_blockers.md).

**Important v1.0 contract limitations:** `mart_product_performance` publishes item-row `product_view_item_rows`, `add_to_cart_item_rows`, and `purchase_item_rows`, plus distinct `product_view_users` / `buyer_users`; Python analysis consumes those item-row columns under their exact SQL names, separately from daily event counts; it does not publish a product add-to-cart conversion-rate field or price band. Python therefore compares the supplied counts and does not invent a denominator or price band. `mart_daily_kpis` publishes daily AOV but not the number of transactions with non-null revenue required to construct a valid weekly weighted AOV, so the weekly report presents the mean of daily SQL AOV values instead of redefining the KPI. Customer segments are explicitly descriptive RFM bands; the SQL contract does not publish segment labels.

## Package layout

- `src/commerceiq/data_access/`: optional BigQuery access using Application Default Credentials.
- `src/commerceiq/data_loading.py`: CSV/Parquet and BigQuery data loading.
- `src/commerceiq/quality.py`: schema, key, date, range and rate validation.
- `src/commerceiq/analysis/`: product/funnel, cohort and customer RFM summaries.
- `src/commerceiq/experimentation/`: separate deterministic synthetic A/B generation and evaluation.
- `src/commerceiq/statistics.py`: power, sample size, confidence intervals and explicit reconciliation helpers.
- `src/commerceiq/reporting/`: investigations and seven-day Markdown reporting.
- `tests/python/`: deterministic tests that do not connect to BigQuery.
- `tests/fixtures/`: small synthetic fixture files matching the v1.0 mart schemas.

## Local setup

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Optional BigQuery support:

```bash
pip install -e ".[bigquery]"
gcloud auth application-default login
```

Set `BIGQUERY_PROJECT` to the project hosting `commerceiq_marts` and authenticate using `gcloud auth application-default login`. The querying identity needs BigQuery Job User and BigQuery Data Viewer (or equivalent) permissions. Do not commit keys or credentials. Install the Parquet extra if required: `pip install -e ".[parquet]"`.

## Run against curated Account 1 outputs

The local loader expects files named after the logical view keys in the contract, with `.csv` or `.parquet` extensions. For example:

```bash
python scripts/run_investigations.py --source local --input-dir data/curated --contract config/metric_contract.json
python -m commerceiq.reporting.weekly_report --source local --input-dir data/curated --contract config/metric_contract.json --as-of 2021-01-31 --output reports/weekly_report.md
```

For BigQuery, pass `--source bigquery` and use a configured contract. BigQuery access reads the configured views and does not alter or refresh source tables. No scheduler fetches new transactions.

For the three investigations, the local input folder must contain `product_performance`, `funnel_performance`, `device_performance`, `customer_rfm`, and `customer_cohorts`. The weekly report additionally expects `daily_kpis`. A separate `device_performance` view is included in the contract for additional device-level summaries.

## Simulated A/B experiment

```bash
python -m commerceiq.experimentation.evaluation --users 20000 --baseline 0.10 --mde 0.015 --seed 42
```

The experiment is **simulated** and intentionally isolated from all GA4 reporting inputs. It evaluates a user-randomized product recommendation-placement test, sample size/power, sample-ratio mismatch, two-proportion outcomes, confidence intervals, effect sizes, and purchase/revenue guardrails. See [`docs/experiment_methodology.md`](docs/experiment_methodology.md) and the fixed-seed [`simulated experiment readout`](reports/examples/simulated_experiment_readout.md). The result is statistically significant for add-to-cart but below the configured practical-effect threshold.

## Example reporting output

`reports/examples/weekly_report_fixture.md` demonstrates the layout using clearly labelled synthetic fixtures shaped to the v1.0 marts. It is not a measured result from the published GA4 sample. Regenerate with:

```bash
python scripts/generate_fixture_report.py
```

## Testing

```bash
pytest
python -m compileall -q src scripts tests/python
```

The automated suite uses deterministic small CSV fixtures and an injected fake BigQuery client. Tests do not require personal credentials or a cloud connection.

## Round 3 actual-data completion status

The Python implementation, rate-to-count validation, report generators and CI checks are complete. The latest Account 1 build materialised all six marts in `commerceiq-ecommerce-analytics.commerceiq_marts`, but its newest SQL validation batch and five source-profiling queries still need execution/review. This ChatGPT runtime has no ADC credentials or `gcloud` CLI, and the BigQuery connector is disabled by the account administrator. No actual mart exports are attached, so genuine GA4 investigation and weekly reports have not been generated here. Do not interpret synthetic fixtures or the simulated A/B experiment as GA4 evidence. The direct BigQuery and Windows PowerShell CSV/Parquet routes are in [docs/round3_actual_data_execution.md](docs/round3_actual_data_execution.md).
