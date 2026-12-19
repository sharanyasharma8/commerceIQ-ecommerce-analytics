# Cloud runtime acceptance

## What the workflow does

The manual runtime workflow runs the cloud storage export and the SQL benchmark. A federated identity pool links the repository to a limited service account. It uses short lived identity tokens and does not store service account keys in the repository.

Choose one source mode.

- `public` uses the public event sample and resets the raw source view before the benchmark.
- `gcs_snapshot` creates a new Parquet snapshot, checks it, and uses it for the benchmark.

The benchmark builds the baseline and the optimised staging tables. It compares every output field. Filtered read tests run only when the results match. Query caching is disabled.

The workflow saves the export manifest when used, the benchmark results and the job details as a downloadable artifact. The default query cap is 100 GB per job. It can be changed up to 1 TB.

The workflow does not rebuild the intermediate tables or reporting marts. It replaces only the two staging tables and sets the raw source view.

## One time cloud setup

Run these commands from a terminal with an administrator account for project `commerceiq-ecommerce-analytics`. They create a dedicated service account and an identity pool. No key file is created.

```bash
export PROJECT_ID="commerceiq-ecommerce-analytics"
export POOL_ID="project-ci-pool"
export PROVIDER_ID="project-ci"
export SERVICE_ACCOUNT_ID="project-runtime"

gcloud config set project "$PROJECT_ID"

gcloud services enable \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  sts.googleapis.com \
  bigquery.googleapis.com \
  storage.googleapis.com

gcloud iam service-accounts create "$SERVICE_ACCOUNT_ID" \
  --project "$PROJECT_ID" \
  --display-name "Project runtime"

gcloud iam workload-identity-pools create "$POOL_ID" \
  --project "$PROJECT_ID" \
  --location "global" \
  --display-name "Project automation pool"
```

Create a provider limited to this repository and the project branches used for the workflow.

```bash
gcloud iam workload-identity-pools providers create-oidc "$PROVIDER_ID" \
  --project "$PROJECT_ID" \
  --location "global" \
  --workload-identity-pool "$POOL_ID" \
  --display-name "Project automation provider" \
  --issuer-uri "https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository_id == '1485970186' && assertion.ref in ['refs/heads/feature/commerceiq-gcs-sql-performance', 'refs/heads/main']"
```

Allow that repository to use the service account.

```bash
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
SERVICE_ACCOUNT="$SERVICE_ACCOUNT_ID@$PROJECT_ID.iam.gserviceaccount.com"

gcloud iam service-accounts add-iam-policy-binding "$SERVICE_ACCOUNT" \
  --project "$PROJECT_ID" \
  --role "roles/iam.workloadIdentityUser" \
  --member "principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL_ID/attribute.repository_id/1485970186"
```

## Required permissions

Grant only the access needed for the selected source mode.

| Resource | Role | Purpose |
|---|---|---|
| Project | BigQuery Job User | Submit query jobs. |
| `commerceiq_raw` dataset | BigQuery Data Editor | Create the raw view and external table. |
| `commerceiq_staging` dataset | BigQuery Data Editor | Create the baseline and optimised staging tables. |
| Storage bucket | Storage Object Admin | Write Parquet files and the manifest. Required for snapshot mode. |
| Storage bucket | Storage Bucket Viewer | Read bucket location and metadata. Required for snapshot mode. |

Grant dataset roles on the named datasets only. The bucket must be in the same location as the datasets. The current setup uses US.

The identity that queries the external table also needs access to the stored objects. This workflow uses one service account for the export and the query. See [the storage guide](gcs_landing.md) for the object access details and retention rules.

Check that the two datasets already exist and that the project has room for another staging table. A query bytes cap does not prevent a storage quota failure.

## Set the workflow variables

Create an environment named `cloud-runtime` in the repository settings. Add these variables.

| Variable | Value |
|---|---|
| `CLOUD_IDENTITY_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/project-ci-pool/providers/project-ci` |
| `CLOUD_SERVICE_ACCOUNT` | `project-runtime@commerceiq-ecommerce-analytics.iam.gserviceaccount.com` |

Replace `PROJECT_NUMBER` with the number returned by the earlier command. Do not add a private key or a long lived token.

The workflow requests read access to the repository and permission to exchange its identity token. Add an environment approval rule if a person must approve each cloud run.

## Run the workflow

1. Open the Actions tab.
2. Select BigQuery runtime acceptance.
3. Choose the project branch.
4. Select `public` or `gcs_snapshot`.
5. Enter a bucket name for snapshot mode.
6. Set the maximum bytes billed. The default is 100 GB per query.
7. Start the run.

The output artifact contains the manifest when applicable, a JSON report and a Markdown report. The reports include query job IDs, bytes processed and billed, slot time, duration, cache status and parity results.

## Read the result

Parity passes only when the two row counts match and the extra, missing and mismatched row counts are all zero.

Compare build metrics separately from filtered read metrics. Do not claim an improvement unless the recorded values support it.

Dry runs against external storage can return a zero or lower bound estimate. The job cap is still applied to submitted queries, but the estimate is not a full cost estimate for external storage.

If parity fails, the filtered read tests are skipped and the workflow fails. The artifact retains the results gathered up to that point.

## Dashboard refresh

The cloud workflow cannot refresh or render the local dashboard. After the required mart tables exist.

1. Open `CommerceIQ.pbip` in the desktop report tool.
2. Confirm the project and dataset settings.
3. Refresh all seven tables.
4. Run the SQL and DAX comparisons.
5. Review each report page.
6. Save the refreshed project and export a real `.pbix` file.
7. Capture the four pages and record the refresh date.

Use [the refresh guide](../powerbi/data_source_and_refresh.md) and [the screenshot guide](../powerbi/screenshots/README.md). Do not use placeholder screenshots.
