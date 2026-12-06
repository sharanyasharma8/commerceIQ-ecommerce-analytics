
# Data source and refresh instructions

## Data source

The model uses the BigQuery Standard SQL dataset commerceiq_marts and exactly these six curated tables:

- mart_daily_kpis
- mart_funnel_performance
- mart_product_performance
- mart_customer_cohorts
- mart_customer_rfm
- mart_device_performance

The report does not connect to events_*, raw GA4 records, staging tables or intermediate models.

## Parameters

Open `CommerceIQ.pbip` in the current 64-bit Power BI Desktop. If Power BI Desktop does not recognize `.pbip`, enable **File → Options and settings → Options → Preview features → Power BI Project (.pbip) save option**, restart Desktop, and reopen the project. Microsoft documents PBIP as a folder-based project whose `.pbip` file opens the report and its referenced semantic model: https://learn.microsoft.com/power-bi/developer/projects/projects-overview.

The repository contains PBIP/PBIR/TMDL source files; it is not yet a generated `.pbix`. After the model loads, all six tables refresh successfully, and the report has been visually checked, use **File → Save As → Power BI Desktop file (.pbix)** to produce the binary handoff. Do not rename the `.pbip` file to `.pbix`.

In Power BI Desktop, select **Get data → Google BigQuery**, authenticate with Google OAuth or an approved service account, and use the billing project that has permission to create BigQuery query jobs. Microsoft's connector documentation covers OAuth/service-account sign-in and the BigQuery connector's Import support: https://learn.microsoft.com/power-query/connectors/googlebigquery.

The semantic model parameters are preconfigured to the user's existing project:

| Parameter | Value |
|---|---|
| pBillingProjectId | `commerceiq-ecommerce-analytics` |
| pDataProjectId | `commerceiq-ecommerce-analytics` |
| pMartsDataset | `commerceiq_marts` (contract v1.0) |

Open Transform data → Edit parameters and confirm these values remain unchanged. The project and dataset names are non-secret configuration; no credentials, service-account JSON files or access tokens are stored in Git.

## Authentication and permissions

Use the Google BigQuery connector's supported sign-in method in Power BI Desktop. Prefer an organization-managed OAuth connection where available. The identity used to refresh must be able to read all six tables in commerceiq_marts and create BigQuery query jobs in the billing project. Where the selected connector implementation uses the BigQuery Storage API, ensure the identity and project have the required Storage API access. Keep any service-account material in the approved credential store, never in Git.

## Refresh

1. Confirm Account 1 has reviewed the SQL data-quality result sets and recorded the v1.0 schema/reconciliation outcomes.
2. Open CommerceIQ.pbip in Power BI Desktop.
3. Confirm the preset values `pBillingProjectId=commerceiq-ecommerce-analytics`, `pDataProjectId=commerceiq-ecommerce-analytics` and `pMartsDataset=commerceiq_marts`.
4. Configure BigQuery credentials in File → Options and settings → Data source settings.
5. Select Refresh and resolve connector credential or permission prompts.
6. Confirm all six tables loaded successfully. Check that Date and Cohort Date contain contiguous dates across the source window.
7. Save the PBIP project. If publishing, publish the semantic model first and then the report.

The semantic model uses Import mode. Refresh imports the curated marts. Product, RFM and device snapshots remain full-window aggregates, not event-date filtered datasets.

## Current upstream integration status

The user has successfully executed Account 1's `sql/99_build_all.sql` in Google Cloud project `commerceiq-ecommerce-analytics`. BigQuery reported SUCCESS with 16 statements: three dataset declarations plus 13 table builds, including all six marts in `commerceiq-ecommerce-analytics.commerceiq_marts`. The user also executed `sql/98_validate_all.sql`; BigQuery reports the validation script completed with green statement execution checks.

This clears the missing-destination-table blocker. It does **not** yet establish that every data-quality output is PASS: the returned result sets still need review and evidence capture. Once Account 1 records those outcomes and resolves any FAIL results, Power BI can refresh directly from the actual six marts. Do not point the model at raw GA4 tables as a workaround.

## Desktop-specific finalization

After a successful refresh, confirm that Power BI recognizes Date as a date table (Table tools → Mark as date table → Date[Date]) and that Cohort Date is also a contiguous calendar. Re-open the report and verify every visual renders. The repository currently contains PBIP/PBIR/TMDL source assets, not a generated .pbix file.
