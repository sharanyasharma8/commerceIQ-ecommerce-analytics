# BigQuery connection and report refresh

## Curated source

The semantic model imports the six frozen v1.0 tables and the additive v1.1 funnel-segmentation table from `commerceiq_marts`:

- `mart_daily_kpis`
- `mart_funnel_performance`
- `mart_product_performance`
- `mart_customer_cohorts`
- `mart_customer_rfm`
- `mart_device_performance`
- `mart_funnel_segment_performance` (additive v1.1 extension)

It does not connect directly to raw GA4 events, staging tables or intermediate models.

## Open the project

Open `CommerceIQ.pbip` in the current 64-bit Power BI Desktop.

If the project file is not recognized, enable **File → Options and settings → Options → Preview features → Power BI Project (.pbip) save option**, restart Desktop and open the project again.

The repository contains a PBIP/PBIR/TMDL source project. It is not a generated `.pbix` file. After a successful refresh and visual review, use **File → Save As → Power BI Desktop file (.pbix)** to create the binary handoff. Do not rename the PBIP file.

## Parameters

The semantic model is preconfigured for the existing Google Cloud project:

| Parameter | Value |
|---|---|
| `pBillingProjectId` | `commerceiq-ecommerce-analytics` |
| `pDataProjectId` | `commerceiq-ecommerce-analytics` |
| `pMartsDataset` | `commerceiq_marts` |

In Transform data → Edit parameters, confirm these values. The billing project is used to create BigQuery query jobs. The data project contains the six existing v1.0 marts and the additive v1.1 funnel-segmentation mart after its focused SQL build. They are the same project in the current setup. The raw source project `bigquery-public-data` is used by the SQL transformations and is not the destination project for the marts.

## Authentication and permissions

1. Select **Get data → Google BigQuery**.
2. Sign in with Google OAuth or an approved organization-managed service identity.
3. Confirm the query project is `commerceiq-ecommerce-analytics`.
4. Confirm the signed-in identity can create BigQuery query jobs and read all seven tables in `commerceiq_marts` after the v1.1 build is complete.
5. If the connector reports a permission error, check project-level job permissions and dataset-level table access.

Do not place passwords, access tokens or credential files in the repository.

Microsoft connector documentation: https://learn.microsoft.com/power-query/connectors/googlebigquery

## Prepare the v1.1 table

The six v1.0 marts are already materialised. The new segment mart is not included in that earlier build. After the SQL extension has been merged, run `sql/99_build_funnel_segment_performance.sql` once in BigQuery Studio against the existing warehouse before refreshing this seven-table model. This focused script creates only the session-category bridge and the new funnel-segmentation mart. Do not rerun `sql/99_build_all.sql` for this step.

## Refresh and validate

1. Open `CommerceIQ.pbip`.
2. Confirm the three parameter values.
3. Configure Google BigQuery credentials in **File → Options and settings → Data source settings**.
4. Select **Refresh** and resolve any credential or permission prompts.
5. Confirm that all seven semantic tables load without errors.
6. Confirm Date and Cohort Date contain continuous calendars covering the source window.
7. Mark Date as a date table using **Table tools → Mark as date table → Date[Date]**.
8. Verify the four report pages, slicers, cross-filtering, table totals, blank states and interpretation notes.
9. Run the SQL and DAX comparisons in `validation/reconciliation.sql` and `validation/reconciliation.dax` using the same date range and filter context.
10. Record the refresh time, actual values, differences and unresolved results.

## Aggregation and filter behavior

- Daily KPIs and Funnel are filtered by the event-date dimension.
- Customer Cohorts is filtered by activity date and by the separate cohort-date dimension.
- Product Performance, Customer RFM and Device Performance are full-window snapshots. They are not related to the event-date slicer. Funnel Segment Performance is date-filtered through the Date dimension and is counted as session-category pairs, not unique sessions across categories.
- Mean Daily AOV is an unweighted mean of daily AOV values. The daily mart does not expose the non-null-revenue transaction denominator needed for a correctly weighted period AOV.
- Funnel conversion is calculated from aggregated purchase-session and identified-session counts.
- Buyer-to-viewer user ratio is descriptive, shown only for one product ID, and is not a conversion probability.

## Runtime acceptance environment

This source project has passed static validation, but this execution environment is Linux and does not provide Power BI Desktop or an authenticated Google BigQuery session. It has no `gcloud`, `bq`, PowerShell, Google Application Default Credentials files, or installed Python BigQuery/auth libraries. The seven-table model has not been refreshed here.

Do not interpret the committed PBIP/PBIR/TMDL definitions or GitHub source checks as a successful Desktop refresh. Complete the focused v1.1 BigQuery build first, then perform the refresh and report checks below in Windows Power BI Desktop.

## Final handoff

After the report loads and passes visual review:

- Save the refreshed PBIP project.
- Save a genuine `.pbix` file.
- Capture one full-page screenshot for each of the four report pages.
- Record Power BI Desktop version, refresh time, data source settings and reconciliation results in the handoff notes.

The current repository contains the source project and static validation evidence. The v1.1 mart must first be materialised in BigQuery. Desktop refresh, DAX query execution, numerical reconciliation, rendering and PBIX export remain runtime checks.
