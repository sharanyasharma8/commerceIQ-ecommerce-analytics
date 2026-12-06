# Analytical data contract

**Status:** Initial contract — published before the transformation models.  
**Contract version:** 1.0  
**Warehouse dialect:** BigQuery Standard SQL  
**Dataset names:** `commerceiq_staging`, `commerceiq_intermediate`, `commerceiq_marts` in the consumer's GCP project.

The six tables below are the shared interface for downstream analysis. Consumers should read these marts rather than parse raw GA4 nested records. Date columns are derived from the source `event_date` field and retain the GA4 property's event-date calendar; they are not converted to UTC. Event timestamp columns are timestamps derived from the GA4 microsecond timestamp. Currency-suffixed fields are USD unless explicitly marked otherwise. Null dimension values are retained as null.

## Global semantics

- **Event:** one source row in `events_*`. The staging `event_id` is a generated surrogate and is not a GA4 source identifier.
- **Session:** one distinct pair `(user_pseudo_id, ga_session_id)`; a record missing either member is not an identified session.
- **User/customer:** `user_id` when non-empty, otherwise `user_pseudo_id`. `customer_id` is prefixed with `user_id:` or `user_pseudo_id:` to prevent cross-type key collisions. This fallback is not cross-device identity stitching.
- **Transaction:** one non-empty `ecommerce.transaction_id` on a purchase event. Duplicate transaction IDs are diagnosed; a canonical earliest purchase event is retained for financial aggregation.
- **Product view:** an item row on a `view_item` event is distinct from a `view_item` event or a session containing such an event.
- **Add-to-cart:** item rows on `add_to_cart` events for product-level counts; sessions containing at least one `add_to_cart` event for funnel session metrics.
- **Revenue:** event-level `ecommerce.purchase_revenue_in_usd` for orders and daily KPIs; item-level `items.item_revenue_in_usd` for product KPIs. Never add event-level revenue after joining to flattened `items`.
- **Rates:** numerator divided by denominator with `SAFE_DIVIDE`; no qualifying denominator yields NULL, not zero.
- **Financial values:** stored as BigQuery `NUMERIC` after safe conversion. Missing source values remain NULL.

## 1. `mart_daily_kpis`

**Grain / key:** one row per `event_date` (DATE). Primary logical key: `event_date`.

| Column | BigQuery type | Definition |
|---|---|---|
| `event_date` | DATE | GA4 source event date, unaltered from the source calendar. |
| `event_count` | INT64 | Count of staged source event rows on the date. |
| `active_users` | INT64 | Distinct non-null `user_pseudo_id` with at least one event that date. |
| `sessions` | INT64 | Distinct identified sessions with at least one event, assigned to the first observed event date. |
| `product_view_events` | INT64 | Count of `view_item` event rows. |
| `product_view_sessions` | INT64 | Identified sessions containing one or more `view_item` events. |
| `add_to_cart_events` | INT64 | Count of `add_to_cart` event rows. |
| `add_to_cart_sessions` | INT64 | Identified sessions containing one or more `add_to_cart` events. |
| `checkout_events` | INT64 | Count of `begin_checkout` event rows. |
| `checkout_sessions` | INT64 | Identified sessions containing one or more `begin_checkout` events. |
| `purchase_events` | INT64 | Count of purchase event rows, including events without a usable transaction ID. |
| `distinct_transactions` | INT64 | Count of canonical non-null transaction IDs attributed to purchase date. |
| `purchasers` | INT64 | Distinct identified customer keys with a canonical transaction on the date. |
| `gross_revenue_usd` | NUMERIC | Sum of canonical transaction USD revenue; NULL if all included revenue values are NULL. |
| `average_order_value_usd` | NUMERIC | Gross USD revenue divided by transactions having non-null USD revenue. |
| `purchase_conversion_rate` | NUMERIC | Identified purchase sessions divided by identified sessions assigned to that date. |

**Inclusions/exclusions:** all staged events contribute to event counts; users require non-null pseudonymous ID; sessions require both session-key components; purchase events without transaction IDs are retained in purchase-event count but excluded from transaction count and revenue. AOV denominator is transactions with non-null revenue.

## 2. `mart_funnel_performance`

**Grain / key:** one row per `event_date, device_category, operating_system, browser`. Dimension nulls are retained.

| Column | BigQuery type | Definition |
|---|---|---|
| `event_date` | DATE | First observed source event date for the session. |
| `device_category` | STRING | GA4 device category captured for the session. |
| `operating_system` | STRING | GA4 device operating system. |
| `browser` | STRING | GA4 browser. |
| `sessions` | INT64 | Identified sessions in the segment. |
| `product_view_sessions` | INT64 | Sessions with at least one `view_item`. |
| `add_to_cart_sessions` | INT64 | Sessions with at least one `add_to_cart`. |
| `checkout_sessions` | INT64 | Sessions with at least one `begin_checkout`. |
| `purchase_sessions` | INT64 | Sessions with at least one purchase event. |
| `view_to_cart_rate` | NUMERIC | Add-to-cart sessions / product-view sessions. |
| `cart_to_checkout_rate` | NUMERIC | Checkout sessions / add-to-cart sessions. |
| `checkout_to_purchase_rate` | NUMERIC | Purchase sessions / checkout sessions. |
| `session_purchase_conversion_rate` | NUMERIC | Purchase sessions / sessions. |

**Inclusions/exclusions:** session-based, not event-based. A session may qualify for multiple stages; these are stage reach rates, not mutually exclusive counts. Missing session IDs are excluded.

## 3. `mart_product_performance`

**Grain / key:** one row per non-null `product_id`.

| Column | BigQuery type | Definition |
|---|---|---|
| `product_id` | STRING | GA4 item identifier. |
| `product_name` | STRING | Best available non-empty item name from observed item records. |
| `brand` | STRING | Best available item brand. |
| `category` | STRING | Best available primary item category. |
| `product_view_item_rows` | INT64 | Number of item rows on `view_item` events. |
| `add_to_cart_item_rows` | INT64 | Number of item rows on `add_to_cart` events. |
| `purchase_item_rows` | INT64 | Number of item rows attached to canonical transaction purchase events. |
| `units_sold` | INT64 | Sum of non-null item quantities on canonical transaction purchase events; zero when no non-null quantity is available. |
| `item_revenue_usd` | NUMERIC | Sum of non-null source item revenue in USD; not inferred from event revenue. |
| `product_view_users` | INT64 | Distinct non-null pseudonymous users with a product view. |
| `buyer_users` | INT64 | Distinct non-null pseudonymous users with a purchased product item. |

**Inclusions/exclusions:** item-level actions only; rows missing product ID are excluded from this mart and counted by DQ checks. Product revenue remains NULL when no item-revenue value is available. Null quantities do not contribute to units sold; a product with no non-null purchase quantities exposes zero units, while null quantity rows remain visible in DQ checks.

## 4. `mart_customer_cohorts`

**Grain / key:** one row per `cohort_month, activity_month` where at least one cohort customer purchased in that activity month.

| Column | BigQuery type | Definition |
|---|---|---|
| `cohort_month` | DATE | First-purchase calendar month, normalized to month start. |
| `activity_month` | DATE | Calendar month containing a customer's canonical purchase. |
| `months_since_first_purchase` | INT64 | Month difference from cohort month; must be non-negative. |
| `cohort_customers` | INT64 | Number of identified customers in the cohort. |
| `retained_customers` | INT64 | Distinct cohort customers with at least one purchase in the activity month. |
| `retention_rate` | NUMERIC | Retained customers / cohort customers. |

**Inclusions/exclusions:** customers need a valid customer key and canonical transaction. This is purchase retention, not active-user retention. A customer with no later purchase contributes no row for that later month.

## 5. `mart_customer_rfm`

**Grain / key:** one row per identified customer key.

| Column | BigQuery type | Definition |
|---|---|---|
| `customer_id` | STRING | Selected customer identifier prefixed with its source type. |
| `customer_key_type` | STRING | `user_id` or `user_pseudo_id`, identifying the selected key source. |
| `snapshot_date` | DATE | Maximum observed source event date in the export window. |
| `first_purchase_date` | DATE | First canonical transaction date. |
| `last_purchase_date` | DATE | Last canonical transaction date. |
| `recency_days` | INT64 | Snapshot date minus last purchase date in days. |
| `frequency_transactions` | INT64 | Count of canonical transactions. |
| `monetary_value_usd` | NUMERIC | Sum of non-null canonical transaction revenue in USD. |
| `average_order_value_usd` | NUMERIC | Monetary value / number of transactions with non-null USD revenue. |

**Inclusions/exclusions:** customers require an identifier and at least one transaction. Monetary value is NULL when all transaction USD revenue values are NULL. RFM values are descriptive of this sample window, not a forward-looking customer value estimate.

## 6. `mart_device_performance`

**Grain / key:** one row per `device_category, operating_system, browser`. Null dimensions are retained.

| Column | BigQuery type | Definition |
|---|---|---|
| `device_category` | STRING | GA4 device category. |
| `operating_system` | STRING | GA4 operating system. |
| `browser` | STRING | GA4 browser. |
| `sessions` | INT64 | Count of identified sessions. |
| `active_users` | INT64 | Distinct pseudonymous users in those sessions. |
| `purchase_sessions` | INT64 | Sessions containing at least one purchase event. |
| `transactions` | INT64 | Canonical transaction count attributed through the session key. |
| `purchasers` | INT64 | Distinct identified customers with a canonical transaction attributed through the session key. |
| `gross_revenue_usd` | NUMERIC | Sum of canonical transaction USD revenue attributed through the session key. |
| `average_order_value_usd` | NUMERIC | Gross USD revenue / transactions having non-null USD revenue. |
| `purchase_conversion_rate` | NUMERIC | Purchase sessions / sessions. |

**Inclusions/exclusions:** device attributes are taken from the first observed event for the session. Purchases without a complete session key remain eligible for daily/customer metrics where otherwise identified, but are not attributed to a device segment.

## Change control

Downstream work should treat this schema as version 1.0. A change to a column name, type, semantic definition, null rule, or row grain requires a documented contract version update and a heads-up to downstream consumers before the SQL change is merged. Additive columns are also announced because consumer SELECT lists and semantic models may use explicit schemas.
