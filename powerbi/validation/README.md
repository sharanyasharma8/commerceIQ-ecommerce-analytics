
# Metric reconciliation evidence

## Reproducible source validation

Run from the repository root. For a local run before Account 1's PR #2 is merged, first copy `docs/data_contract.md` from Account 1's reviewed branch into `docs/`; the Power BI source validator deliberately fails closed if the shared contract is missing:

```bash
python powerbi/validation/validate_project.py
```

The script checks all 66 curated-mart column names and BigQuery types against the frozen contract, including the Power Query and TMDL source-column/type mappings; all 43 DAX measure definitions and their required aggregation/grain semantics; every DAX column/measure reference; Executive/Product measure bindings; report page/visual/theme definitions; and all four date relationship endpoints. It verifies that each semantic table has its own Import partition connected to the correct BigQuery mart, with billing/data project `commerceiq-ecommerce-analytics` and dataset `commerceiq_marts`; both date dimensions are inclusive contiguous calendars; Customer ID is hidden and never projected by a visual; Product ID remains the product-grain key; and SQL/DAX comparisons align by date range and product, cohort, funnel, device and customer snapshot grain. It also checks the report titles that disclose full-window snapshots, monthly purchasing retention, no RFM segments and non-sequential Funnel reach. Contract NUMERIC columns use Power Query `type number` and TMDL `double` (Power BI Decimal Number), with USD formatting applied separately. Account 3's workflow checks out the unchanged v1.0 contract at Account 1 commit `d8a67739b0fc6f2aabc482cf51aa04dfddde6020`. On Account 3 source commit `2d6fef45b0c9a461f41aa649df6bcc01b4cef95d`, both workflows passed 671 source-level checks: [pull-request validation run #88](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47687847937) and [push validation run #87](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47687843475). This is static source validation only; it does not replace Power BI Desktop loading, BigQuery Import refresh, DAX execution, numerical reconciliation or rendered screenshot review.

## Prepared checks

The independent BigQuery queries are in reconciliation.sql; set the query's default project to `commerceiq-ecommerce-analytics`. Corresponding DAX Query View statements are in reconciliation.dax. Account 1's PR #2 records a successful six-mart build in this project, but its newest validation batch was strengthened after the recorded execution; the current result sets and source-profiling outputs still require review before SQL data-quality acceptance.

| Check | Expected comparison grain | Current execution status |
|---|---|---|
| Purchase revenue | Daily and selected period | Query pair prepared; not yet executed in Power BI/BigQuery comparison |
| Transactions | Daily and selected period | Query pair prepared; not yet executed |
| Mean Daily AOV | Daily values and selected-period unweighted mean | Query pair prepared; not yet executed |
| Session purchase conversion | Daily date and selected period; SUM(purchase_sessions) / SUM(sessions) from Funnel | Query pair prepared; not yet executed |
| Buyer-to-viewer user ratio and product values | One row per product_id | Query pair prepared; not yet executed |
| Cohort retention | cohort_month × activity_month × months_since_first_purchase | Query pair prepared; not yet executed |
| New/repeat purchasers | activity_month, split by months_since_first_purchase = 0 vs > 0 | Query pair prepared; not yet executed |
| Funnel dimensions | event_date × device_category × operating_system × browser | Query pair prepared at exact source grain; not yet executed |
| Device snapshot | device_category × operating_system × browser | Query pair prepared at exact snapshot grain; not yet executed |
| Customer RFM snapshot | Full-window summary over all customer rows | Query pair prepared; not yet executed |

Buyer-to-viewer user ratio is reconciled per `product_id` as a descriptive ratio, not a conversion probability. The two distinct-user sets are not guaranteed to be nested and the ratio can exceed 1. The semantic measure is blank when the filter context contains more than one product ID; do not compare a category or grand-total distinct-user ratio.

## Evidence rule

A check is complete only after the source SQL query and DAX query have both been run on the same date and dimension filter context, with values compared at the stated grain. A successful JSON/TMDL file review is not numerical reconciliation. Do not fill this table with estimated values.

## Comparison and discrepancy handling

There is no contract-approved numeric tolerance. Compare unrounded query outputs at the same grain, date window and filter context. Counts must match exactly. For NUMERIC measures, preserve the raw source and DAX values and investigate every difference before recording PASS/FAIL. Display rounding (for example, USD cents) is presentation only and must not hide a source-value discrepancy. BigQuery NUMERIC fields use Power Query `type number` and TMDL `double`; Power BI Decimal Number has up to 15 significant digits, so its actual comparison precision must be checked against the materialised source values.
