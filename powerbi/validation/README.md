
# Metric reconciliation evidence

## Reproducible source validation

Run from the repository root. For a local run before Account 1's PR #2 is merged, first copy `docs/data_contract.md` from Account 1's reviewed branch into `docs/`; the Power BI source validator deliberately fails closed if the shared contract is missing:

```bash
python powerbi/validation/validate_project.py
```

The script checks all 66 curated-mart column bindings and their Power Query/TMDL type mappings against docs/data_contract.md; TMDL DAX column/measure references; Executive and Product measure bindings; report page/visual/theme definitions; and the four date relationship endpoints. It also verifies that each of the six semantic tables has its own Import partition connected to its matching contracted BigQuery mart with the required billing-project, data-project and dataset parameters; both date dimensions are generated as inclusive contiguous calendars; Customer ID remains hidden; Product ID remains the product-grain key; and the SQL/DAX reconciliation references use the same selected-period session numerator and denominator. USD fields are checked against the model's `decimal` type and numeric rates against `double`. It uses only the Python standard library. Account 3's GitHub Actions workflow checks out the shared contract from Account 1 PR #2 head `d8a67739b0fc6f2aabc482cf51aa04dfddde6020` and stages it for validation; update that pin when Account 1 publishes a changed contract version. On Account 3 source SHA `c0b698295489296abae22c589377c39bf88f6a26`, both the pull-request workflow and push workflow passed all 465 source-level checks (6 mart schemas, 2 date dimensions, 4 relationships, 43 explicit measures, 4 pages and 36 visuals): [pull-request validation run #48](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47684882275) and [push validation run #47](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47684876787). This is static source validation only; it does not replace Desktop or BigQuery runtime validation.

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

BigQuery NUMERIC fields use Power Query `type number`; USD measures are modeled as TMDL `decimal`, while rate fields use TMDL `double`. Record exact source precision and displayed-value comparison. For presentation, compare USD rounded to cents and investigate discrepancies greater than USD 0.01 at the comparison grain. For rate measures, compare at six decimal places or the source precision when available. Count fields should match exactly.
