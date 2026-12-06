# Round 2 — real-data execution blocker

**Status: blocked on source access and mart materialisation, not on Python analysis code.**

## What was verified

The main branch contains Account 1's v1.0 schema contract (docs/data_contract.md), source audit (docs/source_audit.md) and three profiling queries under sql/00_profiling/. It does **not** contain the transformation/build SQL or dbt/Dataform definitions that materialise the six published marts.

The example Python contract still has YOUR_GCP_PROJECT in all six table identifiers. The Round 2 execution environment also has:

- no BIGQUERY_PROJECT environment variable;
- no GOOGLE_APPLICATION_CREDENTIALS configuration or available Application Default Credentials identity;
- no authenticated BigQuery session;
- no supplied CSV or Parquet extracts from the six curated marts.

Consequently no query against the actual marts could be started, and no real-data finding can be truthfully reported. The reports in reports/investigations/ therefore remain explicitly pending source execution. Fixture outputs are only testing and report-format evidence.

## Exact inputs required to unblock execution

1. Provide the GCP project ID hosting the commerceiq_marts dataset and ensure the six tables/views are materialised from Account 1's v1.0 SQL models.
2. Authenticate the execution environment through Google Application Default Credentials.
3. Grant the identity permission to run BigQuery jobs and read the six marts (roles/bigquery.jobUser on the query project and roles/bigquery.dataViewer on the mart dataset, or equivalent least-privilege permissions).
4. Alternatively, provide six local extracts named after the logical view keys in the Python contract: daily_kpis, funnel_performance, product_performance, customer_cohorts, customer_rfm, and device_performance.

## Reproducible execution

Install optional BigQuery dependencies:

\`\`\`bash
pip install -e ".[bigquery]"
\`\`\`

Set the project ID (the example contract resolves YOUR_GCP_PROJECT from this variable):

\`\`\`bash
# macOS/Linux
export BIGQUERY_PROJECT="your-gcp-project"

# Windows PowerShell
$env:BIGQUERY_PROJECT = "your-gcp-project"
\`\`\`

Authenticate with ADC in the environment where the commands will run:

\`\`\`bash
gcloud auth application-default login
\`\`\`

Run the three investigations from the materialised SQL marts:

\`\`\`bash
python scripts/run_investigations.py \\
  --source bigquery \\
  --contract config/metric_contract.example.json \\
  --output-dir reports/investigations
\`\`\`

Run the weekly report (choose an end date inside the source data window):

\`\`\`bash
python -m commerceiq.reporting.weekly_report \\
  --source bigquery \\
  --contract config/metric_contract.example.json \\
  --as-of 2021-01-31 \\
  --output reports/weekly_report.md
\`\`\`

For local extracts, place the six CSV/Parquet files under data/curated/ and run the same commands with --source local --input-dir data/curated.

The scripts reject missing/empty mart inputs and report the failed logical view instead of creating placeholder numerical findings.

## Contract limits that remain explicit in reports

- Product conversion by price band cannot be analysed from v1.0: the product mart has no product-level add-to-cart rate, denominator-aligned product conversion field, product price or price band. The reports compare only the available item-row event counts and distinct view/buyer counts.
- Device funnel rates are consumed from SQL as supplied. Python shows source-row medians and count context; it does not redefine the aggregate rates or infer significance from aggregated mart rows.
- Cohort retention rows are sparse by design: only cohort/activity months with at least one retained purchaser appear. Later absent rows indicate no observed retained purchase; cohorts must be compared at equal observed age.
- Weekly AOV is the mean of daily SQL AOV values because the daily mart does not expose the count of non-null-revenue transactions needed for a valid seven-day weighted AOV. Comparisons are suppressed if either seven-day daily window is incomplete or any value for that metric is missing.
- Device identifier coverage percentages are not columns in the six marts. Use Account 1's profiling outputs to quantify excluded/unknown sessions before treating device comparisons as population-representative.

No synthetic observations or simulated-experiment outputs should be added to the historical weekly report.
