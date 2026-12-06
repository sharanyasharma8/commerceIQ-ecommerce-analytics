# Data quality report

## Status and evidence boundary

This report defines the checks and failure criteria implemented for the GA4 sample. Query-derived counts and rates are deliberately left unreported until the profiling and validation SQL has been executed in BigQuery. No event totals, missingness percentages, duplicate counts, or reconciliation outcomes are estimated.

The source is documented as an obfuscated GA4 export covering 2020-11-01 through 2021-01-31. The publisher notes that placeholder values and incomplete internal consistency may occur. Missing identifiers and some null dimensions can be expected observations, but they remain visible and must not be silently imputed.

## Implemented validation suite

| Check | Script | Failure condition | Warning / interpretation |
|---|---|---|---|
| Duplicate transaction identifiers | `sql/90_tests/01_duplicate_transaction_ids.sql` | Any transaction ID appears on more than one purchase event. | One earliest event is retained in the transaction model; review because reused IDs may represent distinct orders. |
| Missing user/session identifiers | `02_missing_identifiers.sql` | No hard failure by default; coverage and status are reported. | Any missing pseudonymous user or incomplete session key is WARN; affected records are excluded from identified-user/session metrics. |
| Product identifiers and quantities | `03_invalid_product_identifiers.sql` | Negative item quantity. | Missing product ID or quantity is WARN; rows without product IDs are excluded from product marts. |
| Purchase revenue reconciliation | `04_purchase_revenue_reconciliation.sql` | Source-to-transaction or transaction-to-daily revenue difference exceeds USD 0.01. | Reconciliation follows the documented earliest-purchase-event rule per transaction ID. |
| Event/item row multiplication | `05_event_item_multiplication.sql` | Source/staged event counts differ; item-position counts differ; or event-level revenue differs by more than USD 0.01. | Event-level revenue is not exposed in the flattened item model. |
| Funnel event coverage | `06_funnel_event_coverage.sql` | Identified sessions for a stage exceed source event rows for that stage. | A zero count for a stage is WARN, not FAIL; verify whether the source contains that event. |
| Cohort calculations | `07_invalid_cohort_calculations.sql` | Negative month offset, retained customers exceed cohort size, rate outside [0,1], or month-zero retention differs from 1. | Cohorts describe repeat purchases, not active website visits. |
| Financial values | `08_financial_value_checks.sql` | Negative purchase revenue, negative refund value, negative item revenue, or negative item price. | Null purchase or item revenue is WARN; null values are never coerced to zero. |
| Mart row grain | `09_mart_grain_checks.sql` | Any duplicate logical key in the six marts. | Zero duplicate key groups means the grain checks pass. |
| Mart schema contract | `10_mart_schema_contract.sql` | Any missing/extra column or data type differing from the v1.0 contract. | The check reads the target dataset's `INFORMATION_SCHEMA.COLUMNS`; no rows means the six mart schemas match the contract. |

## Expected model-level safeguards

1. Event staging preserves one row per source record and retains `items` as an array.
2. Item staging has one row per event-item position. It does not contain event-level purchase revenue.
3. Sessions require both `user_pseudo_id` and `ga_session_id`.
4. Transactions require a non-empty transaction identifier and use one canonical event per identifier.
5. Customer and cohort models exclude transactions without an identifiable customer key.
6. Product performance excludes item rows without a product identifier.
7. Ratios use `SAFE_DIVIDE` with explicit NUMERIC casts for count-based rates; a missing denominator produces NULL.
8. Revenue remains NULL when all contributing source revenue values are NULL.

## Runtime result log

Populate this table after running the SQL in a configured BigQuery project.

| Run date (UTC) | Source event rows | Item rows | Purchase events | Identified sessions | Transaction IDs | Duplicate transaction IDs | Source/model revenue delta (USD) | Test failures | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Not yet executed | — | — | — | — | — | — | — | — | BigQuery execution evidence required. |

## Triage guidance

- **FAIL:** resolve the defect or document a source-specific exception with evidence before using the affected mart.
- **WARN:** retain the result, quantify affected rows, and document which metrics exclude them.
- **PASS:** the implemented check found no breach under its stated threshold; it does not prove every source value is semantically correct.

A successful row-count or revenue reconciliation is not proof that the underlying source is complete. Review schema inventory, event coverage, identifier coverage, and business limitations together.
