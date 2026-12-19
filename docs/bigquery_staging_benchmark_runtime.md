# BigQuery staging benchmark runtime setup

This guide configures the manual **BigQuery staging benchmark** workflow on the default branch. It uses the public GA4 source and the existing `commerceiq_staging` dataset only. It does not use Cloud Storage, Parquet snapshots, a new source view, or a new dataset.

The workflow is a manual action. It does not run automatically on every push.

## 1. Confirm the existing warehouse prerequisites

- Google Cloud project: `commerceiq-ecommerce-analytics`.
- BigQuery location: `US`.
- Existing dataset: `commerceiq_staging`.
- The existing project source and staging models are already available.

The benchmark creates two experiment tables in the existing staging dataset:

- `stg_events_baseline`
- `stg_events_optimized_benchmark`

It does not replace the canonical `stg_events` table. Remove the two experiment tables after retaining the benchmark artifact if storage is constrained.

## 2. Configure Workload Identity Federation

Use an existing Workload Identity Pool, OIDC provider and dedicated service account when these are already configured. Do not create a service-account key or store a long-lived credential in GitHub.

The provider should map the GitHub repository ID and ref, and restrict access to this repository's default branch:

- Repository ID: `1485970186`.
- Ref: `refs/heads/main`.
- Issuer: `https://token.actions.githubusercontent.com`.

The provider attribute condition should enforce both the repository ID and the default-branch ref. The service account must trust the corresponding principal set with `roles/iam.workloadIdentityUser`.

Enable the required services if they are not already enabled:

~~~bash
gcloud services enable \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  sts.googleapis.com \
  bigquery.googleapis.com \
  --project commerceiq-ecommerce-analytics
~~~

The GitHub workflow uses the `cloud-runtime` environment. Configure these two **environment variables** in Repository Settings → Environments → `cloud-runtime`:

| Variable | Value |
|---|---|
| `CLOUD_IDENTITY_PROVIDER` | Full provider resource name: `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/providers/PROVIDER_ID` |
| `CLOUD_SERVICE_ACCOUNT` | Dedicated service-account email, for example `runtime@commerceiq-ecommerce-analytics.iam.gserviceaccount.com` |

Replace the placeholders with the provider and service account that already exist in your project. An optional environment approval rule can require a human approval before the cloud workflow runs.

## 3. Grant least-privilege BigQuery access

Grant the workflow service account:

| Resource | IAM role | Why it is needed |
|---|---|---|
| Project `commerceiq-ecommerce-analytics` | `roles/bigquery.jobUser` | Create the benchmark query jobs. |
| Project `commerceiq-ecommerce-analytics` | `roles/bigquery.resourceViewer` | Read project job metadata from `region-us.INFORMATION_SCHEMA.JOBS_BY_PROJECT`. |
| Dataset `commerceiq_staging` only | `roles/bigquery.dataEditor` | Create and replace the two benchmark staging tables. |

No Cloud Storage role, raw-source dataset write permission, or mart dataset write permission is required by this workflow. The source query reads the public `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` tables.

The job metadata view requires job creation and project-wide job-listing permissions; see the [BigQuery JOBS view permission requirements](https://cloud.google.com/bigquery/docs/information-schema-jobs). The [BigQuery IAM roles guide](https://cloud.google.com/bigquery/docs/access-control) describes the project and dataset roles.

## 4. Run the workflow

1. Open the repository's **Actions** tab.
2. Select **BigQuery staging benchmark**.
3. Click **Run workflow** and select `main`.
4. Keep the project ID as `commerceiq-ecommerce-analytics`.
5. Set the maximum bytes billed per SQL job. The default is 100 GB; the workflow rejects values above 1 TB.
6. Start the run.

The workflow authenticates with Workload Identity Federation, dry-runs the benchmark SQL against the per-query cap, disables query caching, builds the baseline and isolated candidate tables, and enforces full-row parity before filtered-read comparisons.

The uploaded artifact contains:

- Machine-readable `staging_benchmark.json`.
- Human-readable `staging_benchmark.md`.
- BigQuery job IDs, bytes processed and billed, slot milliseconds, elapsed time, and parity counts.

## 5. Interpret and clean up

A candidate is eligible for further consideration only when:

- Baseline and candidate row counts match.
- Candidate-only rows are zero.
- Baseline-only rows are zero.
- Full-row field mismatches are zero.

Compare full-table build metrics separately from filtered-read metrics. Partitioning and clustering may improve selected date-filtered reads but do not guarantee a faster full-table build.

Do not replace the canonical staging model or claim a performance gain until the artifact reports exact parity and measured BigQuery job metrics. The manual workflow does not rebuild marts, refresh Power BI, execute DAX, or provide a Desktop report handoff.

After retaining the artifact, delete `stg_events_baseline` and `stg_events_optimized_benchmark` from the existing staging dataset if they are no longer needed.
