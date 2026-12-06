# Source data audit

## Source and scope

The implementation targets the public GA4 export table family:

- Project: `bigquery-public-data`
- Dataset: `ga4_obfuscated_sample_ecommerce`
- Table pattern: `events_*`
- Documented observation window: **2020-11-01 through 2021-01-31**
- Source grain: one exported GA4 event record per row. Repeated `event_params` and `items` collections must not be flattened into the event-grain table.

The dataset is an obfuscated sample of a web e-commerce implementation. Google warns that placeholder values such as `<Other>`, NULL, and empty strings occur and that internal consistency is limited. The sample must not be treated as a production benchmark.

## What is verified from published dataset evidence

Google's dataset-specific documentation confirms the public dataset, its daily `events_YYYYMMDD` table family, the date window, and the availability of event-level row counts, distinct `user_pseudo_id` counts, and distinct `event_date` counts through the published sample query.

Dataset-specific query examples also demonstrate the use of:
- Root event fields `event_date`, `event_name`, `event_timestamp`, and `user_pseudo_id`.
- Repeated `event_params`, with the `ga_session_id` parameter stored in a typed value field.
- Repeated `items`, including `item_id`, `item_name`, `quantity`, and `item_revenue_in_usd`.
- Ecommerce transaction and purchase revenue fields, including `ecommerce.transaction_id` and `ecommerce.purchase_revenue_in_usd`.

These published examples show those fields in queries against this dataset. They are not a substitute for inspecting current table metadata. The profiling SQL reads the live table's nested field paths using BigQuery `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`, and measures values directly from the source rows.

## Runtime findings: intentionally not fabricated

No BigQuery execution session or authenticated query connection was available while this implementation was prepared. Therefore this document does **not** claim measured event counts, parameter coverage percentages, user/session/transaction coverage, missingness, duplicate counts, or observed purchase revenue. Those values must be populated from the supplied profiling SQL after it is run against the public tables.

| Audit item | Evidence / implementation | Current result |
|---|---|---|
| Event names and counts | `sql/00_profiling/01_event_inventory.sql` | Pending BigQuery execution |
| Root and nested schema paths | `sql/00_profiling/00_schema_inventory.sql` | Pending BigQuery execution |
| Event parameter key availability | `sql/00_profiling/03_nested_parameter_item_coverage.sql` | Pending BigQuery execution |
| Product/item field availability | Schema inventory and item coverage query | Pending BigQuery execution |
| Session identifier coverage | `ga_session_id` extracted from `event_params`; paired with `user_pseudo_id` | Pending BigQuery execution |
| User identifier coverage | `user_pseudo_id` and `user_id` profiled separately | Pending BigQuery execution |
| Transaction identifier coverage | `ecommerce.transaction_id` on purchase events | Pending BigQuery execution |
| Device and acquisition coverage | `device` and `traffic_source` field-by-field coverage query | Pending BigQuery execution |
| Purchase revenue availability | USD and local-currency ecommerce fields profiled separately | Pending BigQuery execution |
| Missing / duplicate / inconsistent records | Profiling SQL and `sql/90_tests/` | Pending BigQuery execution |
| Date coverage | `event_date` and wildcard table suffix profiling | Published window above; runtime table coverage pending |

## Identifiers and modelling decisions

1. **Event identity.** The source examples do not expose a universal event primary key. Staging creates a deterministic content fingerprint and duplicate occurrence ordinal. The generated `event_id` is an analytical surrogate, not a source-provided identifier. Exact duplicate rows are indistinguishable; the occurrence ordinal preserves their multiplicity within a rebuild.
2. **Session identity.** A session is keyed by the pair `(user_pseudo_id, ga_session_id)`. Neither value alone is sufficient. Rows missing either component remain in event staging but cannot form an identified session.
3. **Customer identity.** Customer marts use `user_id` when non-empty and otherwise `user_pseudo_id`. The selected key type is retained and the customer ID is prefixed by type. This fallback does not guarantee cross-device identity stitching and can split a person when a stable `user_id` first appears after earlier anonymous events.
4. **Transaction identity.** A transaction is counted only when a non-empty transaction identifier is present on a purchase event. Repeated purchase events sharing an ID are flagged; one canonical (earliest) purchase event is retained for transaction-level financial aggregation to avoid multiplying order revenue.
5. **Revenue.** Event-level purchase revenue is used for transaction and daily revenue. Item-level revenue is used only for product performance. Event-level revenue is never summed after joining to flattened item rows. USD and local currency remain separate.
6. **Acquisition.** This implementation uses the `traffic_source` record, labelled first-user acquisition. It does not describe this as session-attributed source/medium/campaign.

## Required execution before treating the audit as complete

Run the profiling scripts in numeric order from a BigQuery project that can query the public dataset. Save the result sets and update the runtime status table above. Rerun the validation scripts after building the staging models. Do not replace pending results with estimates. Review bytes-processed estimates before full scans.

## References

- Google for Developers, *BigQuery sample dataset for Google Analytics ecommerce web implementation*: https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset
- Google Analytics Help, *BigQuery Export schema*: https://support.google.com/analytics/answer/7029846
- Google for Developers, *Basic queries for Google Analytics event data export*: https://developers.google.com/analytics/bigquery/basic-queries
