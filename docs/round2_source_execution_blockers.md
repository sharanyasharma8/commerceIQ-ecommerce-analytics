# Round 2 — actual-data Python execution status (archived)\n\n**Superseded:** use [`round3_actual_data_execution.md`](round3_actual_data_execution.md) for the current access check, CI status and Windows PowerShell export route.

**Status as of 2026-12-06:** Account 1 successfully materialised the six marts in BigQuery Sandbox project `commerceiq-ecommerce-analytics`. Account 2's implementation is tested and contract-aligned. The remaining acceptance work has two external parts: Account 1 must rerun its latest strengthened SQL validation batch and execute the five source-profiling queries; then Account 2 must read the six real marts and generate source-backed investigations and the weekly report. Neither live execution can be completed from this ChatGPT runtime because Google ADC is unavailable and the provider-native BigQuery connector is disabled by the account administrator.

## Current Account 1 execution state

The latest Account 1 SQL branch is
[`work/account-1-sql-foundation`](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/tree/work/account-1-sql-foundation)
(head `32846ccaa3464ed175a919c706185a091df5d159`).

- The successful build evidence is recorded at commit `44f963104c38dcca6a5796699664c59c522a5a11`: `sql/99_build_all.sql` completed with 16 statements (three dataset declarations and 13 staging/intermediate/mart table builds). The latest Account 1 branch has no subsequent edits to `sql/99_build_all.sql`, the staging/intermediate model definitions, or the six mart model files. Thus the materialised six-mart schema/model build corresponds to the current downstream contract.
- The user also ran an earlier `sql/98_validate_all.sql` version to statement completion. However, Account 1 subsequently strengthened the validation suite (exact session/transaction key-set checks, cohort/RFM cutoff and denominator checks, item parent/offset integrity, and expanded required-source schema fields) and rebuilt the combined batch.
- **The current `sql/98_validate_all.sql` at Account 1 head `32846ccaa3464ed175a919c706185a091df5d159` has not been rerun in BigQuery.** Its result sets must be reviewed after that run. The old successful statement-execution record does not validate the updated tests.
- All five source-profiling queries remain pending: `00_schema_inventory.sql`, `01_event_inventory.sql`, `02_identifier_coverage.sql`, `03_nested_parameter_item_coverage.sql`, and `04_source_duplicate_rows.sql`. These are needed to quantify source schema, date/event coverage, identifier loss, parameter/item value availability and exact source duplicates.
- Account 1's latest `docs/data_quality_report.md` explicitly says that the validation outputs, row counts/statuses, query job IDs and revenue reconciliation deltas are not yet recorded. It does not claim that every check returned PASS.

**Required upstream evidence before data-quality sign-off:** run the current Account 1 `sql/98_validate_all.sql`; review every returned FAIL/WARN/REVIEW/UNAVAILABLE status; resolve or document FAILs; run the five profiling queries; and record their actual outputs, job IDs, counts, revenue deltas and limitations in Account 1's data-quality report. Do not infer PASS from a green query-execution status.

## Account 2 integration and offline verification

- The Python package reads the six exact v1.0 mart tables through BigQuery using Application Default Credentials (ADC), or from six CSV/Parquet exports.
- Product analysis consumes the final frozen source fields `product_view_item_rows`, `add_to_cart_item_rows`, and `purchase_item_rows` directly. The contract adapter keeps these distinct from the daily mart's event-grain `product_view_events`, `add_to_cart_events`, and `purchase_events` selectors; product rows are not renamed into event-sounding aliases.
- Fixture headers match all six Account 1 mart output schemas. Tests verify product alias scope, preservation of daily event counts, cohort/device SQL-rate formulas, data validation, weekly coverage gates, and report generation.
- Latest exact-head PR CI on Account 2 commit `800bf1ee2191ba03421f820de795e47d55f8de8b`: 50 tests passed on Python 3.10, 3.11 and 3.12; compileall passed; fixture-backed investigations, weekly report, and simulated experiment CLIs all succeeded. This is offline integration evidence, not actual GA4 analysis.

## Exact blocker in this ChatGPT execution environment

The GCP project and mart tables exist, but this runtime cannot read them:

- `BIGQUERY_PROJECT` is not set in this runtime.
- No Google Application Default Credentials identity is available.
- The `gcloud` CLI is not installed.
- The provider-native BigQuery connector is disabled by the account administrator and cannot be enabled from this task.
- No CSV/Parquet exports of the six actual mart tables are attached or otherwise available in this runtime.

Therefore the Python investigations and weekly report cannot be executed against live marts here, and no numerical GA4 findings or live SQL/Python reconciliation are claimed. The three committed investigation reports remain explicitly pending the actual mart read. Synthetic fixtures and the simulated A/B experiment are not substitutes for historical GA4 evidence.

## Reproducible run after Account 1 validation review

In the user's authenticated environment, use the existing project `commerceiq-ecommerce-analytics`. The querying identity needs BigQuery Job User on that project and BigQuery Data Viewer on `commerceiq_marts` (or equivalent least-privilege access).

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

The investigations require five marts: `product_performance`, `funnel_performance`, `device_performance`, `customer_rfm`, and `customer_cohorts`. The weekly report additionally requires `daily_kpis`. The scripts fail explicitly on empty/missing marts and do not generate placeholder findings.

### CSV/Parquet export alternative

After the latest SQL validation/profile results are reviewed, export the six actual tables from BigQuery Studio to `data/curated/` with these filenames:

- `daily_kpis.csv`
- `funnel_performance.csv`
- `product_performance.csv`
- `customer_cohorts.csv`
- `customer_rfm.csv`
- `device_performance.csv`

Then run the same commands with `--source local --input-dir data/curated`. The exports must contain actual materialised mart rows, not the synthetic test fixtures.

## Contract and reporting limits

- Product v1.0 has item-row action counts and distinct view/buyer users, but no denominator-aligned product add-to-cart rate, product price or price band. No such metric is inferred.
- Funnel rates are consumed from SQL unchanged. Session-stage reach measures are not proven sequential event transitions.
- Cohort output is sparse and right-censored; comparisons use equal observed cohort age.
- RFM describes the observed sample window, not lifetime or predictive value.
- Weekly AOV is the mean of daily SQL AOV values; it is not reconstructed as a weighted weekly AOV because the non-null-revenue transaction denominator is not published.
- Weekly period means require all seven dates and values for the relevant metric. Partial weeks or incomplete metric coverage are reported as unavailable.
- Device identifier coverage is not published in the six marts and needs Account 1's profiling output before broad population claims.

Do not mark live Account 2 source analysis complete until the updated Account 1 validation/profile evidence is reviewed and the Python reports have been generated from actual mart rows.
