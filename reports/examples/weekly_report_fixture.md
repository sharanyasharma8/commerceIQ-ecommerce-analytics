# Weekly commerce performance report

**Data label:** SYNTHETIC FIXTURES — demonstration only; not historical GA4 data  
**Reporting period:** 2026-11-30 to 2026-12-06 (7 calendar days)  
**Comparison period:** 2026-11-23 to 2026-11-29  
**Days with data in period:** 7 of 7

## Executive summary

- **Revenue:** 74,800.00
- **Transactions:** 859
- **Average order value (SQL daily AOV, transaction-weighted):** 87.08
- **Average daily active customers (SQL metric):** 470.4

## Period-over-period performance

- **Revenue:** +16.0%
- **Transactions:** +11.1%
- **AOV:** +4.4%
- **Average daily active customers:** +13.3%

## Product and category observations

The highest median SQL add-to-cart rate among categories shown is Footwear (22.9%; 2 products).

| category    |   count |   median |
|:------------|--------:|---------:|
| Footwear    |       2 |    0.229 |
| Accessories |       2 |    0.190 |
| Apparel     |       2 |    0.120 |
| Home        |       2 |    0.110 |

## Funnel and device performance

The highest mean across supplied device-stage rates is desktop (36.1%); the lowest is tablet (31.2%). This is descriptive across the supplied stages, not a stage-adjusted device effect.

| device_category   | stage          |   stage_conversion_rate |
|:------------------|:---------------|------------------------:|
| mobile            | product_view   |                   1.000 |
| mobile            | add_to_cart    |                   0.158 |
| mobile            | begin_checkout |                   0.082 |
| mobile            | purchase       |                   0.051 |
| desktop           | product_view   |                   1.000 |
| desktop           | add_to_cart    |                   0.210 |
| desktop           | begin_checkout |                   0.133 |
| desktop           | purchase       |                   0.101 |
| tablet            | product_view   |                   1.000 |
| tablet            | add_to_cart    |                   0.140 |
| tablet            | begin_checkout |                   0.070 |
| tablet            | purchase       |                   0.040 |

## Customer activity

The supplied customer snapshot contains 10 rows; median SQL purchase frequency is 2.00 and median SQL recency is 20 days. These are snapshot summaries, not necessarily customers active only in this week.

## Important findings and recommendations

1. Review category-level differences alongside product exposure volume; a high rate on low engagement may not represent the largest commercial opportunity.
2. Inspect stage-level device rates before changing the mobile or desktop journey. The descriptive device average above is not a causal estimate.
3. Use cohort retention and repeat-customer outputs to distinguish acquisition volume from sustained customer activity; do not infer lifetime value from observed-period spend.

## Data limitations

- This report is only as current as the supplied static analytical outputs. It does not trigger a scheduled refresh or fetch new transactions.
- Product, funnel and customer sections are omitted or limited when their corresponding curated outputs are not supplied.
- AOV is an aggregation of the SQL-provided daily AOV values weighted by daily SQL transaction counts; the canonical KPI formula remains owned by the SQL data contract.
- The prior-period comparison is shown only when matching source observations exist. Missing dates are not imputed.
- Customer rows may represent a historical snapshot; the report does not claim that every listed customer purchased in this reporting week.
- Replace the example field mappings with Account 1's authoritative SQL contract before interpreting business results.
