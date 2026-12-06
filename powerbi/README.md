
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

The Account 1 SQL foundation branch now contains all six curated mart SQL definitions, the v1.0 contract and a 66-column mart schema test (PR #2). Authenticated BigQuery execution is still unavailable, so physical table creation, SQL compilation, source reconciliation and DQ outcomes are not yet verified. The model binds to the documented table and column names; refresh requires the SQL pipeline to be executed and the six marts to be materialized in commerceiq_marts.

Do not substitute raw GA4 events, mock records or locally generated synthetic marts. A failed refresh caused by missing curated tables is an integration dependency, not a reason to bypass the contract.
