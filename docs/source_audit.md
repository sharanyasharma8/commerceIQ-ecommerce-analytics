# Source data audit

## Source and scope

- **Project:** bigquery-public-data
- **Dataset:** ga4_obfuscated_sample_ecommerce
- **Table family:** events_YYYYMMDD
- **Documented window:** 2020-11-01 through 2021-01-31
- **Source grain:** one GA4 exported event row. event_params and items are repeated nested records.

Google documents this source as an obfuscated three-month sample of Google Merchandise Store GA4 export data. It warns that placeholder values including <Other>, NULL, and empty strings occur, and that internal consistency may be limited. It must not be treated as production-grade reference data.

## Dataset-specific schema evidence

Google's dataset-specific documentation confirms the public dataset name, daily event table family, three-month observation window, and examples of root fields such as event_date, event_name, event_timestamp, and user_pseudo_id. Google's GA4 export query examples show event_params values including ga_session_id and repeated items fields such as item_id, item_name, quantity, and item_revenue_in_usd.

Important event-order limitation: Google's GA4 basic-query documentation explicitly notes that batch_page_id, batch_ordering_id, and batch_event_index are not in this sample schema. Therefore the implementation cannot recover a total device-side event order from those batch fields. It uses event_timestamp for first-stage order diagnostics only; equal timestamps are explicitly ambiguous.

The source metadata queries in sql/00_profiling/00_schema_inventory.sql and sql/90_tests/19_required_source_field_schema.sql inspect current live field paths and table coverage. The staging pipeline references the fields in the profiling inventory, including:
- event_date, event_name, event_timestamp, user_pseudo_id, user_id
- event_params.key and typed values used for ga_session_id, ga_session_number, engagement_time_msec, page_location, page_title, page_referrer, and currency
- ecommerce.transaction_id, total_item_quantity, purchase_revenue_in_usd, purchase_revenue, refund_value_in_usd, and refund_value
- items.item_id, item_name, item_brand, item_category, item_variant, price, price_in_usd, quantity, and item_revenue_in_usd
- device.category, device.operating_system, device.web_info.browser
- traffic_source.source, traffic_source.medium, traffic_source.name

Published GA4 schema documentation is broader than a dataset-specific schema. The live INFORMATION_SCHEMA inventory is the authoritative check for this sample; no field is assumed to be populated just because it is documented generically.

## Findings not measured in this workspace

No authenticated BigQuery execution was available during this audit. The BigQuery integration is disabled by the account administrator. For that reason, this document does not assert actual event names/counts, parameter value coverage, item-field coverage, user/session/transaction coverage, device/acquisition coverage, revenue completeness, duplicates, missingness, or query results.

| Audit topic | Query / implementation | Status |
|---|---|---|
| Required root/nested field paths and day-table coverage | sql/00_profiling/00_schema_inventory.sql and sql/90_tests/19_required_source_field_schema.sql | Query committed; not executed |
| Event names, counts, active dates and actual date bounds | sql/00_profiling/01_event_inventory.sql | Query committed; not executed |
| User, session, transaction, device, acquisition and revenue field coverage | sql/00_profiling/02_identifier_coverage.sql | Query committed; not executed |
| Parameter keys, typed parameter values and item field coverage | sql/00_profiling/03_nested_parameter_item_coverage.sql | Query committed; not executed |
| Exact duplicate source records | sql/00_profiling/04_source_duplicate_rows.sql | Query committed; not executed |
| Transaction ID coverage | sql/90_tests/14_transaction_identifier_coverage.sql | Query committed; not executed |
| Session key coverage | sql/90_tests/11_session_key_coverage.sql | Query committed; not executed |
| Purchase revenue and item/event financial comparison | sql/90_tests/04_purchase_revenue_reconciliation.sql and sql/90_tests/18_item_vs_order_revenue_diagnostic.sql | Queries committed; not executed |

## Identity and model decisions

1. **Event identity.** The source query examples do not expose a universal event primary key. Staging creates a full-row content fingerprint and duplicate occurrence ordinal. event_id is a generated analytical surrogate, not a source-provided identifier. Exact duplicate rows are retained in event counts and reported separately.
2. **Session identity.** A session is the pair user_pseudo_id + ga_session_id extracted from event_params. Either missing component prevents an identified session; no session is synthesized. The session_key field is JSON encoding of the pair; the pair columns remain the authoritative key.
3. **Customer identity.** Customer analytics use user_id where non-empty, otherwise user_pseudo_id. The key type is prefixed to prevent collisions. This does not stitch a person's anonymous and authenticated activity across devices.
4. **Transaction identity.** A transaction requires a non-empty ecommerce.transaction_id on a purchase event. Repeated purchase events sharing an ID are flagged. The earliest received event is the canonical record, with event_id used only as a deterministic tie-break when timestamps match.
5. **Revenue.** Canonical event-level purchase revenue feeds transaction and daily revenue. Item-level item_revenue_in_usd feeds product revenue only. Event-level revenue is never aggregated after item unnesting. Gross purchase revenue is not net of refunds; refund values remain staged for quality review.
6. **Product attributes.** Product IDs are trimmed. The product dimension chooses the latest non-null item name, brand, and primary category with a deterministic tie-break. Catalog conflicts are reported by a separate query.
7. **Acquisition.** traffic_source describes first-user acquisition dimensions in this implementation, not session-attributed campaign/source.

## References

- Google for Developers, BigQuery sample dataset for Google Analytics ecommerce web implementation: https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset
- Google for Developers, Basic queries for Google Analytics event data export: https://developers.google.com/analytics/bigquery/basic-queries
- Google Analytics Help, BigQuery Export schema: https://support.google.com/analytics/answer/7029846
