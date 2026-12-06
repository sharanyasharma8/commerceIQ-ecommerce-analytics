# Weekly commerce performance report

**Data label:** SYNTHETIC FIXTURES — demonstration only; not historical business results  
**Reporting period:** 2021-01-25 to 2021-01-31 (7 calendar days)  
**Comparison period:** 2021-01-18 to 2021-01-24  
**Current period dates with source rows:** 7 of 7  
**Comparison period dates with source rows:** 7 of 7

## Executive summary

- **Gross revenue (USD):** 96,100.00
- **Distinct transactions:** 778
- **Mean daily SQL average order value (USD):** 123.44
- **Mean daily active users (SQL metric):** 4,728.6
- **Mean daily purchasers (SQL metric):** 106.3

## Period-over-period performance

- **Gross revenue:** +46.7%
- **Distinct transactions:** +44.1%
- **Mean daily SQL AOV:** +1.8%
- **Mean daily active users:** +16.8%

## Product and category observations

Footwear has the highest median product-level add-to-cart item-row count (220.5 across 2 products).

| category    |   product_count |   median_product_view_item_rows |   median_add_to_cart_item_rows |   median_purchase_item_rows |   median_buyer_users |   median_units_sold |   median_item_revenue_usd |
|:------------|---------------:|--------------------------------:|-------------------------------:|-----------------------------:|---------------------:|--------------------:|--------------------------:|
| Footwear    |              2 |                          980.00 |                         220.50 |                       100.00 |                92.50 |              104.00 |                  10260.00 |
| Apparel     |              2 |                         1115.00 |                         154.50 |                        58.50 |                53.00 |               60.00 |                   3060.00 |
| Accessories |              2 |                          575.00 |                         107.50 |                        47.00 |                44.50 |               49.50 |                   3700.00 |
| Home        |              2 |                          800.00 |                          88.00 |                        35.00 |                33.00 |               36.50 |                   1165.00 |

The v1.0 product mart publishes product-view, add-to-cart, and purchase item-row counts plus distinct user counts, but no product-level add-to-cart rate or price band. Absolute item-row counts are not a conversion probability; no product conversion rate or price band is inferred in Python.

## Funnel and device performance

Funnel source dates represented in this report: 2021-01-30 to 2021-01-31 (2 distinct dates; 6 source rows).

Across source rows, the median view-to-cart SQL rate is highest on desktop (24.1%) and lowest on tablet (14.3%).

| device_category   |   view_to_cart_rate |   cart_to_checkout_rate |   checkout_to_purchase_rate |   session_purchase_conversion_rate |
|:------------------|--------------------:|------------------------:|----------------------------:|-----------------------------------:|
| desktop           |               0.241 |                   0.744 |                       0.740 |                              0.108 |
| mobile            |               0.174 |                   0.584 |                       0.616 |                              0.047 |
| tablet            |               0.143 |                   0.584 |                       0.553 |                              0.034 |

Rates above are medians across SQL source rows grouped by device. Source rows are split by date, operating system and browser; these medians are not re-aggregated weekly rates.

## Customer activity

The supplied RFM snapshot contains 10 customers; 6 have more than one observed transaction. Median observed frequency is 2.00, median recency is 20 days, and median observed monetary value is USD 152.50. These are sample-window RFM values, not lifetime or weekly-active customer counts.

## Important findings and recommendations

1. Use product item-row volumes alongside exposure and stock context; absolute add-to-cart item-row counts are not conversion probabilities.
2. Locate device-stage differences using the SQL-provided funnel transition rates, then inspect the affected journey and denominator coverage.
3. Compare cohort retention at equivalent cohort ages and use RFM recency/frequency as observed-window descriptors, not lifetime value or predicted propensity.

## Data limitations

- This report uses supplied static analytical outputs; it does not trigger a scheduled refresh or fetch new transactions.
- Account 1's frozen v1.0 contract defines the six marts and their grains in [the Account 1 SQL foundation branch](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/blob/work/account-1-sql-foundation/docs/data_contract.md). All source rates are passed through from SQL.
- Period AOV is not recalculated: the daily mart does not publish the count of transactions with non-null revenue needed to construct a valid weekly weighted AOV. The mean daily SQL AOV is shown instead.
- NULL revenue/AOV values are preserved; seven-day means are suppressed unless all seven source dates and values are available.
- Customer RFM metrics are limited to the source observation window and should not be interpreted as lifetime behaviour.
- Any comparison is only valid when the required source dates and dimensions are present; missing dates are not imputed.