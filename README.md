# CommerceIQ Ecommerce Analytics

CommerceIQ is an end-to-end ecommerce analytics and reporting project built on Google's public GA4 ecommerce sample. It transforms nested event exports into a governed set of analytical tables, produces reproducible Python investigations and statistical experiment evaluations, and provides a four-page Power BI report.

The project includes the complete SQL transformation layer, six frozen v1.0 marts plus one versioned v1.1 funnel-segmentation mart, a Python analytics package, an automated test suite, a source-controlled Power BI semantic model and report, and metric-level documentation.

## Data source

- Source: `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
- Observation window: 1 November 2020 to 31 January 2021
- Source grain: one row per exported GA4 event, with nested event parameters and item arrays
- Warehouse: BigQuery Standard SQL
- Curated dataset: `commerceiq_marts`

The source is a public, obfuscated sample with possible placeholder values, incomplete identifiers, and internal inconsistencies. Findings describe this historical sample and must not be presented as current store performance.

## What the project delivers

### SQL warehouse

The SQL pipeline contains:

- Two staging tables that preserve event grain and event-item grain separately.
- Six intermediate models for sessions, canonical transactions, transaction items, customer purchase history, product attributes and session-category funnel reach.
- Six frozen v1.0 marts plus one additive v1.1 consumer-facing extension:
  - `mart_daily_kpis`
  - `mart_funnel_performance`
  - `mart_product_performance`
  - `mart_customer_cohorts`
  - `mart_customer_rfm`
  - `mart_device_performance`
  - `mart_funnel_segment_performance` (version 1.1 extension)
- Six source profiler modules, a frozen 66-column v1.0 contract, a separate 14-column v1.1 extension contract, 25 data-quality checks and an event/item revenue-grain regression fixture.
- Single-run entry points for building, profiling and validating the warehouse.
- A configurable raw-source view that supports the public BigQuery wildcard tables or a Parquet snapshot in Google Cloud Storage.
- Partitioned and clustered event staging, compact-hash duplicate grouping and consolidated extraction of nested event parameters.

### Cloud Storage landing

The optional GCS landing workflow exports the bounded GA4 source window to
Snappy-compressed Parquet in a unique UTC-stamped snapshot folder. It verifies
the new snapshot through a temporary external table before updating the stable
external-table reference and switching the raw-source view. Failed verification
does not switch the source view, and older snapshots remain available for
reproducible rebuilds. See [the GCS landing guide](docs/gcs_landing.md) for
setup, permissions, retention and cost controls. The default path remains the
public BigQuery source.

### Python analytics

The Python package currently reads the six frozen v1.0 marts from BigQuery using Application Default Credentials or from local CSV and Parquet extracts. The v1.1 funnel-segment mart is a separate SQL output. The Power BI semantic model imports it for category, device and first-user acquisition analysis; the Python package continues to read the six frozen v1.0 marts. It provides:

- Product engagement and item-row activity analysis.
- Device-level shopping funnel comparisons.
- Monthly customer retention, repeat purchasing and observed-window RFM analysis.
- A seven-day commerce performance report with complete-period checks and source-date coverage.
- Data-quality validation and SQL metric reconciliation helpers.
- A reproducible experiment evaluation workflow with sample-size and power calculations, sample-ratio mismatch checks, confidence intervals, effect sizes and purchase/revenue guardrails.

The experiment workflow uses explicitly generated synthetic observations. It demonstrates the statistical methods and is not a result from the historical GA4 sample.

### Power BI reporting

The source-controlled Power BI project contains four report pages:

1. Executive Overview
2. Product Analytics
3. Customer Intelligence
4. Funnel Diagnostics

The report definition includes 39 visuals, a semantic model with 53 explicit measures, seven BigQuery Import tables (six frozen v1.0 marts plus the additive v1.1 funnel-segmentation mart), two date dimensions and five date relationships. Funnel Diagnostics supports product category, device and first-user source/medium analysis at session-category-pair grain. The semantic model and report are maintained as PBIP, PBIR and TMDL source files.

The project must be opened and refreshed in Power BI Desktop before producing the final binary `.pbix` handoff. Source validation is not a substitute for a Desktop refresh or visual review.

For the GCS-backed raw landing and repeatable BigQuery staging performance comparison, see [Cloud Storage landing](docs/gcs_landing.md) and [SQL performance benchmark](docs/sql_performance_benchmark.md). The [GCP runtime acceptance guide](docs/gcp_runtime_acceptance.md) explains how to configure keyless GitHub Actions authentication and retrieve a real parity/metrics artifact.

## Presenting the project

For a recruiter-friendly walkthrough, architecture narrative, five-minute demo order and interview Q&A, see [the CommerceIQ portfolio presentation guide](docs/portfolio_presentation.md). A separate PowerPoint deck is also provided with the project handoff.

## Architecture

```text
Public GA4 events_*
       |
       +--------------------------+
       |                          |
       v                          v
BigQuery raw-source view    Optional Cloud Storage
(default source)            Snappy Parquet snapshot
       |                          |
       |                    BigQuery external table
       |                          |
       +-----------+--------------+
                   |
                   v
        Configurable raw-source view
                   |
                   v
      Partitioned and clustered staging
                   |
                   v
Sessions, transactions, transaction items,
customer purchases and product dimension
                   |
                   v
Six frozen v1.0 BigQuery marts plus one additive v1.1 funnel-segmentation mart
                   |
       +-----------+--------------------+
       |                                |
       v                                v
Python investigations             Power BI report
and experiment methods            and semantic model

Baseline staging + parity checks + BigQuery job metrics
validate the query-optimisation work.
```

## Metric and data-quality safeguards

The model keeps distinct counting units separate:

- Events are not sessions.
- Pseudonymous users are not guaranteed to be unique people.
- Transactions require a non-empty transaction identifier.
- Product action measures count item rows, not total events.
- Event-level purchase revenue is never summed after item unnesting.
- Item revenue remains separate from transaction revenue.
- Purchase revenue is gross of refunds. Refunds are profiled but are not subtracted.
- Funnel measures describe session-stage reach. They do not prove ordered transitions.
- Cohorts represent the first purchase observed in the three-month sample.
- RFM values describe the observed sample window and are not lifetime value.
- Undefined rates remain NULL rather than being replaced with zero.

The exact names, types, grains and semantics of the six original marts are defined in the v1.0 data contract (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/docs/data_contract.md). The additional funnel-segmentation mart is documented as a separate v1.1 extension and does not change the original 66 columns.

## Repository structure

| Path | Purpose |
|---|---|
| `sql/00_profiling/` | Source schema, event, identifier, item and duplicate profiling |
| `sql/10_staging/` | Event-level and event-item staging models |
| `sql/20_intermediate/` | Session, transaction, customer and product models |
| `sql/30_marts/` | Six frozen marts and the additive funnel-segmentation mart |
| `sql/90_tests/` | Data-quality and contract checks |
| `sql/95_fixtures/` | Small regression fixture for event/item revenue grain |
| `sql/97_profile_all.sql` | Single-run source profiling batch, including category and acquisition scope coverage |
| `sql/98_validate_all.sql` | Single-run validation batch with 25 checks |
| `sql/99_build_all.sql` | Full 15-model warehouse build |
| `src/commerceiq/` | Reusable Python analytics package |
| `scripts/` | Command-line analysis and report entry points |
| `tests/` | Python fixtures and automated tests |
| `reports/` | Investigation, weekly-report and experiment outputs |
| `CommerceIQ.Report/` | Four-page Power BI report definition |
| `CommerceIQ.SemanticModel/` | Power BI tables, relationships, measures and queries |
| `powerbi/validation/` | Independent SQL and DAX reconciliation references |
| `docs/` | Source audit, data dictionary, metric dictionary and execution guides |

## Getting started

### 1. Profile the source

Run `sql/97_profile_all.sql` (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/sql/97_profile_all.sql) to inspect the source schema, event coverage, identifiers, nested parameters, item fields and exact duplicate records. Review query estimates before execution and preserve all five result sets. This step reads the public source and does not build or modify the curated tables.

### 2. Build the BigQuery tables

The single-run build script is configured for project `commerceiq-ecommerce-analytics`. It creates the staging, intermediate and mart datasets in the US location and builds all 15 models in dependency order. To add the funnel-segmentation extension to the existing warehouse without rebuilding the original 13 tables, use `sql/99_build_funnel_segment_performance.sql`.

Open `sql/99_build_all.sql` (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/sql/99_build_all.sql) in BigQuery Studio, select the entire script and run it with GoogleSQL. To use another project, replace the configured project ID in the script before execution.

The original warehouse build was reported successful in BigQuery Sandbox on 6 December 2026 with three dataset declarations and 13 table builds. The additive session-category bridge and funnel-segment mart require the focused build script and have not been runtime-verified in this record.

### 3. Validate the warehouse

Run `sql/98_validate_all.sql` (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/sql/98_validate_all.sql) after the initial build or after an intentional model change. It contains the event/item regression fixture and all 25 data-quality checks. For an existing warehouse, run this validation batch without rebuilding the tables.

Review every result set. A green SQL execution status confirms that a statement ran; it does not mean every returned data-quality status is PASS. Record actual job IDs, counts, reconciliation values and PASS, FAIL, WARN or REVIEW outcomes in the data-quality report (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/docs/data_quality_report.md).

### 4. Run Python analytics

For the complete Windows PowerShell route, including direct BigQuery access and CSV/Parquet exports, see the source data execution guide (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/docs/source_data_execution.md).

Install the package and development tools:

```bash
python -m pip install -e ".[dev]"
```

For BigQuery access, install the optional connector dependencies:

```bash
python -m pip install -e ".[bigquery]"
```

Authenticate with Google Application Default Credentials, then set the project. On Windows PowerShell, use `$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"`; on macOS or Linux, use `export BIGQUERY_PROJECT="commerceiq-ecommerce-analytics"`.

```bash
gcloud auth application-default login
export BIGQUERY_PROJECT="commerceiq-ecommerce-analytics"
```

Run the investigations:

```bash
python scripts/run_investigations.py \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --output-dir reports/investigations
```

Run the seven-day report:

```bash
python -m commerceiq.reporting.weekly_report \
  --source bigquery \
  --contract config/metric_contract.example.json \
  --as-of 2021-01-31 \
  --output reports/weekly_report.md
```

The Python reader loads existing tables directly. The authenticated identity needs BigQuery Data Viewer access to the six tables in `commerceiq_marts`; this path does not create query jobs. The SQL profiling and validation scripts do create query jobs and require the corresponding project permission. For local extracts, install the Parquet extra when needed and use `--source local --input-dir data/curated`.

### 5. Open the Power BI report

After the v1.1 segment mart has been built with `sql/99_build_funnel_segment_performance.sql`, open `CommerceIQ.pbip` in the current 64-bit Power BI Desktop. Set these semantic-model parameters:

| Parameter | Value |
|---|---|
| `pBillingProjectId` | `commerceiq-ecommerce-analytics` |
| `pDataProjectId` | `commerceiq-ecommerce-analytics` |
| `pMartsDataset` | `commerceiq_marts` |

Authenticate through the native Google BigQuery connector, refresh all seven tables, and review the four pages. See the Power BI refresh guide (Link: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/main/powerbi/data_source_and_refresh.md) for the full procedure.

## Verification status

- The original 13-table BigQuery warehouse build was reported successful in the configured Sandbox project on 6 December 2026. The v1.1 funnel-segmentation extension is separate and still requires its focused live build.
- **Python CI:** 74 tests passed on each of Python 3.10, 3.11 and 3.12. Ruff, compilation, fixture-backed CLI smoke tests and optional BigQuery/Cloud Storage dependency imports passed on code revision `e291e5d`. [PR run 50472631196](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50472631196).
- **SQL source validation:** 205 static checks passed, covering 15 model builds, six profilers, 25 data-quality checks, the 66-column v1.0 contract and the 14-column v1.1 extension. [PR run 50472631219](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/50472631219). No BigQuery query was executed by this workflow.
- **Power BI source definition:** seven imported mart tables, two date dimensions, five date relationships, 53 explicit measures, four pages and 39 visuals. Prior source validation reported 767 checks. Power BI Desktop refresh, DAX execution, visual review, genuine screenshots and PBIX export remain separate runtime acceptance steps.
- **Live acceptance remains open:** GCS export, external-table verification, live warehouse profiling, the focused v1.1 build, staging parity and before/after BigQuery job metrics require authenticated GCP execution. No measured performance percentage is claimed.

No runtime result is substituted with a fixture value, estimate or manually invented screenshot.
