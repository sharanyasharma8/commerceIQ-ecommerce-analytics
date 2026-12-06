
# Metric reconciliation evidence

## Reproducible source validation

Run from the repository root after Account 1's PR #2 data contract is integrated into the same branch (or after both PRs are merged to the integration branch):

```bash
python powerbi/validation/validate_project.py
```

The script checks all 66 curated-mart column bindings against docs/data_contract.md, DAX column and measure references, the single-Product-ID conversion guard, the Executive session-card bindings, product detail key, report page/visual bindings, theme registration, and required date relationships. It uses only the Python standard library. The current Account 3 branch is separate from Account 1, so docs/data_contract.md is not yet in this branch; the validator intentionally fails closed until that upstream contract is integrated. It does not replace Desktop or BigQuery runtime validation.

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

Product conversion is reconciled per `product_id`. The semantic measure is blank when the filter context contains more than one product ID; do not compare a category or grand-total distinct-user ratio.

## Evidence rule

A check is complete only after the source SQL query and DAX query have both been run on the same date and dimension filter context, with values compared at the stated grain. A successful JSON/TMDL file review is not numerical reconciliation. Do not fill this table with estimated values.

## Tolerances

BigQuery NUMERIC is mapped into Power BI decimal model columns. Record exact source precision and displayed-value comparison. For presentation, compare USD rounded to cents and investigate discrepancies greater than USD 0.01 at the comparison grain. For rate measures, compare at six decimal places or the source precision when available. Count fields should match exactly.
