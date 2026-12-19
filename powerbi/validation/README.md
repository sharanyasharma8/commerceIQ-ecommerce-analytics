# Power BI validation and reconciliation

For the metric-to-source definitions, mart grains, SQL checks, and evidence status, see [the metric reconciliation matrix](../../docs/metric_reconciliation_matrix.md). This is a documentation cross-reference; it does not represent a completed BigQuery or Desktop refresh.

## Static source validation

Run from the repository root:

```bash
python powerbi/validation/validate_project.py
```

The validator uses only the Python standard library. It checks the Power BI project against the canonical v1.0 contract in `docs/data_contract.md`, including:

- All 66 v1.0 mart column names and BigQuery types, plus the 14-column v1.1 extension mapping.
- Power Query source-column names and type mappings for every mart column.
- TMDL source-column and semantic-model data types.
- All 53 explicit DAX measures, their required formulas, expected grains and references.
- The six frozen v1.0 BigQuery Import partitions plus the additive `mart_funnel_segment_performance` Import partition, all using the same billing project, data project and dataset parameters.
- The two continuous role-playing date dimensions and five date relationship endpoints.
- Hidden customer identifiers and the unique Product ID reporting grain.
- Four report pages, visual definitions, titles, source-scope disclosures and registered theme.
- SQL and DAX reconciliation query structure at matching source grains and date windows.

BigQuery `NUMERIC` source columns are mapped to Power Query `type number` and TMDL `double`, which corresponds to Power BI Decimal Number. Fixed Decimal is not used because it limits stored scale to four decimal places. Currency format strings control display only and do not round the stored value. Decimal Number uses floating-point storage with up to 15 significant digits, so compare actual imported values at their available precision.

Static validation confirms the authored project structure and definitions. It does not open Power BI Desktop, refresh BigQuery data, execute DAX or prove numerical equality with the live marts.

## BigQuery and DAX reconciliation

The independent BigQuery reference queries are in `reconciliation.sql`. Set the query editor's default project to `commerceiq-ecommerce-analytics` and run queries 1 through 8 after the six v1.0 marts have been materialised and the SQL validation results reviewed. Run query 9 after the v1.1 funnel-segmentation table has also been built.

The corresponding semantic-model queries are in `reconciliation.dax`. Run them in Power BI Desktop DAX Query View after the model loads and refreshes.

Compare both outputs using the same source snapshot, date range, dimensions and filter context.

| Measure | Comparison grain |
|---|---|
| Gross purchase revenue | Event date and selected period |
| Canonical transactions | Event date and selected period |
| Mean Daily AOV | Daily AOV values and selected-period unweighted mean |
| Session purchase conversion | Date context, using purchase sessions divided by identified sessions |
| Buyer-to-viewer user ratio | One Product ID |
| Cohort retention | Cohort month, activity month and months since first purchase |
| New and repeat purchasers | Activity month |
| Funnel rates | Event date, device category, operating system and browser |
| Device performance | Device category, operating system and browser |
| Customer RFM | Full-window customer snapshot |

Buyer-to-viewer user ratio is descriptive, not a conversion probability. Distinct user sets can overlap, so the ratio may exceed 1. The measure is displayed only when one Product ID is in context. Do not compare a category or grand-total distinct-user ratio.

## Comparison rules

The v1.0 contract does not prescribe a numeric reconciliation tolerance.

- Counts and identifiers must match exactly at the same grain.
- Preserve and compare unrounded query results before applying any display formatting.
- Investigate every non-zero difference in BigQuery NUMERIC values imported into Power BI Decimal Number.
- Do not use USD display rounding to hide an underlying difference.
- Preserve NULL values. Do not coerce missing financial values to zero to force agreement.
- Record both source and semantic-model values, the exact filters, and the cause or disposition of each difference.

## Funnel segment extension v1.1

The Power BI model is authored to load `mart_funnel_segment_performance` as a seventh Import table without modifying the six v1.0 marts. The table must be built in BigQuery before Desktop refresh. Its grain is event date, primary product category, device category, first-user source and first-user medium.

The report displays counts as session-category pairs. The same session may contribute to more than one category, so category totals are not unique sessions. First-user source and medium retain their GA4 first-user meaning and must not be described as session attribution. The date relationship filters the extension by the first-observed session date. The four reach measures use pair counts and are not strict sequential drop-off rates.

Query 9 in `reconciliation.sql` and `reconciliation.dax` compares the new mart at matching date, category, device, source and medium grain.

## Runtime status

The six frozen v1.0 marts were previously materialised in `commerceiq-ecommerce-analytics.commerceiq_marts`. The additive v1.1 `mart_funnel_segment_performance` still requires its focused SQL build, followed by the current profiling and validation batches.

The Power BI project is source-controlled as PBIP, PBIR and TMDL. Desktop load, Google BigQuery authentication, refresh of all seven tables, DAX query execution, numerical reconciliation, slicer and cross-filter verification, rendered page review, four genuine screenshots and PBIX export remain runtime acceptance checks.

Do not record static source checks as refresh or reconciliation evidence. Record actual Desktop version, refresh time, job IDs, filter context, values and unresolved differences in the release evidence.
