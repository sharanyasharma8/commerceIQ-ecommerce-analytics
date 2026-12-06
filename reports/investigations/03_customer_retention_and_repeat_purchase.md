# Observed customer retention and repeat purchasing

**Data status:** The analysis method and report generator are implemented. Source-backed numerical results are pending execution against the materialised customer cohort and RFM marts. No fixture values are presented as historical sample findings.

## Business question

What do purchase-retention cohorts and the customer RFM snapshot indicate about observed repeat purchasing, recency and monetary value?

## Initial observation

Pending execution against the curated customer marts.

## Hypothesis

Observed retention and purchase activity differ by cohort age and customer RFM profile. Comparing mature cohorts at equivalent ages may identify areas for lifecycle follow-up.

## Data used

- `mart_customer_cohorts`: cohort and activity months, months since first purchase, cohort size, retained customers and SQL-defined retention rate.
- `mart_customer_rfm`: customer key and type, snapshot and purchase dates, recency, transaction frequency, observed monetary value and average order value.

## Analytical method

1. Preserve the SQL retention rate by cohort and months since first purchase.
2. Define the descriptive repeat-purchase group as `frequency_transactions > 1`.
3. Compare descriptive RFM bands: single (1), repeat (2 to 3), frequent (4+); recent (0 to 30 days), cooling (31 to 60 days), and lapsed (more than 60 days).
4. Report observed-window monetary value only. Do not estimate lifetime value.

## Numerical results

Pending execution against the actual curated marts. The report generator produces cohort-period retention, observed repeat-purchase summaries and descriptive RFM comparisons.

## Data-quality caveats

- The cohort mart contains a row when at least one customer in that cohort purchased in the activity month. Absence of a later row means no observed purchase in that month.
- Newer cohorts are right-censored and must be compared at equivalent cohort ages.
- The customer key uses `user_id` when present and otherwise `user_pseudo_id`. This is not cross-device identity stitching.
- RFM values describe the sample window, not lifetime or future behaviour.
- Null monetary values remain null when transaction revenue is unavailable.

## Business interpretation

Use mature-cohort comparisons to understand observed purchase retention. RFM bands organise descriptive follow-up but are not official source segments or causal explanations.

## Practical recommendation

Prioritise cohorts with weaker retention at comparable ages and customers with long observed recency for further lifecycle analysis. Evaluate any intervention through a separate pre-registered experiment.