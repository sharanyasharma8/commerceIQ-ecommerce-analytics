# CommerceIQ E-commerce Analytics

An end-to-end e-commerce analytics case study built around Google's public, obfuscated GA4 sample dataset. The project demonstrates how nested web-analytics events can be transformed into a consistent analytical warehouse, explored with Python, and presented through a Power BI report.

The repository is organized around three connected components:

- **SQL warehouse:** source profiling, event and item staging, intermediate models, six analytical marts, and data-quality checks.
- **Python analytics:** reusable product, funnel, customer and reporting analysis, plus a separately simulated A/B experiment.
- **Power BI:** a source-controlled report and semantic model built on the curated marts.

> **Data scope:** the source is a historical public sample, not a live store feed. Its published observation window is **1 November 2020 to 31 January 2021**. Results describe this sample only and should not be presented as current e-commerce performance.

## Project overview

The workflow follows this path:

```text
Public GA4 ecommerce events_*
              |
              v
      SQL staging models
   event grain + item grain
              |
              v
     Intermediate models
 sessions | transactions | items
 customers | product attributes
              |
              v
      Six BigQuery marts
              |
       +------+------+
       |             |
       v             v
  Python analysis   Power BI report
  and reporting     and semantic model
```

The SQL models preserve the distinction between source events, item rows, sessions, customers and canonical transactions. Python and Power BI consume the shared mart contract rather than independently redefining source metrics.

## Data source

| Property | Description |
|---|---|
| Source project | `bigquery-public-data` |
| Source dataset | `ga4_obfuscated_sample_ecommerce` |
| Source tables | `events_YYYYMMDD` |
| Source grain | One row per exported GA4 event, with nested event parameters and item arrays |
| Observation window | 2020-11-01 through 2021-01-31 |
| Warehouse dialect | BigQuery Standard SQL |
| Curated dataset | `commerceiq_marts` |

The sample is obfuscated and may contain placeholder values, missing identifiers, nullable attributes and internal inconsistencies. Source coverage and data-quality limitations are measured rather than silently repaired.

See the [source audit](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/docs/source_audit.md) and [frozen data contract v1.0](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_contract.md).

## 1. SQL warehouse

The warehouse contains **13 models**:

| Layer | Models | Purpose |
|---|---:|---|
| Staging | 2 | Preserve event-level records and flatten repeated item arrays into item-grain rows |
| Intermediate | 5 | Build sessions, canonical transactions, transaction items, customer purchase summaries and product attributes |
| Marts | 6 | Publish stable analytical tables for downstream consumers |

### Consumer-facing marts

The six mart names and their v1.0 column names, types, grains and definitions form the shared downstream contract.

| Mart | Grain | Main contents |
|---|---|---|
| `mart_daily_kpis` | One row per event date | Event counts, users, sessions, purchase events, canonical transactions and gross revenue |
| `mart_funnel_performance` | Event date and device dimensions | Session reach across product view, add-to-cart, checkout and purchase stages |
| `mart_product_performance` | One row per product | Product item-row activity, units sold, item revenue and distinct viewer/buyer users |
| `mart_customer_cohorts` | Cohort month and activity month | First-observed-purchase cohorts and monthly purchase retention |
| `mart_customer_rfm` | One row per identified customer | Observed-window recency, transaction frequency and monetary value |
| `mart_device_performance` | Device category, operating system and browser | Session, user, purchase-session, transaction and gross-revenue measures |

### SQL entry points

The SQL implementation branch contains three convenient scripts:

| Script | Purpose |
|---|---|
| `sql/97_profile_all.sql` | Runs the five existing source-profiling queries and returns five result sets |
| `sql/99_build_all.sql` | Creates the output datasets and builds all 13 SQL models in dependency order |
| `sql/98_validate_all.sql` | Runs the event/item regression fixture and 20 data-quality checks |

For a fresh setup, profile the source, build the tables, then validate them. For tables that have already been built, rerun profiling and validation as needed; do not rebuild simply to repeat a data-quality review.

The [SQL execution guide](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/sql_execution.md) contains the project configuration, execution order, cost precautions and result interpretation. The [data-quality report](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_quality_report.md) records the evidence state and outstanding runtime checks.

## 2. Python analytics

The Python package provides reusable analysis against the six curated marts. It supports BigQuery access through Google Application Default Credentials and local CSV/Parquet extracts.

Implemented analysis areas include:

- **Product engagement:** compare product-view, add-to-cart and purchase item rows, units sold, item revenue and user counts.
- **Funnel and device analysis:** compare identified-session reach across device groups without assuming event ordering that the source cannot establish.
- **Customer analysis:** examine first-observed-purchase cohorts, repeat purchasing and observed-window RFM measures.
- **Reporting:** generate investigation summaries and a seven-day commerce performance report with source-date and completeness checks.
- **Data quality and statistics:** validate inputs, reconcile supported metrics, and calculate sample-size, power and confidence-interval statistics.

### Simulated experiment

The package also includes a reproducible, seeded A/B experiment simulation. It demonstrates random assignment, sample-ratio checks, power/sample-size analysis, two-proportion testing, confidence intervals and purchase/revenue guardrails.

The experiment uses generated synthetic observations. It is **not** an experiment run on the historical GA4 sample and must not be presented as measured customer behaviour.

See the [Python implementation and setup instructions](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-2-python-analytics/README.md).

## 3. Power BI reporting

The Power BI component is source-controlled as a Power BI Project (`.pbip`), with report definitions and semantic-model files maintained separately.

The report is organized into four analytical pages:

1. **Executive Overview** — daily business-level KPIs and revenue trends.
2. **Product Analytics** — item-level product engagement and product performance.
3. **Customer Intelligence** — cohort retention and observed-window customer measures.
4. **Funnel Diagnostics** — session-stage reach and device comparisons.

The semantic model reads the six curated BigQuery marts. It does not replace the SQL contract or introduce alternative definitions for the underlying metrics.

Open `CommerceIQ.pbip` from the Power BI implementation branch in Power BI Desktop. Configure the BigQuery connection and model parameters, refresh the tables, and review the rendered pages before treating the report as runtime-verified.

See the [Power BI refresh guide](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-3-powerbi/powerbi/data_source_and_refresh.md) and [dashboard usage guide](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-3-powerbi/powerbi/dashboard_usage_guide.md).

## Analytical and data-quality safeguards

The implementation deliberately keeps different counting units and financial measures separate.

- **Events are not sessions.** Event counts and identified-session counts answer different questions.
- **Session identity uses a pair.** A session requires both `user_pseudo_id` and `ga_session_id`. Incomplete keys are not fabricated.
- **Transactions require an identifier.** A purchase event without a non-empty transaction ID remains a purchase event, but it does not create a canonical transaction.
- **Event revenue is not item revenue.** Gross order revenue remains at event/transaction grain. Item revenue is used for product analysis and is never summed after unnesting in a way that multiplies order revenue.
- **Refunds are not silently netted.** Refund values are retained for quality checks; the gross revenue marts do not claim to be net revenue.
- **Funnel stages are reach measures.** A session can reach several stages. Timestamp ties and missing batch-order fields prevent unsupported claims of exact event sequence.
- **Cohorts are sample-window cohorts.** First purchase means first observed in this three-month sample, not necessarily lifetime first purchase. Later cohorts have less follow-up time.
- **RFM is observed-window RFM.** Monetary value is not customer lifetime value, and no unsupported score bands are added to the SQL contract.
- **Missing values remain visible.** Undefined rates remain NULL rather than being rewritten as zero. Missing source identifiers and dimensions are quantified through profiling and validation.

The product mart's action metrics are item-row counts, not event counts. The buyer-users/viewer-users ratio is descriptive and is not guaranteed to be a conversion probability.

## Repository layout

The full implementation is maintained in the workstream branches while the corresponding pull requests are reviewed.

| Area | Main files and folders |
|---|---|
| Source profiling | `sql/00_profiling/` |
| Staging models | `sql/10_staging/` |
| Intermediate models | `sql/20_intermediate/` |
| Analytical marts | `sql/30_marts/` |
| SQL quality checks | `sql/90_tests/` |
| SQL regression fixture | `sql/95_fixtures/` |
| Python package | `src/commerceiq/` |
| Python command-line scripts | `scripts/` |
| Python tests and fixtures | `tests/` |
| Analysis and example reports | `reports/` |
| Power BI report | `CommerceIQ.Report/` |
| Power BI semantic model | `CommerceIQ.SemanticModel/` |
| Data and execution documentation | `docs/` and `powerbi/` |

## Getting started

The implementation is split across three active workstream branches. Use the branch that contains the component you want to run; the open pull requests below show the current integration state.

### SQL / BigQuery

```bash
git clone https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics.git
cd commerceIQ-ecommerce-analytics
git switch work/account-1-sql-foundation
```

Open the SQL scripts in BigQuery Studio and use GoogleSQL. The build script is configured for the project `commerceiq-ecommerce-analytics`; adjust the destination project references if using another project. Review query estimates and keep the documented source date range unchanged unless the source audit and related checks are updated together.

Execution order:

1. `sql/97_profile_all.sql`
2. `sql/99_build_all.sql`
3. `sql/98_validate_all.sql`

Review every validation result set, not only the overall query-completed indicator. Keep job IDs and actual result values for the release record.

### Python

Switch to the Python branch:

```bash
git switch work/account-2-python-analytics
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install the package and development dependencies, then run the tests:

```bash
python -m pip install -e ".[dev]"
pytest
```

Optional BigQuery access requires the BigQuery extra and Application Default Credentials. See the Python README for the full local-extract and BigQuery instructions.

### Power BI

Switch to the Power BI branch and open `CommerceIQ.pbip` in Power BI Desktop:

```bash
git switch work/account-3-powerbi
```

Set the project and dataset parameters to match the BigQuery location containing `commerceiq_marts`, authenticate with the native Google BigQuery connector, and refresh the model. A source-file validation check does not replace a Desktop refresh or a review of the rendered report.

## Validation and project status

The implementation is being integrated through the following pull requests:

- [PR #1 — Python analytics](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/1)
- [PR #2 — SQL foundation and data-quality validation](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/2)
- [PR #3 — Power BI report and semantic model](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/3)

The SQL table build was previously reported as successful in the configured BigQuery Sandbox project. The latest strengthened SQL validation batch and source-profiling result sets still require execution and review. Until those current values are recorded, data-quality acceptance remains pending.

Python automated tests and Power BI source checks are maintained with their respective implementation branches. Power BI Desktop refresh, DAX execution against the live warehouse, numerical reconciliation and rendered-report review must be completed separately; source validation alone does not prove those runtime steps.

A green CI check or a successful SQL execution means that the checked code or query ran. It does not by itself establish that all data-quality results are PASS.

## Documentation

- [Source data audit](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/docs/source_audit.md)
- [Frozen analytical data contract v1.0](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_contract.md)
- [SQL execution guide](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/sql_execution.md)
- [Data-quality report](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_quality_report.md)
- [Python README and commands](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-2-python-analytics/README.md)
- [Power BI model documentation](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-3-powerbi/powerbi/model_documentation.md)
- [Power BI report specification](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-3-powerbi/powerbi/report_specification.md)

## Security and reproducibility

Do not commit service-account JSON files, access tokens, personal credentials, or downloaded raw source data. Use local environment configuration and Google Application Default Credentials for BigQuery access. Synthetic fixtures and simulated experiments must remain clearly labelled and separate from source-derived findings.
