# One-click GCP runtime acceptance

## What this workflow runs

The manual GitHub Actions workflow `.github/workflows/bigquery-runtime-acceptance.yml`
uses GitHub OpenID Connect and Google Workload Identity Federation. It does not
store a service-account JSON key in GitHub.

The workflow supports two source modes:

- `public`: resets `commerceiq_raw.ga4_events_source` to the public GA4
  BigQuery wildcard table, then runs the baseline/optimized build, full-row
  parity gate and filtered-read comparison.
- `gcs_snapshot`: creates a new versioned Parquet snapshot in the selected
  GCS bucket, verifies it, switches the raw-source view, then runs the same
  benchmark from that snapshot.

Every benchmark query disables query caching. The workflow uploads
`gcs_manifest.json` (when applicable), `staging_benchmark.json` and
`staging_benchmark.md` as a GitHub Actions artifact. Filtered-read comparisons
are skipped when parity fails. The default maximum is 100 GB per BigQuery query;
you can lower or raise it up to 1 TB when dispatching the workflow.

The workflow does not rebuild the downstream intermediate models or marts.
It replaces only `commerceiq_staging.stg_events_baseline` and
`commerceiq_staging.stg_events`, and it configures the raw-source view for
the selected source mode.

## One-time Google Cloud setup

Run these commands in Cloud Shell or a terminal with an administrator identity
for project `commerceiq-ecommerce-analytics`. This setup creates a dedicated
service account and a GitHub OIDC trust. No service-account key is created.

Set the project and identifiers:

```bash
export PROJECT_ID="commerceiq-ecommerce-analytics"
export REPOSITORY="sharanyasharma8/commerceIQ-ecommerce-analytics"
export POOL_ID="github-pool"
export PROVIDER_ID="github"
export SERVICE_ACCOUNT_ID="commerceiq-runtime"

gcloud config set project "$PROJECT_ID"

gcloud services enable \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  sts.googleapis.com \
  bigquery.googleapis.com \
  storage.googleapis.com
```

Create the service account and Workload Identity Pool:

```bash
gcloud iam service-accounts create "$SERVICE_ACCOUNT_ID" \
  --project "$PROJECT_ID" \
  --display-name "CommerceIQ GitHub Actions runtime"

gcloud iam workload-identity-pools create "$POOL_ID" \
  --project "$PROJECT_ID" \
  --location "global" \
  --display-name "GitHub Actions pool for CommerceIQ"
```

Create an OIDC provider restricted to this repository and the project branch
that owns this workflow. It also allows `main` after the change is merged:

```bash
gcloud iam workload-identity-pools providers create-oidc "$PROVIDER_ID" \
  --project "$PROJECT_ID" \
  --location "global" \
  --workload-identity-pool "$POOL_ID" \
  --display-name "CommerceIQ GitHub provider" \
  --issuer-uri "https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository == '$REPOSITORY' && assertion.ref in ['refs/heads/feature/commerceiq-gcs-sql-performance', 'refs/heads/main']"
```

Allow identities from this repository to impersonate the dedicated service
account:

```bash
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
SERVICE_ACCOUNT="$SERVICE_ACCOUNT_ID@$PROJECT_ID.iam.gserviceaccount.com"

gcloud iam service-accounts add-iam-policy-binding "$SERVICE_ACCOUNT" \
  --project "$PROJECT_ID" \
  --role "roles/iam.workloadIdentityUser" \
  --member "principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL_ID/attribute.repository/$REPOSITORY"
```

## Grant runtime permissions

Grant only the access required by the benchmark:

| Resource | Permission / role | Reason |
|---|---|---|
| Project | BigQuery Job User (`roles/bigquery.jobUser`) | Submit BigQuery jobs and run queries. |
| `commerceiq_raw` dataset | BigQuery Data Editor (`roles/bigquery.dataEditor`) | Create/update the raw source view and external table. |
| `commerceiq_staging` dataset | BigQuery Data Editor (`roles/bigquery.dataEditor`) | Create the baseline and optimized staging tables. |
| GCS bucket (GCS mode only) | Storage Object Admin (`roles/storage.objectAdmin`) | Write/export Parquet, verify objects and upload the manifest. |
| GCS bucket (GCS mode only) | Storage Bucket Viewer (`roles/storage.bucketViewer`) | Inspect bucket location and metadata. |

Grant the dataset roles on the two datasets only, not project-wide. The
workflow's service account must also be allowed to read/query the public
`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` source; that
source is publicly readable. The bucket must be in the same location as the
BigQuery datasets (CommerceIQ uses US).

For GCS mode, a query identity must be allowed to read the BigQuery external
table and the underlying Cloud Storage objects. This workflow uses the same
dedicated service account for both export and query. See
[gcs_landing.md](gcs_landing.md) for detailed object permissions, overwrite
retention caveats and lifecycle guidance.

Check that the destination datasets are in US and that the project has room
for the additional baseline table. BigQuery Sandbox has storage and processing
quotas; do not enable billing merely to run this workflow if the Sandbox
reports a limit. A per-query bytes-billed cap does not prevent a storage-quota
failure.

## Add two GitHub Environment variables

In the repository, open **Settings → Environments** and create an environment
named `gcp-runtime`. Add these environment variables (not secrets):

| Variable | Value |
|---|---|
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github-pool/providers/github` |
| `GCP_SERVICE_ACCOUNT` | `commerceiq-runtime@commerceiq-ecommerce-analytics.iam.gserviceaccount.com` |

Replace `PROJECT_NUMBER` with the number printed by the earlier command.
No private key, JSON credential or long-lived token is required.

The workflow is restricted to manual dispatch and requests only
`contents: read` and `id-token: write` permissions. Configure environment
protection reviewers in GitHub if you want an approval gate before cloud jobs
run.

## Run the workflow

1. Open **Actions → BigQuery runtime acceptance**.
2. Select **Run workflow** and choose branch
   `feature/commerceiq-gcs-sql-performance` (or `main` after merge).
3. Choose `public` or `gcs_snapshot`.
4. For `gcs_snapshot`, enter the US bucket name. For public mode, leave it blank.
5. Keep the default 100 GB maximum bytes billed per query unless you have
   checked the dry-run estimates and deliberately want another cap.
6. Start the workflow.

The workflow creates an artifact named
`commerceiq-bigquery-runtime-RUN_ID`. Download it from the completed run's
Artifacts section. It contains the GCS manifest when applicable and the
machine-readable and Markdown benchmark reports with actual query job IDs,
bytes processed/billed, slot milliseconds, durations, cache flags and parity
counters.

## How to interpret the result

- **Parity must pass:** baseline and optimized row counts must match, with zero
  optimized-only rows, zero baseline-only rows and zero mismatched rows.
- **Performance is measured, not assumed:** compare baseline and optimized
  build metrics separately from the identical filtered-read metrics.
- **All jobs are uncached:** the Python runner explicitly disables query cache.
- **Dry-run limitation:** BigQuery documents that dry runs against federated
  external sources can return a lower bound of zero because external-source
  bytes may not be known before execution. The configured maximum-bytes-billed
  cap is applied to submitted query jobs, but dry-run output is not a complete
  estimate of GCS storage or external-source cost.
- **Failure artifacts matter:** if parity fails, the runner saves the counters
  and job metadata, skips filtered-read comparisons, and fails the workflow.
- **Source mode is explicit:** public mode resets the view to public GA4; GCS
  mode requires an active external table and a source view that references it.

## Power BI steps that remain local

Power BI Desktop refresh, DAX execution and visual rendering cannot be
reproduced by the BigQuery workflow. After the v1.1 SQL model has been built
and the BigQuery output tables exist:

1. Open `CommerceIQ.pbip` in Power BI Desktop.
2. Confirm the three BigQuery parameters and authenticate.
3. Refresh all seven imported marts.
4. Run the documented SQL/DAX reconciliation and inspect every page.
5. Save the refreshed PBIP, export a genuine `.pbix`, and capture the four
   full-page screenshots.

Use [Power BI data source and refresh](../powerbi/data_source_and_refresh.md)
and [screenshot capture instructions](../powerbi/screenshots/README.md).
Do not represent source validation as a Desktop refresh or create placeholder
screenshots.
