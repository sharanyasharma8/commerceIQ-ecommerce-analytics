# Analytical data contract

**Status:** Frozen v1.0 consumer contract for the six original analytical marts  
**Contract version:** 1.0  
**Warehouse dialect:** BigQuery Standard SQL  
**Target datasets:** commerceiq_staging, commerceiq_intermediate, and commerceiq_marts in the consumer's GCP project.

Downstream consumers of the original model should read these six mart tables rather than parse the nested GA4 source export. The exact column names, BigQuery data types, grains, and definitions below remain the frozen v1.0 interface. The additive v1.1 funnel-segmentation extension is documented separately below. Do not rename, repurpose, or silently change a field. Date columns preserve GA4's source event_date calendar (the Analytics property's registered timezone), not UTC. Timestamp columns are UTC timestamps converted from GA4's integer microsecond timestamp. Currency-suffixed fields are USD unless marked local. Null dimension values remain NULL.

## Global identity, grain, and financial rules

- **Event:** one row in the source events_YYYYMMDD export. event_id is a deterministic analytical surrogate generated from a row fingerprint and duplicate occurrence ordinal; it is not a GA4 event identifier.
- **Event-item:** one position in an event's repeated items array. The key is (event_id, item_offset).
- **Session:** one pair (user_pseudo_id, ga_session_id). Both components are mandatory; no session is invented when either is missing. The JSON session_key is a convenience representation; the pair columns remain the authoritative key.
- **User:** distinct non-empty user_pseudo_id for activity metrics.
- **Customer:** non-empty user_id where available, otherwise non-empty user_pseudo_id. customer_id is prefixed with user_id: or user_pseudo_id: and customer_key_type is retained. This fallback is not cross-device identity stitching. A person may have separate anonymous and authenticated keys.
- **Transaction:** one non-empty ecommerce.transaction_id observed on a purchase event. Multiple purchase events with the same ID are diagnosed; the earliest received event is selected as the canonical financial record. Duplicate transaction identifiers remain a data-quality warning because they may represent reused IDs, not duplicate delivery.
- **Revenue:** gross purchase revenue is the canonical transaction-level ecommerce.purchase_revenue_in_usd. Item revenue is items.item_revenue_in_usd and is used only for product performance. Never sum event-level revenue after joining or unnesting items.
- **Refunds:** refund-value fields are retained in staging and validated, but refunds are not deducted from gross purchase revenue and are not represented as a net-revenue mart KPI. Do not label gross purchase revenue as net revenue.
- **Rates:** count ratios are NUMERIC and calculated with SAFE_DIVIDE; undefined denominators produce NULL, not zero.
- **Missing values:** missing source identifiers or financial values remain NULL and are excluded only from the corresponding identified-grain metric. They are never synthesized as users, sessions, products, transactions, or zero revenue.

## 1. mart_daily_kpis

**Grain / logical key:** one row per GA4 source event_date (DATE). Event metrics are assigned by event date. Session metrics are assigned by the session's first observed event date. Transactions and revenue are assigned by canonical purchase date; these bases intentionally differ for sessions spanning date boundaries.

| Column | BigQuery type | Definition |
|---|---|---|
| event_date | DATE | GA4 source event date in the property's registered timezone. |
| event_count | INT64 | Count of staged source event rows, including exact duplicate source rows. |
| active_users | INT64 | Distinct non-null user_pseudo_id with an event on the date. |
| sessions | INT64 | Identified sessions assigned to their first observed event date. |
| product_view_events | INT64 | Count of source view_item event rows, independent of item count. |
| product_view_sessions | INT64 | Identified sessions containing at least one view_item event. |
| add_to_cart_events | INT64 | Count of source add_to_cart event rows. |
| add_to_cart_sessions | INT64 | Identified sessions containing at least one add_to_cart event. |
| checkout_events | INT64 | Count of source begin_checkout event rows. |
| checkout_sessions | INT64 | Identified sessions containing at least one begin_checkout event. |
| purchase_events | INT64 | Count of source purchase event rows, including rows without a usable transaction ID. |
| distinct_transactions | INT64 | Count of canonical non-empty transaction IDs attributed to purchase date. |
| purchasers | INT64 | Distinct identified customer keys with a canonical transaction on the date. |
| gross_revenue_usd | NUMERIC | Sum of canonical transaction-level USD purchase revenue; refunds are not deducted. NULL if all included transaction revenues are NULL. |
| average_order_value_usd | NUMERIC | Gross USD revenue / canonical transactions with non-null USD revenue. |
| purchase_conversion_rate | NUMERIC | Identified purchase sessions / identified sessions, both assigned to session first-observed date. A purchase event counts even if transaction ID is missing. |

**Inclusions/exclusions:** users require non-null pseudonymous ID; sessions require both session key components; transaction revenue requires non-empty transaction ID; AOV denominator excludes null-revenue transactions. A date with no matched session has zero session count and NULL conversion rate. A date with no transaction join has zero transactions/purchasers and NULL revenue/AOV.

## 2. mart_funnel_performance

**Grain / logical key:** one row per event_date, device_category, operating_system, browser. Device dimensions come from the session's deterministic first-event attribute record; NULL dimensions are retained.

| Column | BigQuery type | Definition |
|---|---|---|
| event_date | DATE | First observed source event date for the session. |
| device_category | STRING | GA4 device category. |
| operating_system | STRING | GA4 operating system. |
| browser | STRING | GA4 browser. |
| sessions | INT64 | Count of identified sessions in the segment. |
| product_view_sessions | INT64 | Sessions containing one or more view_item events. |
| add_to_cart_sessions | INT64 | Sessions containing one or more add_to_cart events. |
| checkout_sessions | INT64 | Sessions containing one or more begin_checkout events. |
| purchase_sessions | INT64 | Sessions containing one or more purchase events. |
| view_to_cart_rate | NUMERIC | Add-to-cart session reach / product-view session reach. |
| cart_to_checkout_rate | NUMERIC | Checkout session reach / add-to-cart session reach. |
| checkout_to_purchase_rate | NUMERIC | Purchase session reach / checkout session reach. |
| session_purchase_conversion_rate | NUMERIC | Purchase session reach / identified sessions. |

**Inclusions/exclusions:** identified sessions only. A session may appear in multiple stage counts. These ratios are stage-reach ratios, not ordered transition probabilities or sequential drop-off rates. Timestamp order diagnostics are in the SQL test suite and do not redefine these rates.

## 3. mart_product_performance

**Grain / logical key:** one row per non-null trimmed product_id, across the full sample window. This is a snapshot mart, not date-sliceable.

| Column | BigQuery type | Definition |
|---|---|---|
| product_id | STRING | Non-empty trimmed GA4 item ID. |
| product_name | STRING | Latest non-null observed item_name for the ID, with deterministic tie-break. |
| brand | STRING | Latest non-null observed item_brand. |
| category | STRING | Latest non-null primary item_category; category levels 2-5 are not part of this contract. |
| product_view_item_rows | INT64 | Number of event-item rows on view_item events. Not the number of view events. |
| add_to_cart_item_rows | INT64 | Number of event-item rows on add_to_cart events. Not the number of add-to-cart events. |
| purchase_item_rows | INT64 | Number of item rows attached to canonical purchase events. Not the number of transactions or purchase events. |
| units_sold | INT64 | Sum of non-null item quantity on canonical transaction purchase items; zero when none contribute. |
| item_revenue_usd | NUMERIC | Sum of non-null item-level USD revenue on canonical transaction items; not inferred from event revenue. |
| product_view_users | INT64 | Distinct non-null pseudonymous users with a product item row on view_item. |
| buyer_users | INT64 | Distinct non-null pseudonymous users with a canonical purchase item row for the product. |

**Inclusions/exclusions:** items missing product ID are omitted from this mart and reported by DQ. Name/brand/category conflicts are profiled; the dimension selects the latest non-null value. Product view/buyer user counts are separately distinct within product. Their ratio is not a guaranteed probability because the sets are not proven nested; this contract does not publish a product conversion KPI or a unit-price band.

## 4. mart_customer_cohorts

**Grain / logical key:** one row per cohort_month, activity_month with at least one identified customer purchase in the activity month.

| Column | BigQuery type | Definition |
|---|---|---|
| cohort_month | DATE | Month start of the customer's first canonical purchase observed within the fixed sample window. |
| activity_month | DATE | Month start of the canonical purchase activity. |
| months_since_first_purchase | INT64 | Calendar-month difference between activity and cohort month. |
| cohort_customers | INT64 | Count of identified customers whose first observed sample-window purchase is in cohort month. |
| retained_customers | INT64 | Distinct cohort customers with at least one canonical purchase in activity month. |
| retention_rate | NUMERIC | Retained customers / cohort customers. |

**Inclusions/exclusions:** purchase retention only; customer requires a key and canonical transaction. Month zero should equal 100%. The sample ends on 2021-01-31; recent cohorts are immature for later periods. A missing cohort/activity-month row means no observed purchase row for that period, not zero active users and not proof of churn.

## 5. mart_customer_rfm

**Grain / logical key:** one row per identified customer key with at least one canonical transaction in the fixed sample window.

| Column | BigQuery type | Definition |
|---|---|---|
| customer_id | STRING | Type-prefixed customer key (user_id: or user_pseudo_id:). |
| customer_key_type | STRING | Source of customer key: user_id or user_pseudo_id. |
| snapshot_date | DATE | Maximum valid event date in the sample window, shared by all rows. |
| first_purchase_date | DATE | First canonical purchase observed inside the sample window. |
| last_purchase_date | DATE | Last canonical purchase observed inside the sample window. |
| recency_days | INT64 | Calendar-day difference from snapshot date to last observed purchase date. |
| frequency_transactions | INT64 | Count of canonical non-empty transaction IDs for the customer. |
| monetary_value_usd | NUMERIC | Sum of known canonical transaction USD purchase revenue; NULL if all are missing. |
| average_order_value_usd | NUMERIC | Monetary value / customer transactions with non-null USD revenue. |

**Inclusions/exclusions:** customers with no identifier are excluded. The snapshot is the sample end date, not today's date. This mart provides raw R, F, and M values only. It does not set scoring bands, percentiles, quantiles, or customer segment labels; no arbitrary scoring thresholds are implied by the contract.

## 6. mart_device_performance

**Grain / logical key:** one row per device_category, operating_system, browser over the full sample window. NULL dimensions are retained. This is a snapshot mart, not date-sliceable.

| Column | BigQuery type | Definition |
|---|---|---|
| device_category | STRING | GA4 device category from session first-event attributes. |
| operating_system | STRING | GA4 operating system from session first-event attributes. |
| browser | STRING | GA4 browser from session first-event attributes. |
| sessions | INT64 | Count of identified sessions in the device group. |
| active_users | INT64 | Distinct pseudonymous users in the device group's sessions. |
| purchase_sessions | INT64 | Sessions containing at least one purchase event. |
| transactions | INT64 | Canonical transaction IDs attributed through a complete session key. |
| purchasers | INT64 | Distinct identified customer keys for attributed transactions. |
| gross_revenue_usd | NUMERIC | Sum of attributed canonical transaction purchase revenue in USD, before refunds. |
| average_order_value_usd | NUMERIC | Attributed gross USD revenue / attributed transactions with non-null USD revenue. |
| purchase_conversion_rate | NUMERIC | Purchase sessions / identified sessions in the same device group. |

**Inclusions/exclusions:** transaction attribution requires complete user_pseudo_id, ga_session_id. Purchases without session keys remain eligible for daily/customer measures but cannot be assigned to a device segment.


## Extension 1. mart_funnel_segment_performance (version 1.1)

**Status:** Additive extension. This table is separate from the frozen six-mart v1.0 contract and does not change its 66 columns, names, types, or grains.

**Grain / logical key:** one row per `event_date`, `product_category`, `device_category`, `first_user_source`, and `first_user_medium). The source is grouped by the session's first observed event date, matching `mart_funnel_performance`. NULL values in any dimension are retained.

| Column | BigQuery type | Definition |
|---|---|---|
| event_date | DATE | First observed source event date for the identified session. |
| product_category | STRING | Primary `items.item_category` observed on one or more funnel-stage events in the session. NULL is retained when no primary category is available for the session/category row. |
| device_category | STRING | Device category from the session's deterministic first-event attributes. NULL is retained. |
| first_user_source | STRING | GA4 `traffic_source.source`, the source that first acquired the user. This is user-level acquisition, not session attribution. |
| first_user_medium | STRING | GA4 `traffic_source.medium`, the medium that first acquired the user. This is user-level acquisition, not session attribution. |
| sessions | INT64 | Identified session-category pairs in the segment. A session may appear in multiple categories, so totals across categories are not additive. |
| product_view_sessions | INT64 | Distinct sessions in the segment with a `view_item` event associated with the primary category. |
| add_to_cart_sessions | INT64 | Distinct sessions in the segment with an `add_to_cart` event associated with the primary category. |
| checkout_sessions | INT64 | Distinct sessions in the segment with a `begin_checkout` event associated with the primary category. |
| purchase_sessions | INT64 | Distinct sessions in the segment with a `purchase` event associated with the primary category. |
| view_to_cart_rate | NUMERIC | Category-segment add-to-cart session reach divided by product-view session reach. |
| cart_to_checkout_rate | NUMERIC | Category-segment checkout session reach divided by add-to-cart session reach. |
| checkout_to_purchase_rate | NUMERIC | Category-segment purchase session reach divided by checkout session reach. |
| session_purchase_conversion_rate | NUMERIC | Category-segment purchase session reach divided by the number of session-category pairs. |

**Attribution and counting rules:**

- Category is the primary `items.item_category` only. The model does not silently substitute category levels 2 through 5 or infer missing categories from product names.
- The bridge model first deduplicates each event to one event/session/category combination, then builds one row per identified session and category. Repeated item rows in the same category do not multiply sessions.
- A session can have multiple category rows when its funnel events contain multiple primary categories. Summing category rows therefore does not reproduce the overall funnel totals. Reconciliation uses distinct session keys across all category rows at the date/device grain.
- Sessions without a category on their funnel events, and sessions without a funnel-stage event, retain a NULL-category row. NULL dimensions are not replaced with labels such as "Other" or "Unknown".
- `first_user_source` and `first_user_medium` are explicitly first-user fields. The historical sample's event-level and session-level acquisition candidates are profiled separately. The model does not label first-user acquisition as session attribution.
- Stage measures are session reach at the category/segment grain. A session can reach stages in different orders, or be counted in multiple categories. The rates are not exact sequential transitions or drop-off probabilities.
- The intermediate bridge includes all identified sessions, including sessions without a funnel-stage event, to support reconciliation of the all-session denominator with the general funnel mart.

## Contract change control

This is the frozen v1.0 consumer contract shared by the Python analytics package and Power BI semantic model. Any required alteration must be documented before implementation and accompanied by a versioned contract update, SQL schema test changes, and verification of both consumers. The published column names, types, and grains remain unchanged.
