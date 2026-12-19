# CommerceIQ metric and data-quality reconciliation matrix

## Purpose and evidence boundary

This matrix connects the existing metric contract to its source fields, published grain, SQL validation and Power BI reconciliation references. It documents the checks already present; it does not add KPIs or change the frozen contracts.

The source is Google's obfuscated GA4 ecommerce sample for 1 November 2020 through 31 January 2021. Its source grain is one row per exported event, including exact duplicate rows. Event-item rows, identified sessions, canonical transactions and customer keys are separate units.

**Runtime status:** this document is a source-level audit map. It does not claim that all 25 BigQuery data-quality queries were executed against the current source, that live BigQuery values reconcile, or that Power BI Desktop refreshed successfully. Those require the runtime procedures in `sql/98_validate_all.sql`, `powerbi/validation/reconciliation.sql`, and Power BI Desktop.

## Metric-to-source-to-validation matrix

| Metric / subject | SQL definition and source columns | Authoritative grain | Existing validation and interpretation |
|---|---|---|---|
| Event count | Count staged GA4 source event rows. Source: `event_date`, `event_name`; staged surrogate: `event_id`. Exact duplicate source rows are retained. | `mart_daily_kpis`: one row per event date. | `05_event_item_multiplication.sql` compares source and staged event-row counts; `16_event_date_validity.sql` checks parsed date and source-window membership; `09_mart_grain_checks.sql` checks daily mart uniqueness. |
| Active users | Distinct non-empty `user_pseudo_id` per source event date. Missing identifiers are not imputed. | Event date in `mart_daily_kpis`. | `02_missing_identifiers.sql` reports missing pseudonymous identifiers; `10_mart_schema_contract.sql` verifies output fields and types. Interpret as pseudonymous users, not unique people. |
| Identified sessions | Distinct pair `(user_pseudo_id, ga_session_id)`; both fields must be present. Daily sessions are assigned to the session's first observed event date. | Session key in `int_sessions`; event date in daily and funnel marts. | `11_session_key_coverage.sql` compares source and model key sets in both directions and checks duplicate modeled keys; `02_missing_identifiers.sql` reports incomplete keys; `09_mart_grain_checks.sql` checks consumer mart uniqueness. |
| Purchase events | Count source rows where `event_name = 'purchase'`, including events with missing transaction IDs. | Event date in `mart_daily_kpis`. | `14_transaction_identifier_coverage.sql` explicitly separates purchase event rows from identified transactions. Do not relabel purchase events as transactions. |
| Canonical transactions | One non-empty `ecommerce.transaction_id` observed on a purchase event. The earliest received purchase event for a repeated ID is retained as the canonical financial row. | One row per `transaction_id` in `int_transactions`; aggregated by canonical purchase date. | `01_duplicate_transaction_ids.sql` reports repeated IDs as a warning; `14_transaction_identifier_coverage.sql` reconciles source and modeled ID sets and duplicate modeled keys; `09_mart_grain_checks.sql` checks mart keys. Reused transaction IDs can collapse distinct orders and require review. |
| Gross purchase revenue (USD) | Sum canonical `ecommerce.purchase_revenue_in_usd` from identified purchase transactions. Refunds are not subtracted. | Transaction in `int_transactions`; event date roll-up in `mart_daily_kpis` and device snapshot. | `04_purchase_revenue_reconciliation.sql` compares raw-source canonical revenue, `int_transactions`, and daily mart totals; `05_event_item_multiplication.sql` checks event-level revenue is preserved before item expansion. Never sum event revenue after joining to unnested items. |
| Average order value (USD) | Gross transaction revenue divided by the count of canonical transactions whose USD revenue is non-null. Uses safe division; an undefined denominator remains NULL. | Daily, customer or device group as published. | `04_purchase_revenue_reconciliation.sql` validates its revenue basis; `10_mart_schema_contract.sql` validates the published column. The daily mart does not expose the non-null-revenue transaction denominator, so the report's multi-day measure is explicitly Mean Daily AOV, not a weighted period AOV. |
| Item revenue (USD) | Sum `items.item_revenue_in_usd` for canonical transaction item rows; missing values are not inferred from order revenue. | Event-item row `(event_id, item_offset)`; aggregated by `product_id` in `mart_product_performance`. | `17_item_grain_integrity.sql` checks item key uniqueness, parent linkage, offsets and row preservation; `03_invalid_product_identifiers.sql` reports missing IDs / quantities and fails negative quantities; `18_item_vs_order_revenue_diagnostic.sql` labels order-versus-item differences MATCH, REVIEW or UNAVAILABLE. The latter is diagnostic, not a blanket equality gate. |
| Product units and product identity | Item quantity comes from `items.quantity`; product identity comes from `items.item_id`. | Product ID after item-level filtering and aggregation. | `03_invalid_product_identifiers.sql` treats negative quantity as FAIL and missing product IDs/null quantity as WARN; `17_item_grain_integrity.sql` checks item position identity and row preservation; `13_product_catalog_consistency.sql` checks product dimension consistency. |
| Funnel reach / conversion | Counts identified sessions containing `view_item`, `add_to_cart`, `begin_checkout`, and `purchase` events; ratios use safe division. Stage reach can overlap and does not establish ordered transitions. | `mart_funnel_performance`: event date × device category × operating system × browser. | `06_funnel_event_coverage.sql` checks source event coverage; `11_session_key_coverage.sql` checks session identity; `12_funnel_event_sequence_diagnostics.sql` documents sequence limitations; `09_mart_grain_checks.sql` checks the published grain. |
| Customer identity and cohorts | Prefer non-empty `user_id`; otherwise use non-empty `user_pseudo_id` with a type-prefixed key. Cohort is first observed purchase month; activity is observed purchase month. No cross-device identity stitching is inferred. | Customer key for RFM; cohort month × activity month for cohort retention. | `02_missing_identifiers.sql` reports identity gaps; `07_invalid_cohort_calculations.sql` checks month offsets, denominators and retention bounds; `15_customer_rfm_cohort_quality.sql` checks snapshot date, recency, frequency, monetary values and cohort consistency. |
| Device performance | Device attributes: `device.category`, `device.operating_system`, `device.web_info.browser`; source values are preserved, including NULL dimensions. | Device category × operating system × browser in `mart_device_performance`. This is a full-window snapshot, not date-sliceable. | `09_mart_grain_checks.sql` checks device-key uniqueness; `10_mart_schema_contract.sql` checks the published schema; `08_financial_value_checks.sql` covers financial bounds. Power BI must not imply event-date filtering on this snapshot. |
| Event parameters and duplicate source records | Required event parameters are extracted from `event_params`; staging selects MAX of relevant typed values. | Event row / individual parameter key. | `20_duplicate_event_parameter_keys.sql` reports duplicate keys and distinct values as WARN because conflicting duplicates are ambiguous; `04_nested_parameter_item_coverage.sql` profiles key coverage. Do not treat a MAX selection as proof that duplicate values agree. |
| Date-window completeness | Safely parsed `event_date` must remain within 2020-11-01 through 2021-01-31. Event date uses the GA4 property's registered timezone, not UTC. | Source event row and date-based mart. | `16_event_date_validity.sql` fails null/invalid or out-of-window dates; `01_event_inventory.sql` and the source profiler quantify date coverage. Current completeness still requires execution against BigQuery. |
| v1.1 funnel segment extension | Session-category reach by date, primary product category, device, `first_user_source`, and `first_user_medium`. Counts are session-category pairs; first-user fields are not session attribution. | Date × product category × device category × first-user source × first-user medium. | `21_funnel_segment_schema_contract.sql`, `22_funnel_segment_grain.sql`, `23_funnel_segment_category_nulls.sql`, `24_funnel_segment_metric_checks.sql`, and `25_funnel_segment_reconciliation.sql` check contract, grain, nulls, rates and reconciliation to general funnel totals. Category pair counts are non-additive across categories. |

## Revenue and transaction safeguards

1. Keep event-level purchase revenue at event/transaction grain. Do not aggregate it after unnesting `items`.
2. Keep product item revenue at item grain. Do not force it to equal transaction-level revenue; report a diagnostic difference for review.
3. Count purchase events separately from canonical transactions. A purchase event without a usable transaction ID remains an event but does not create a canonical transaction.
4. Repeated transaction IDs are a warning and are collapsed by the documented earliest-event rule. Review those IDs rather than assuming they are duplicate network deliveries.
5. Gross revenue is before refunds. Refund values are profiled in staging but are not deducted from a net-revenue KPI.
6. Preserve NULL financial values and safe-divide semantics. Do not coerce unavailable values to zero for reconciliation.

## Release execution record

Complete this section only after executing the queries against the selected BigQuery project and refreshing the source-controlled Power BI model in Desktop.

| Evidence item | Required record | Status |
|---|---|---|
| Source profile | Project, dataset/table snapshot, execution date, source row count, event-date coverage, identifier and item coverage. | Not recorded in this source-level matrix. |
| SQL validation batch | Run/job IDs and result for all 25 checks in `sql/98_validate_all.sql`; retain WARN/REVIEW rows as evidence. | Not run as part of this PR. |
| Revenue reconciliation | Raw-source, `int_transactions`, daily mart totals and exact difference from check 04. | Requires BigQuery execution. |
| Event/item preservation | Event rows, item rows and event-revenue preservation results from check 05; item key / parent checks from 17. | Requires BigQuery execution. |
| Python reconciliation | Corresponding Python analytical output, input snapshot/window and exact numeric/count differences. | Requires execution using the same source snapshot. |
| Power BI Desktop | Desktop version, refresh time, source job IDs, DAX query outputs, filters, and differences from `powerbi/validation/reconciliation.sql` and `reconciliation.dax`. | Desktop refresh and DAX execution outstanding. |
| Visual handoff | Review all four pages, slicers and cross-filters; save genuine screenshots and final PBIX; record unresolved differences. | Outstanding. |

## References

- `docs/data_contract.md`: frozen six-mart v1.0 column, grain and semantic contract.
- `docs/metric_dictionary.md`: formula-level business definitions and known limitations.
- `docs/data_dictionary.md`: GA4 source fields and intermediate/staging model definitions.
- `sql/98_validate_all.sql`: ordered execution batch for the event/item fixture and 25 standalone SQL checks.
- `powerbi/validation/reconciliation.sql` and `powerbi/validation/reconciliation.dax`: independent BigQuery and semantic-model comparisons.
- `powerbi/validation/README.md`: Desktop refresh and numerical comparison acceptance rules.
