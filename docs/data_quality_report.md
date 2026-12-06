# Data quality report

## Status and evidence boundary

**Execution update — 2026-12-06:** The user successfully ran `sql/99_build_all.sql` in BigQuery Sandbox in project `commerceiq-ecommerce-analytics`. BigQuery reported SUCCESS with 16 statements processed (three dataset declarations plus 13 table builds); the Explorer showed the staging, intermediate and marts datasets/tables. The user then ran `sql/98_validate_all.sql`. The supplied screenshot shows `Query completed` and green execution checks for the visible statements.

This confirms the build and validation SQL executed without statement-level query errors. It does **not** prove every data-quality output is PASS: the result rows/statuses (FAIL/WARN/REVIEW/UNAVAILABLE) have not yet been inspected and recorded. The BigQuery job IDs were not visible in the screenshots. Consequently no live event counts, row counts, missingness rates, revenue totals, reconciliation deltas, or PASS/FAIL data-quality outcomes are asserted in this report yet.

The ChatGPT BigQuery connector remains unavailable in this chat, but this is no longer a blocker to the user's direct BigQuery Console execution. The remaining SQL acceptance work is to review the completed validation result sets, record the real job IDs and results below, and resolve any FAIL outcomes. Static source validation and successful query execution are distinct from data-quality acceptance.

## Implemented checks and expected outcomes

| Check | Script | Expected behaviour / failure criteria | Actual result in this workspace | Remaining limitation |
|---|---|---|---|---|
| Source schema and nested field coverage | 00_profiling/00_schema_inventory.sql | Inspect current field paths and per-day table coverage. | Not executed; pending. | Published schema examples do not prove every field exists in every live source table. |
| Required source schema | 90_tests/19_required_source_field_schema.sql | Every field path referenced by staging must be present in every daily source table; missing path/table coverage FAILS. | Executed in validation batch; result set not yet reviewed/recorded. | Metadata path coverage does not measure populated values. |
| Event names/counts/date range | 00_profiling/01_event_inventory.sql | Return per-event counts and actual date bounds within the sample window. | Not executed; pending. | Runtime event inventory unavailable. |
| User/session/transaction/device/acquisition/revenue coverage | 00_profiling/02_identifier_coverage.sql | Return actual non-null row counts for each field family. | Not executed; pending. | Coverage remains unquantified. |
| Parameter and item field coverage | 00_profiling/03_nested_parameter_item_coverage.sql | Profile observed parameter keys, typed values, and item-field presence. | Not executed; pending. | Schema availability does not imply populated values. |
| Exact duplicate source rows | 00_profiling/04_source_duplicate_rows.sql | Identify identical rows per source table. | Not executed; pending. | Without a source event ID, semantically repeated-but-not-identical events cannot be deduplicated reliably. |
| Duplicate parameter keys | 90_tests/20_duplicate_event_parameter_keys.sql | Report event parameter keys repeated within a source event; WARN and inspect MAX selection. | Executed in validation batch; result set not yet reviewed/recorded. | Multiple parameter values for a key may be ambiguous. |
| Duplicate transaction IDs | 90_tests/01_duplicate_transaction_ids.sql | Any transaction ID on multiple purchase events is returned for review. | Executed in validation batch; result set not yet reviewed/recorded. | Some repeats may be reused IDs; canonical earliest event is a stated modelling rule. |
| Missing user/session identifiers | 90_tests/02_missing_identifiers.sql and 90_tests/11_session_key_coverage.sql | Quantify missing keys; modeled session count must equal distinct complete source pairs. Model mismatch FAIL; missing source keys WARN. | Executed in validation batch; result set not yet reviewed/recorded. | No session can be recovered when either key component is absent. |
| Transaction identifier coverage | 90_tests/14_transaction_identifier_coverage.sql | Canonical transaction count must equal distinct source purchase IDs; missing or duplicate IDs WARN. | Executed in validation batch; result set not yet reviewed/recorded. | Missing transaction IDs cannot be counted as distinct orders. |
| Product IDs and quantities | 90_tests/03_invalid_product_identifiers.sql | Negative quantities FAIL; missing product ID/quantity WARN and are not imputed. | Executed in validation batch; result set not yet reviewed/recorded. | Incomplete items cannot enter product mart without product ID. |
| Product catalog consistency | 90_tests/13_product_catalog_consistency.sql | Report product IDs with multiple observed non-null names/brands/primary categories; WARN. | Executed in validation batch; result set not yet reviewed/recorded. | Dimension uses latest non-null value, which does not prove canonical master data. |
| Source/transaction/daily revenue reconciliation | 90_tests/04_purchase_revenue_reconciliation.sql | Source and transaction model and daily mart gross revenue totals should agree within USD 0.01 under the same canonical event rule. | Executed in validation batch; result set not yet reviewed/recorded. | Validates gross purchase revenue only, not refund netting or item revenue equality. |
| Item/order revenue diagnostic | 90_tests/18_item_vs_order_revenue_diagnostic.sql | Compare canonical event revenue to summed item revenue; MATCH within USD 0.01, otherwise REVIEW; NULL inputs are UNAVAILABLE. | Executed in validation batch; result set not yet reviewed/recorded. | Item and event amounts need not reconcile exactly because semantics and obfuscation may differ. |
| Event/item row preservation | 90_tests/05_event_item_multiplication.sql and 90_tests/17_item_grain_integrity.sql | Source/staged event rows, event-item positions, item key uniqueness, and event-grain revenue must agree; mismatch FAIL. | Executed in validation batch; result set not yet reviewed/recorded. | Synthetic fixture demonstrates the multiplication hazard but is not source evidence. |
| Funnel event reach | 90_tests/06_funnel_event_coverage.sql | Identified stage session counts cannot exceed corresponding event counts; zero event stage WARN. | Executed in validation batch; result set not yet reviewed/recorded. | Stage reach is not an exact ordered transition. |
| Event sequence ambiguity | 90_tests/12_funnel_event_sequence_diagnostics.sql | Quantify timestamp inversions and equal-timestamp ambiguities; findings WARN. | Executed in validation batch; result set not yet reviewed/recorded. | Batch ordering fields are absent from this sample schema; true device-side order cannot be reconstructed for timestamp ties. |
| Cohort/RFM calculations | 90_tests/07_invalid_cohort_calculations.sql and 90_tests/15_customer_rfm_cohort_quality.sql | No negative/inconsistent month offsets, retained > cohort, incorrect month-zero retention, duplicate RFM keys, negative recency, invalid frequency, or invalid monetary values. | Executed in validation batch; result set not yet reviewed/recorded. | Recent cohorts are immature at sample cutoff; missing later periods are censored observations. |
| Financial null/negative checks | 90_tests/08_financial_value_checks.sql | Negative purchase/refund/item price/revenue FAIL; null purchase/refund/item amounts WARN. Refund totals are diagnostic only. | Executed in validation batch; result set not yet reviewed/recorded. | Gross revenue is not net of refunds; source obfuscation may cause gaps. |
| Event date validity | 90_tests/16_event_date_validity.sql | Null/unparseable/out-of-window event dates FAIL. | Executed in validation batch; result set not yet reviewed/recorded. | No malformed-date count available. |
| Mart grain | 90_tests/09_mart_grain_checks.sql | No duplicate logical key groups in any of six marts. | Executed in validation batch; result set not yet reviewed/recorded. | Cannot establish mart uniqueness without execution. |
| Mart schema contract | 90_tests/10_mart_schema_contract.sql | All 66 expected columns exist with exact types; no extras. No rows means PASS. | Executed in validation batch; result set not yet reviewed/recorded. | Materialized mart schemas remain unverified. |

## Financial and funnel safeguards

1. **Event versus item revenue:** event purchase revenue remains in stg_events and canonical transactions. Item revenue remains in event-item rows and canonical transaction items. Never SUM event revenue after item UNNEST.
2. **Purchase events versus transactions:** purchase event rows without transaction IDs remain in event counts and identified session purchase reach where session keys exist. They do not create transaction records or transaction revenue.
3. **Refund treatment:** refund value is staged, totalled, and validated but not deducted from gross purchase revenue. No net revenue field exists in the six marts.
4. **Sessions:** identified by pseudonymous user plus GA4 session ID. Incomplete pairs remain in event stage and are excluded from identified sessions.
5. **Funnel sequencing:** funnel metrics are overlapping session reach measures. Order diagnostics use source event timestamps only; equal timestamps and absent batch ordering columns prevent exact path inference.
6. **Customer cohorts:** first purchase is first canonical purchase observed during the three-month sample, not lifetime-first. Recent cohorts have incomplete follow-up.
7. **Product attributes:** latest non-null name, brand, and primary category are selected deterministically; inconsistent observations are surfaced separately. Product users are distinct pseudonymous users within each product.
8. **RFM:** snapshot date is maximum event date in the sample; outputs contain raw R/F/M inputs only, not scores or segment bands.

## Runtime result log

Populate only with real query output.

| Run date UTC | Source event rows | Staged event rows | Item rows | Purchase events | Identified sessions | Distinct transaction IDs | Duplicate transaction IDs | Source/model revenue delta USD | DQ failures | Evidence link / query job ID |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2026-12-06 | — | — | — | — | — | — | — | — | Pending result review | BigQuery build and validation screenshots; job IDs not visible |

## Triage

- **FAIL:** stop downstream use of the affected output until resolved or an evidenced source exception is documented.
- **WARN:** quantify and disclose the limitation; do not silently drop or impute source values.
- **PASS:** the specific test passed under its stated rule; it does not prove semantic correctness of every upstream source field.
