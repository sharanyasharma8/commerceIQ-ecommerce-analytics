# CommerceIQ portfolio presentation guide

## One-line project description

An end-to-end ecommerce analytics case study that turns nested GA4 events into a governed BigQuery warehouse, reusable Python analysis and a four-page Power BI report, with an optional versioned Cloud Storage landing path and a measurable SQL-optimisation workflow.

## 30-second introduction

CommerceIQ is a data-engineering and analytics project built on Google's public GA4 ecommerce sample. I designed a BigQuery warehouse that keeps event, session, transaction and product-item grains separate, and protects the original six-mart reporting contract while adding an independently versioned funnel-segmentation mart. I added an optional Cloud Storage route that lands Parquet snapshots and verifies them before the source view switches. I also optimised event staging with partitioning, clustering, compact duplicate grouping and consolidated event-parameter extraction, with a baseline and parity workflow to measure performance without sacrificing correctness. Python analytics and a four-page Power BI report sit on top of the warehouse.

## Recommended presentation order

### 1. The problem

GA4 exports are nested and event-centric. Treating every row as a transaction, flattening item arrays carelessly or summing event revenue after item unnesting can distort ecommerce metrics. The project starts by defining grains and metric contracts before building reporting outputs.

### 2. The architecture

The primary source is the public GA4 BigQuery dataset for 1 November 2020 through 31 January 2021. A configurable raw-source view keeps downstream SQL independent of the storage choice. The default is the public wildcard table. The optional GCS route writes Snappy Parquet to a unique UTC-stamped snapshot folder, verifies it through a temporary external table, then updates the stable external table and source view. A failed verification does not cut over the source view.

### 3. The warehouse

The warehouse has 15 transformation models: two staging, six intermediate, six frozen v1.0 marts and one additive v1.1 funnel-segmentation mart. The six original marts preserve a 66-column contract. The new segment mart has a separate 14-column contract and reports session-category pairs across category, device and first-user acquisition dimensions.

### 4. SQL performance and correctness

The event staging table is partitioned by event date and clustered by event name, user pseudonymous ID and GA session ID. Exact duplicate rows are grouped using a compact SHA-256 fingerprint, but duplicate multiplicity is reconstructed with stable ordinal IDs. Required event parameters are extracted in one correlated UNNEST aggregation. The repository retains the original staging logic as a baseline, compares every output field by event ID and includes a BigQuery job-statistics query. A manual GitHub Actions runtime workflow now runs the comparison with keyless GCP authentication, a per-query bytes-billed cap, a parity gate and a downloadable evidence artifact. Runtime parity and performance values must come from actual BigQuery jobs; do not claim a speedup before the benchmark is run.

### 5. Python analytics

The Python package reads curated BigQuery marts or local CSV/Parquet extracts. It provides input and contract checks, product and device analysis, cohorts, repeat purchasing, observed-window RFM, weekly reporting and a separate simulated experiment workflow. The simulated experiment demonstrates sample-size, power, SRM, confidence interval, effect-size and guardrail methods; it is not a measured GA4 experiment.

### 6. Power BI

The source-controlled PBIP/PBIR/TMDL report contains four pages:

- Executive Overview
- Product Analytics
- Customer Intelligence
- Funnel Diagnostics

The semantic model imports seven marts, has two date dimensions, five date relationships and 53 explicit measures. The report definition contains 39 visuals. Product, customer RFM and device tables are full-window snapshots; they are not falsely presented as event-date-filtered. Funnel segmentation uses session-category pairs, and first-user source/medium is not called session attribution.

### 7. Quality and release discipline

The warehouse includes 25 SQL data-quality checks and an event/item-grain regression fixture. CI checks Python tests, lint, compilation, CLI smoke tests, cloud dependency imports and static SQL contracts. These checks are distinct from a live BigQuery build, actual data-quality result review, Power BI Desktop refresh, DAX execution or screenshot/PBIX handoff.

## Project facts

| Area | Implemented scope |
|---|---|
| Source | Public GA4 ecommerce sample, fixed three-month window |
| SQL warehouse | 15 transformation models |
| Reporting contract | Six frozen v1.0 marts, 66 columns |
| Segmentation extension | One additive v1.1 mart, 14 columns |
| Cloud storage | Optional versioned Snappy Parquet snapshots in GCS |
| SQL optimisation | Date partitioning, clustering, compact duplicate grouping, one-pass parameter extraction |
| Correctness | Baseline staging and all-column parity query |
| Python | Reusable analytics, validation, weekly reporting and experiment methodology |
| Power BI | Four pages, seven mart tables, 53 explicit measures, 39 visuals |
| Data quality | 25 SQL checks plus event/item regression fixture |
| Automated CI | 74 Python tests per version (3.10 / 3.11 / 3.12); 205 static SQL source checks |

## Questions to be ready for

**Why use a public sample?** It gives reviewers reproducible access to a real nested event schema without exposing private business data. Its historical and obfuscated nature is disclosed; the project does not present it as current store performance.

**Why keep GCS optional?** The public BigQuery source remains the simplest no-copy default. The optional landing path demonstrates a raw-data lake layer and allows a snapshot to be reused. Versioned folders prevent stale export shards from being mixed with a later run.

**How do you prevent revenue multiplication?** Event-level purchase revenue remains at event/transaction grain. Item-level revenue is modeled separately after unnesting. The regression fixture explicitly demonstrates why summing event revenue after item expansion is unsafe.

**How do you know the SQL is faster?** The implementation is designed to reduce scan/shuffle work and support partition pruning, but a performance claim requires measured baseline and optimized jobs with matching source, date range, query shape and cache state. The committed parity query checks correctness first.

**What is the runtime acceptance status?** Python CI and static SQL validation are automated. Live GCS export, BigQuery parity and job-metric capture still require an authenticated GCP identity and a same-location bucket. Power BI Desktop refresh, DAX reconciliation, screenshots and PBIX export also remain separate runtime acceptance steps.

## Five-minute demo sequence

1. Start at the architecture diagram in the README and explain the configurable raw-source view.
2. Open `sql/10_staging/stg_events.sql` and point out partitioning, clustering, duplicate preservation and parameter extraction.
3. Show `sql/96_performance/` to explain how the baseline, parity and job-metrics workflow establishes evidence.
4. Show the 15-model SQL build and the frozen v1.0 plus additive v1.1 contracts.
5. Show the Python package and the tests / CI workflow.
6. Open the four-page Power BI source project and explain the model's date-filter and metric-grain boundaries.
7. Close with the runtime acceptance register, distinguishing automated CI from live GCP and Desktop evidence.

## Evidence and limitations

- Repository and implementation: [CommerceIQ on GitHub](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics)
- Current engineering change: [PR #12](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/pull/12)
- Cloud Storage setup: [GCS landing guide](gcs_landing.md)
- Query comparison: [SQL performance benchmark](sql_performance_benchmark.md)
- Metric definitions: [Metric dictionary](metric_dictionary.md)
- Warehouse contracts: [Data contract](data_contract.md)
- Runtime evidence: [Data quality report](data_quality_report.md)
- Power BI refresh and visual acceptance: [Power BI instructions](../powerbi/data_source_and_refresh.md)

Current code CI passed 74 Python tests on each of Python 3.10, 3.11 and 3.12, plus 205 SQL source checks (code revision `e291e5d`). No measured performance percentage, live GCS result, live BigQuery validation result or refreshed Desktop screenshot is represented in this presentation until it is captured from the actual runtime.
