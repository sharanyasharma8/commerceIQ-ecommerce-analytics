# Data dictionary

This document describes the source fields and all upstream transformation models. The six original marts remain frozen in docs/data_contract.md v1.0. The additive funnel-segment mart is documented separately as extension v1.1.

## Source dataset

**Source:** bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*  
**Observation window:** 2020-11-01 through 2021-01-31  
**Source grain:** one record per exported GA4 event. The nested event_params and items arrays are repeated records and are not part of the event primary key.

The sample dataset is documented by its publisher as an obfuscated three-month GA4 export. Placeholder strings, NULLs, empty strings, and limited internal consistency are expected limitations. The live table metadata inventory is in sql/00_profiling/00_schema_inventory.sql; the value profiling queries are in sql/00_profiling/. These queries must be executed before declaring the current source schema and field coverage fully verified.

| Source field / path | Source BigQuery type → staged model type | Use in the pipeline | Null / limitation |
|---|---|---|---|
| event_date | STRING | Parsed into event_date DATE; event-date grouping. | Invalid or absent values remain NULL after safe parsing and fail the event-date check. The source date is in the property's registered timezone. |
| event_timestamp | INT64 | Retained as microseconds and converted to TIMESTAMP. | GA4 received timestamp in microseconds UTC; equal timestamps do not establish event order. |
| event_name | STRING | Event inventory and funnel event classification. | Required to classify an event. |
| user_pseudo_id | STRING | User activity and session key. | Missing ID excludes event from identified-user/session metrics. |
| user_id | STRING | Preferred customer identifier when present. | Missing ID falls back to pseudonymous ID; no cross-device resolution is promised. |
| event_params | ARRAY<STRUCT> | Extract ga_session_id, ga_session_number, engagement_time_msec, page_location, page_title, page_referrer, currency. | Parameter key/value may be absent. Duplicate keys are diagnosed by parameter profiling; staging selects MAX of the relevant typed values. |
| items | ARRAY<STRUCT> | Flatten into event-item rows with item_offset. | Missing/empty array yields zero item rows. |
| items.item_id | STRING | Product key. | Null/blank IDs are excluded from product mart and counted by DQ. |
| items.item_name | STRING | Product descriptive name. | Nullable; dim_products selects latest non-null value. |
| items.item_brand | STRING | Product brand. | Nullable; latest non-null value chosen. |
| items.item_category | STRING | Primary product category. | Nullable and potentially inconsistent across events; conflict diagnostic added. Categories 2-5 are not included in the contract. |
| items.item_variant | STRING | Item descriptive attribute. | Nullable, retained in staging/intermediate only. |
| items.price / items.price_in_usd | FLOAT64 source → NUMERIC staged | Item price fields retained in staging/intermediate. | Nullable; not exposed in the six marts; price-band analysis is not supported by this contract. |
| items.quantity | INT64 after safe cast | Units sold in the product mart. | Null quantity is excluded from SUM; negative quantity fails DQ. |
| items.item_revenue_in_usd | FLOAT64 source → NUMERIC staged | Product-level item revenue. | Nullable; not inferred from purchase event revenue. |
| ecommerce.transaction_id | STRING | Canonical transaction identifier on purchase event. | Null/blank transaction ID does not create a transaction. |
| ecommerce.total_item_quantity | INT64 after safe cast | Event-level quantity audit field. | Not used as substitute for sum of canonical item quantities. |
| ecommerce.purchase_revenue_in_usd | FLOAT64 source → NUMERIC staged | Gross purchase revenue at event/transaction grain. | Nullable; one canonical event per transaction ID. Never aggregate after item UNNEST. |
| ecommerce.purchase_revenue | FLOAT64 source → NUMERIC staged | Gross purchase revenue in source currency. | Currency determined by source currency field. Kept separate from USD. |
| ecommerce.refund_value_in_usd | FLOAT64 source → NUMERIC staged | Refund QA only. | Not subtracted from gross purchase revenue. |
| ecommerce.refund_value | FLOAT64 source → NUMERIC staged | Refund QA only in source currency. | Not subtracted from gross purchase revenue. |
| device.category | STRING | Session/device grouping. | Nullable dimension retained as NULL. |
| device.operating_system | STRING | Session/device grouping. | Nullable dimension retained as NULL. |
| device.web_info.browser | STRING | Session/device grouping. | Nullable dimension retained as NULL. |
| traffic_source.source / medium / name | STRING | First-user acquisition descriptors in intermediate session table. | These are first-user fields, not session-attributed source/medium/campaign. The funnel-segment mart retains the first-user scope in its column names. The source profiler inventories optional collected-event and session-last-click fields without assuming that the historical sample contains them. |

**Event-order limitation:** Google's basic query documentation explicitly notes that batch_page_id, batch_ordering_id, and batch_event_index are absent from this sample schema. The pipeline therefore uses event_timestamp only for ordering diagnostics. Equal timestamps are ambiguous, and a deterministic event_id tie-break is not a claim about actual device-side sequence.

## Staging models

### commerceiq_staging.stg_events

**Grain:** one row per original source event row, including exact duplicate source rows.  
**Key:** generated event_id (STRING); event_fingerprint plus duplicate_ordinal preserve duplicate multiplicity. event_id is a rebuild-stable analytical surrogate for identical source content, not a source event ID.

| Output column | Type | Meaning / null treatment |
|---|---|---|
| event_id | STRING | SHA256 surrogate from table suffix, row JSON fingerprint, and duplicate ordinal. |
| event_fingerprint | STRING | SHA256 fingerprint of source table suffix and full source row JSON. |
| duplicate_ordinal | INT64 | Occurrence number within an exact-duplicate group. |
| source_table_suffix | STRING | Source wildcard table suffix YYYYMMDD. |
| event_date | DATE | Safely parsed source event_date; NULL for invalid source dates. |
| event_timestamp_micros | INT64 | Source event timestamp in microseconds. |
| event_timestamp | TIMESTAMP | UTC timestamp derived from event_timestamp_micros. |
| event_name | STRING | Original event name. |
| user_pseudo_id | STRING | Trimmed pseudonymous identifier; blank becomes NULL. |
| user_id | STRING | Trimmed user identifier; blank becomes NULL. |
| ga_session_id | INT64 | Maximum int_value for event parameter key ga_session_id. |
| ga_session_number | INT64 | Maximum int_value for event parameter key ga_session_number. |
| engagement_time_msec | INT64 | Maximum int_value for engagement_time_msec parameter. |
| page_location | STRING | Maximum string_value for page_location parameter. |
| page_title | STRING | Maximum string_value for page_title parameter. |
| page_referrer | STRING | Maximum string_value for page_referrer parameter. |
| currency | STRING | Maximum string_value for currency parameter. |
| transaction_id | STRING | Trimmed ecommerce transaction ID; blank becomes NULL. |
| total_item_quantity | INT64 | Safe-cast ecommerce total item quantity. |
| purchase_revenue_usd | NUMERIC | Safe-cast event-level USD purchase revenue. |
| purchase_revenue_local | NUMERIC | Safe-cast event-level purchase revenue in source currency. |
| refund_value_usd | NUMERIC | Safe-cast refund value in USD. |
| refund_value_local | NUMERIC | Safe-cast refund value in source currency. |
| device_category | STRING | Device category. |
| operating_system | STRING | Device operating system. |
| browser | STRING | Device web browser. |
| first_user_source | STRING | GA4 first-user traffic source. |
| first_user_medium | STRING | GA4 first-user traffic medium. |
| first_user_campaign | STRING | GA4 first-user traffic campaign. |
| source_items | ARRAY<STRUCT> | Original nested item array, retained at event grain. |
| item_count | INT64 | Array length; NULL if source array is NULL. |

### commerceiq_staging.stg_item_events

**Grain:** one row per item array position within a staged event.  
**Key:** (event_id, item_offset).  
**Important:** no event-level purchase revenue field is copied into this item table.

| Output column | Type | Meaning / null treatment |
|---|---|---|
| event_id | STRING | Parent staged event. |
| event_fingerprint | STRING | Parent source-row fingerprint. |
| event_date | DATE | Parent event date. |
| event_timestamp | TIMESTAMP | Parent event timestamp. |
| event_name | STRING | Parent event name. |
| user_pseudo_id | STRING | Parent pseudonymous user ID. |
| user_id | STRING | Parent user ID. |
| ga_session_id | INT64 | Parent GA4 session ID. |
| session_key | STRING | JSON encoding of the complete user/session pair; NULL if either component is missing. |
| item_offset | INT64 | Zero-based offset within source items array. |
| product_id | STRING | Trimmed item_id; blank becomes NULL. |
| item_name | STRING | Trimmed item name. |
| item_brand | STRING | Trimmed item brand. |
| item_category | STRING | Trimmed primary item category. |
| item_variant | STRING | Trimmed item variant. |
| price_local | NUMERIC | Safe-cast item price in source currency. |
| price_usd | NUMERIC | Safe-cast item price in USD. |
| quantity | INT64 | Safe-cast item quantity. |
| item_revenue_usd | NUMERIC | Safe-cast item-level revenue in USD. |

## Intermediate models

### commerceiq_intermediate.int_sessions

**Grain/key:** one row per (user_pseudo_id, ga_session_id), both non-null.  
**Purpose:** distinct identified sessions with first and last observed timestamps, event presence, funnel counts, first-stage timestamps, and deterministic first-event device/acquisition attributes.

Fields: user_pseudo_id STRING; ga_session_id INT64; session_key STRING (JSON pair); session_date DATE; first_event_timestamp TIMESTAMP; last_event_timestamp TIMESTAMP; event_count INT64; view_item_event_count INT64; add_to_cart_event_count INT64; begin_checkout_event_count INT64; purchase_event_count INT64; first_view_item_timestamp TIMESTAMP; first_add_to_cart_timestamp TIMESTAMP; first_begin_checkout_timestamp TIMESTAMP; first_purchase_timestamp TIMESTAMP; has_view_item BOOL; has_add_to_cart BOOL; has_begin_checkout BOOL; has_purchase BOOL; device_category STRING; operating_system STRING; browser STRING; first_user_source STRING; first_user_medium STRING; first_user_campaign STRING.

Null rules: missing user/session pair is excluded from this table. First-stage timestamp is NULL when the session has no such event. Device/acquisition attributes may be NULL. Event timestamp ties are not treated as exact order.


### commerceiq_intermediate.int_session_funnel_segments

**Grain/key:** one row per identified `(user_pseudo_id, ga_session_id, product_category)`. The category can be NULL.  
**Purpose:** map each identified session to the primary item categories associated with its `view_item`, `add_to_cart`, `begin_checkout`, and `purchase` events. All identified sessions remain represented, including sessions without a funnel-stage event.

Fields: event_date DATE (session first-observed event date); user_pseudo_id STRING; ga_session_id INT64; session_key STRING; product_category STRING; device_category STRING; first_user_source STRING; first_user_medium STRING; has_view_item BOOL; has_add_to_cart BOOL; has_begin_checkout BOOL; has_purchase BOOL.

Null rules: incomplete session keys are excluded. Product category, device category, and first-user source/medium remain NULL when not present. Event/session/category combinations are deduplicated before stage flags are aggregated, so multiple items in one category do not multiply session reach.

### commerceiq_intermediate.int_transactions

**Grain/key:** one row per non-empty transaction_id on a purchase event.  
**Purpose:** canonical transaction with the earliest received purchase event selected per ID.

Fields: transaction_id STRING; canonical_purchase_event_id STRING; purchase_event_count INT64; duplicate_transaction_id BOOL; purchase_date DATE; purchase_timestamp TIMESTAMP; user_pseudo_id STRING; user_id STRING; customer_id STRING; customer_key_type STRING; ga_session_id INT64; session_key STRING; currency STRING; transaction_revenue_usd NUMERIC; transaction_revenue_local NUMERIC; device_category STRING; operating_system STRING; browser STRING; first_user_source STRING; first_user_medium STRING; first_user_campaign STRING.

Null rules: customer_id/type are NULL if both user IDs are missing. Session key is NULL if either session component is missing. Revenue and dimensions remain NULL when source values are absent. Duplicate transaction IDs are flagged by purchase_event_count > 1.

### commerceiq_intermediate.int_transaction_items

**Grain/key:** one item position for one canonical transaction: transaction_id, event_id, item_offset.  
**Purpose:** item-level dimensions, quantity, price, and item revenue for canonical purchase items.

Fields: transaction_id STRING; purchase_date DATE; event_id STRING; item_offset INT64; product_id STRING; item_name STRING; item_brand STRING; item_category STRING; item_variant STRING; quantity INT64; price_local NUMERIC; price_usd NUMERIC; item_revenue_usd NUMERIC; user_pseudo_id STRING; customer_id STRING; customer_key_type STRING.

Null rules: item attributes and financial fields remain NULL if source is incomplete. Rows are joined to the canonical purchase event; missing product ID rows do not contribute to product marts.

### commerceiq_intermediate.int_customer_purchases

**Grain/key:** one row per type-prefixed customer_id and customer_key_type with at least one canonical transaction.

Fields: customer_id STRING; customer_key_type STRING; frequency_transactions INT64; first_purchase_date DATE; last_purchase_date DATE; monetary_value_usd NUMERIC; transactions_with_usd_revenue INT64; average_order_value_usd NUMERIC.

Null rules: customer IDs missing from a transaction are excluded. Monetary value remains NULL if all transaction revenue values are NULL. first_purchase_date is the first transaction observed inside the sample window, not lifetime-first.

### commerceiq_intermediate.dim_products

**Grain/key:** one row per non-empty product_id STRING.

Fields: product_id STRING; product_name STRING; brand STRING; category STRING; first_seen_date DATE; last_seen_date DATE; observed_item_rows INT64.

Null rules: descriptive attributes are latest non-null observed item values, with deterministic event timestamp/event ID/offset tie-break. Missing identifiers are excluded. Multiple observed names, brands, or primary categories are reported by the product catalog consistency check.

## Analytical marts

The six original downstream marts and their exact columns, types, grains, null rules, and metrics are specified in docs/data_contract.md v1.0. The additive mart_funnel_segment_performance schema and semantics are specified separately as extension v1.1. The six-mart v1.0 contract remains the source of truth for the existing Python and Power BI consumers.
