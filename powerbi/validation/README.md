
# Metric reconciliation evidence

## Reproducible source validation

Run from the repository root. For a local run before Account 1's PR #2 is merged, first copy `docs/data_contract.md` from Account 1's reviewed branch into `docs/`; the Power BI source validator deliberately fails closed if the shared contract is missing:

```bash
python powerbi/validation/validate_project.py
```

The script checks all 66 curated-mart column bindings against docs/data_contract.md, DAX column and measure references, the single-Product-ID conversion guard, the Executive session-card bindings, product detail key, report page/visual bindings, theme registration, and required date relationships. It uses only the Python standard library. Account 3's GitHub Actions workflow checks out the shared contract from Account 1 commit `d8a67739b0fc6f2aabc482cf51aa04dfddde6020` and stages it for validation; update that pin when Account 1 publishes a new contract version. The workflow passed on Account 3 source SHA `f9ee52c53211bb0e151c7f38803338bc5e631d18` after updating the validator for the frozen plain-text v1.0 contract headings and normalizing parsed field names (272 source-level checks, 6 mart schemas, 2 date dimensions, 4 relationships, 43 explicit measures, 4 pages, 36 visuals): [latest Power BI source validation run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47680385907). This is static source validation only; it does not replace Desktop or BigQuery runtime validation.

## Prepared checks

The independent BigQuery queries are in reconciliation.sql; set the BigQuery editor's default project to the project containing commerceiq_marts before running them. Corresponding semantic-model results are in reconciliation.dax. Account 1's SQL branch now contains all six mart definitions and a 66-column schema test, but BigQuery execution remains pending because the authenticated BigQuery integration is unavailable.

| Check | Expected comparison grain | Current execution status |
|---|---|---|
| Purchase revenue | Daily and selected period | Not run: BigQuery tables/runtime evidence not supplied |
| Transactions | Daily and selected period | Not run: BigQuery tables/runtime evidence not supplied |
| Mean Daily AOV | Daily AOV values, then unweighted mean | Not run: BigQuery tables/runtime evidence not supplied |
| Session purchase conversion | Daily date and selected period; SUM(purchase_sessions) / SUM(sessions) from Funnel | Not run: BigQuery tables/runtime evidence not supplied |
| Product conversion | One row per product_id | Not run: BigQuery tables/runtime evidence not supplied |
| Cohort retention | cohort_month × months_since_first_purchase | Not run: BigQuery tables/runtime evidence not supplied |
| New/repeat purchasers | activity_month, split by months_since_first_purchase = 0 vs > 0 | Not run: BigQuery tables/runtime evidence not supplied |
| Filter behavior | Date to Daily KPIs/Funnel/Cohort Activity; Cohort Date to Cohort Month | Structural relationships authored; Desktop verification pending |
| Aggregation grain | Table grains and one-to-many date dimensions | Defined in TMDL; engine load validation pending |
| Refresh and connector | Six BigQuery curated marts | Not run: BigQuery access and Desktop are not available here |

Buyer-to-viewer user ratio is reconciled per `product_id` as a descriptive ratio, not a conversion probability. The two distinct-user sets are not guaranteed to be nested and the ratio can exceed 1. The semantic measure is blank when the filter context contains more than one product ID; do not compare a category or grand-total distinct-user ratio.

## Evidence rule

A check is complete only after the source SQL query and DAX query have both been run on the same date and dimension filter context, with values compared at the stated grain. A successful JSON/TMDL file review is not numerical reconciliation. Do not fill this table with estimated values.

## Tolerances

BigQuery NUMERIC is mapped into Power BI decimal model columns. Record exact source precision and displayed-value comparison. For presentation, compare USD rounded to cents and investigate discrepancies greater than USD 0.01 at the comparison grain. For rate measures, compare at six decimal places or the source precision when available. Count fields should match exactly.
