# Power BI validation and reconciliation

## Source validation

Run from the repository root:

```bash
python powerbi/validation/validate_project.py
```

The validator uses only the Python standard library. It checks:

- All 66 columns and data types in the six-mart contract.
- Power Query source-column and type mappings.
- TMDL table, column, measure and DAX references.
- Six BigQuery Import partitions and their project/dataset parameters.
- Two continuous date dimensions and four relationship endpoints.
- Hidden customer identifiers and the product ID grain.
- Four report pages, their visual definitions and the report theme.
- SQL and DAX reconciliation references for matching session numerators and denominators.

The canonical contract is stored at `docs/data_contract.md` and is checked in with the report source. The validation workflow therefore tests the exact contract and semantic model delivered in the same commit.

## BigQuery and DAX comparison

The independent BigQuery reference queries are in `reconciliation.sql`. Set the query editor's default project to `commerceiq-ecommerce-analytics` and run the relevant statement after the six marts have been refreshed.

The corresponding semantic-model queries are in `reconciliation.dax`. Run them in Power BI Desktop DAX Query View after the model loads and refreshes.

Compare both outputs on the same source snapshot, date range and filter context.

| Measure | Comparison grain |
|---|---|
| Gross purchase revenue | Daily date and selected period |
| Canonical transactions | Daily date and selected period |
| Mean Daily AOV | Daily AOV values, followed by an unweighted mean |
| Session purchase conversion | Daily date and selected period, using purchase sessions divided by identified sessions |
| Buyer-to-viewer user ratio | One product ID |
| Cohort retention | Cohort month and months since first purchase |
| New and repeat purchasers | Activity month |
| Device purchase conversion | Device category, operating system and browser |

Buyer-to-viewer user ratio is descriptive, not a conversion probability. Distinct user sets can overlap, so the ratio may exceed 1. The semantic measure is blank when more than one product ID is in context.

## Comparison tolerances

- Counts must match exactly.
- Compare USD values to cents and investigate differences greater than USD 0.01.
- Compare rates to six decimal places or the precision returned by BigQuery.
- Preserve NULL values. Do not convert missing financial measures to zero to force agreement.

## Runtime status

The six BigQuery marts have been materialised in project `commerceiq-ecommerce-analytics`. The current SQL validation result sets still require review. The PBIP source validator covers structure and bindings, but does not load the Power BI engine.

Desktop refresh, DAX execution, numeric reconciliation, slicer and cross-filter verification, report rendering and PBIX export remain required runtime checks. Record actual outputs and unresolved differences. Do not fill the evidence table with estimates or fixture values.
