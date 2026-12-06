
# Power BI reporting project

Open CommerceIQ.pbip in Power BI Desktop. The report is source-controlled as PBIR JSON and the semantic model as TMDL. It reads only the six curated tables in the BigQuery commerceiq_marts dataset.

## Project inventory

- CommerceIQ.Report/: four report pages, report metadata and a restrained light theme.
- CommerceIQ.SemanticModel/: import-mode BigQuery model, date dimensions, relationships and explicit DAX measures.
- model_documentation.md: semantic model design, table grains, relationships and DAX dictionary.
- report_specification.md: page-by-page visual inventory and supported/unsupported requirements.
- dashboard_usage_guide.md: page usage, slicers and interpretation.
- data_source_and_refresh.md: BigQuery parameter, credential and refresh instructions.
- validation/: independent BigQuery SQL and DAX comparison queries.
- screenshots/: Desktop capture handoff; no rendered screenshots are claimed from this Linux environment.

## Integration boundary

The user has successfully executed Account 1's BigQuery build in Sandbox project `commerceiq-ecommerce-analytics`. BigQuery reported SUCCESS with 16 statements, including all six curated marts in `commerceiq-ecommerce-analytics.commerceiq_marts`. The user then ran the combined SQL validation batch to completion; individual result rows still require review, so data-quality acceptance is not yet final.

The model parameters are preset to `pBillingProjectId=commerceiq-ecommerce-analytics`, `pDataProjectId=commerceiq-ecommerce-analytics` and `pMartsDataset=commerceiq_marts`, matching the existing materialised marts. In Power BI Desktop, confirm these parameter values, configure the native Google BigQuery connector with Google OAuth, and refresh the six Import partitions.

Do not substitute raw GA4 events, mock records or locally generated synthetic marts. Static CI checks do not replace Power BI Desktop refresh, DAX execution, reconciliation or rendering.
