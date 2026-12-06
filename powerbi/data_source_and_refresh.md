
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

In Transform data → Edit parameters, set:

| Parameter | Value |
|---|---|
| pBillingProjectId | A Google Cloud project enabled for BigQuery billing |
| pDataProjectId | The Google Cloud project containing commerceiq_marts |
| pMartsDataset | commerceiq_marts (contract v1.0) |

The repository includes non-secret placeholder project IDs only. Do not commit credentials, service-account JSON files, access tokens or user-specific connection details.

## Authentication and permissions

Use the Google BigQuery connector's supported sign-in method in Power BI Desktop. Prefer an organization-managed OAuth connection where available. The identity used to refresh must be able to read all six tables in commerceiq_marts and create BigQuery query jobs in the billing project. Where the selected connector implementation uses the BigQuery Storage API, ensure the identity and project have the required Storage API access. Keep any service-account material in the approved credential store, never in Git.

## Refresh

1. Confirm Account 1 has created all six curated marts with the exact v1.0 column names, types and grains in docs/data_contract.md.
2. Open CommerceIQ.pbip in Power BI Desktop.
3. Set the three parameters above.
4. Configure BigQuery credentials in File → Options and settings → Data source settings.
5. Select Refresh and resolve connector credential or permission prompts.
6. Confirm all six tables loaded successfully. Check that Date and Cohort Date contain contiguous dates across the source window.
7. Save the PBIP project. If publishing, publish the semantic model first and then the report.

The semantic model uses Import mode. Refresh imports the curated marts. Product, RFM and device snapshots remain full-window aggregates, not event-date filtered datasets.

## Expected blocker before upstream integration

The Account 1 SQL foundation branch now contains all six curated mart SQL definitions and an exact mart-schema test (PR #2). However, Account 1's PR records that authenticated BigQuery execution is unavailable, so the physical tables, SQL compilation, source reconciliation and DQ results have not been verified in BigQuery. A refresh cannot be verified until the SQL pipeline has been executed and the six tables are materialized in the target GCP project. Do not point the model at raw GA4 tables as a workaround.

## Desktop-specific finalization

After a successful refresh, confirm that Power BI recognizes Date as a date table (Table tools → Mark as date table → Date[Date]) and that Cohort Date is also a contiguous calendar. Re-open the report and verify every visual renders. The repository currently contains PBIP/PBIR/TMDL source assets, not a generated .pbix file.
