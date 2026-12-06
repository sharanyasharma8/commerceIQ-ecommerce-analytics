# Investigation 3 — Observed customer retention and repeat purchasing

**Status: Awaiting authoritative SQL output**

**Execution status:** Not run against historical business data. No Account 1 customer summary or cohort-retention outputs were available in the target repository. No numerical finding is asserted here.

## Business question

What do observed cohort-retention curves and purchase histories indicate about repeat purchasing and customer activity?

## Initial observation

Pending execution against the curated `cohort_retention` and `customer_summary` outputs.

## Hypothesis

Observed retention and repeat-purchase behaviour differ by cohort and customer segment, helping distinguish sustained engagement from one-time purchasing.

## Data required

The authoritative outputs must provide cohort month, period, cohort size, retained customers and SQL-defined retention rate, together with customer identifier, SQL repeat-customer label, purchase frequency, purchase recency, observed-period monetary value and segment where available.

## Analytical method

1. Compare SQL-provided cohort retention rates at equivalent cohort ages.
2. Summarise the SQL repeat-customer label and purchase frequency.
3. Compare segment distributions of frequency, recency and observed-period monetary value.
4. Avoid extrapolating a static observation window into lifetime value.

## Numerical results

**Not available.** The required historical customer and cohort outputs were not present. Results will be populated by `scripts/run_investigations.py` when authoritative outputs are supplied.

## Appropriate tables

The executable report will include the full supplied cohort-period retention table, repeat-purchase group summary and segment comparison.

## Data-quality caveats

Newer cohorts may be right-censored. Frequency, recency and observed-period value are bounded by the source observation window; they are not lifetime measures. Verify customer identity stitching, returns/refunds and cohort definitions against the SQL contract.

## Business interpretation and practical recommendation

Pending source-backed results. Compare mature cohorts at equal ages, identify observed segments for further study, and test lifecycle interventions with pre-registered metrics and guardrails.
