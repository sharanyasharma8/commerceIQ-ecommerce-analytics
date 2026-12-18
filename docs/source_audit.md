# Source data audit

## Source and observation window

| Property | Value |
|---|---|
| Google Cloud project | `bigquery-public-data` |
| Dataset | `ga4_obfuscated_sample_ecommerce` |
| Table family | `events_YYYYMMDD` |
| Observation window | 1 November 2020 to 31 January 2021 |
| Source grain | One exported GA4 event row |
| Nested collections | `event_params`, `items`, `user_properties` and other repeated records |

The dataset is a public, obfuscated sample of Google Merchandise Store GA4 export data. The publisher notes that placeholder values, NULLs, empty strings and limited internal consistency may occur. The sample is suitable for demonstrating analytical engineering and reporting methods, but it is not a production benchmark.

## Schema evidence

The source references are supported by Google's sample-dataset documentation and GA4 export documentation. The source profiling queries inspect the live BigQuery metadata and values rather than assuming every documented field exists or is populated.

The pipeline references these field groups:

| Field group | Fields used |
|---|---|
| Event | `event_date`, `event_name`, `event_timestamp` |
| Identity | `user_pseudo_id`, `user_id` |
| Event parameters | `ga_session_id`, `ga_session_number`, `engagement_time_msec`, `page_location`, `page_title`, `page_referrer`, `currency` |
| Ecommerce | `transaction_id`, `total_item_quantity`, `purchase_revenue_in_usd`, `purchase_revenue`, `refund_value_in_usd`, `refund_value` |
| Items | `item_id`, `item_name`, `item_brand`, `item_category`, `item_variant`, `price`, `price_in_usd`, `quantity`, `item_revenue_in_usd` |
| Device | `category`, `operating_system`, `web_info.browser` |
| First-user acquisition | `traffic_source.source`, `traffic_source.medium`, `traffic_source.name` |

The live source schema inventory is produced by `sql/00_profiling/00_schema_inventory.sql`. Required source-field coverage is checked by `sql/90_tests/19_required_source_field_schema.sql`. Value coverage for event, identifier, parameter and item fields is reported by the other profiling queries.

## Execution evidence and current status

The warehouse build was executed in BigQuery Sandbox in project `commerceiq-ecommerce-analytics` on 6 December 2026. The build completed with 16 successful statements: three dataset declarations and 13 table builds. This confirms that the staging, intermediate and six mart tables were materialised.

Source profiling is a separate operation from building the tables. The following live measurements must be captured from `sql/97_profile_all.sql` before the source audit can be considered complete:

| Audit topic | Query | Evidence status |
|---|---|---|
| Nested source schema and daily table coverage | `00_schema_inventory.sql` | Pending execution and review |
| Event names, row counts and actual date bounds | `01_event_inventory.sql` | Pending execution and review |
| User, session, transaction, device, acquisition and revenue coverage | `02_identifier_coverage.sql` | Pending execution and review |
| Parameter values and item-field coverage | `03_nested_parameter_item_coverage.sql` | Pending execution and review |
| Exact duplicate source records | `04_source_duplicate_rows.sql` | Pending execution and review |

The current strengthened validation batch must also be run and its returned result sets reviewed. The successful completion of an earlier version of the batch is not evidence that later test changes passed. No event counts, coverage rates, revenue amounts, duplicate counts or data-quality outcomes are stated until the corresponding query output has been recorded.

## Identity and modelling decisions

1. Event identity. The sample does not expose a universal source event primary key. Staging creates a full-row fingerprint and duplicate occurrence ordinal. The generated `event_id` is an analytical surrogate, not a GA4 identifier. Exact duplicate rows remain in event counts and are diagnosed separately.
2. Session identity. A session is the pair `(user_pseudo_id, ga_session_id)`. Both fields are required. The JSON `session_key` is a convenient representation; the pair remains authoritative.
3. Customer identity. Customer metrics use non-empty `user_id` when available and otherwise use `user_pseudo_id`. The type-prefixed key prevents collisions but does not stitch anonymous and authenticated activity across devices.
4. Transaction identity. A transaction requires a non-empty `ecommerce.transaction_id` on a purchase event. Repeated purchase events sharing an ID are flagged, and the earliest received event is selected as the canonical financial record. Timestamp ties are broken deterministically for repeatable processing, not as proof of device-side order.
5. Revenue. Canonical event-level purchase revenue feeds transaction and daily revenue. Item-level revenue feeds product revenue only. Event revenue is never summed after item unnesting. Purchase revenue is gross of refunds; refund values are retained for profiling and validation but are not netted.
6. Product attributes. Product IDs are trimmed. The product dimension selects the latest non-null item name, brand and primary category with deterministic tie-breaking. Conflicting values are reported separately.
7. Acquisition. `traffic_source` fields describe first-user acquisition attributes. They are not session-attributed source, medium or campaign values.

## Event ordering limitation

The sample schema does not include GA4 batch ordering fields `batch_page_id`, `batch_ordering_id` and `batch_event_index`. Event timestamps support broad ordering diagnostics, but equal timestamps are ambiguous. The funnel marts therefore report session-stage reach and do not claim exact sequential transitions.

## References

- Google for Developers: BigQuery sample dataset for Google Analytics ecommerce (Link: Link: https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)
- Google Analytics Help: BigQuery Export schema (Link: Link: https://support.google.com/analytics/answer/7029846)
- Google for Developers: Basic queries for Google Analytics event data export (Link: Link: https://developers.google.com/analytics/bigquery/basic-queries)
