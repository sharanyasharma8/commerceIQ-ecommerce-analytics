# Investigation 3 — Observed customer retention and repeat purchasing

**Status: Awaiting authenticated Python read of the materialised source marts**

**Exact blocker:** Account 1 has materialised all six marts in BigQuery Sandbox project `commerceiq-ecommerce-analytics`. Account 1's latest branch head is `7aa84855de2c907285861c6754ea32293289b88d`; it includes `sql/97_profile_all.sql` for the five source profilers and the strengthened `sql/98_validate_all.sql`. Neither current script has yet been run/reviewed against the already-materialised tables. This Python execution environment has no Google ADC identity, the BigQuery connector is disabled by the account administrator, and no actual mart export is attached. The Python read has not been run here; no numerical GA4 finding is asserted. See `docs/round3_actual_data_execution.md` for the direct BigQuery and PowerShell export routes.

## Business question

What do the purchase-retention cohorts and customer RFM snapshot indicate about observed repeat purchasing, recency and monetary value?

## Initial observation

Pending execution against the curated customer marts. No synthetic fixture values are represented as GA4 findings.

## Hypothesis

Observed retention and purchase activity differ by cohort age and customer RFM profile. Comparing mature cohorts at equivalent ages may identify areas for lifecycle follow-up.

## Data used

- `mart_customer_cohorts`: `cohort_month`, `activity_month`, `months_since_first_purchase`, `cohort_customers`, `retained_customers`, and SQL-defined `retention_rate`.
- `mart_customer_rfm`: customer key/type, snapshot and purchase dates, `recency_days`, `frequency_transactions`, `monetary_value_usd`, and average order value.

## Analytical method

1. Preserve the source retention rate by cohort and months since first purchase.
2. Define the descriptive repeat-purchase group as `frequency_transactions > 1` (not a separately sourced KPI).
3. Compare transparent RFM bands: single (1), repeat (2–3), frequent (4+); recent (0–30 days), cooling (31–60 days), and lapsed (>60 days).
4. Report observed-window monetary value only; do not estimate lifetime value.

## Numerical results

**Pending BigQuery execution.** The executable report writes cohort-period retention, observed repeat-purchase group summaries and descriptive RFM segment comparisons.

## Data-quality caveats

- The cohort mart contains a row for a cohort/activity month where at least one cohort customer purchased; absence of a later row represents no observed retained purchase.
- Newer cohorts are right-censored and must be compared at equivalent ages.
- The customer key uses `user_id` when present and otherwise `user_pseudo_id`; this is not guaranteed cross-device identity stitching.
- RFM values describe the source sample window, not lifetime or future behaviour.
- Null monetary values are retained when transaction revenue is unavailable.

## Business interpretation

Use mature-cohort comparisons to understand observed purchase retention. RFM bands organise descriptive follow-up but are not SQL-defined customer segments or causal explanations.

## Practical recommendation

Prioritise cohorts with weaker retention at comparable cohort ages and customers with long observed recency for further lifecycle analysis. Evaluate any intervention through a separate pre-registered experiment.