-- CommerceIQ one-run BigQuery build
-- Project: commerceiq-ecommerce-analytics
-- Source: bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*
-- Source window: 2020-11-01 through 2021-01-31
-- Usage: Run this complete script in BigQuery Studio using GoogleSQL.
-- This creates/replaces the staging and intermediate tables, six frozen v1.0 marts, and the additive v1.1 funnel-segment mart.
-- It is safe to rerun. Sandbox storage/processing limits still apply.
-- The source modular SQL files remain the maintainable model definitions.

CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_raw`
OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_staging`
OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_intermediate`
OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_marts`
OPTIONS(location = 'US');

-- Default raw-source view. A GCS landing run replaces this view with the
-- Parquet-backed external table while preserving the downstream model contract.
CREATE VIEW IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_raw.ga4_events_source` AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record;


-- -----------------------------------------------------------------------------
-- sql/10_staging/stg_events.sql
-- Grain: one row per source GA4 event row, including exact duplicates.
-- event_id is a deterministic analytical surrogate, not a GA4 source primary key.
-- The source view defaults to the public wildcard table and can be switched to the
-- GCS-backed Parquet external table by scripts/land_ga4_source_to_gcs.py.
-- Partitioning supports event-date pruning; clustering supports common event/session filters.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
PARTITION BY event_date
CLUSTER BY event_name, user_pseudo_id, ga_session_id
OPTIONS(description = 'One row per source GA4 event; raw items retained as an array and event revenue retained at event grain.') AS
WITH source_rows AS (
  SELECT source_table_suffix, source_record
  FROM `commerceiq-ecommerce-analytics.commerceiq_raw.ga4_events_source`
  WHERE source_table_suffix BETWEEN '20201101' AND '20210131'
),
serialized AS (
  SELECT
    source_table_suffix,
    source_record,
    TO_JSON_STRING(source_record) AS source_record_json
  FROM source_rows
),
hashed AS (
  SELECT
    source_table_suffix,
    source_record,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint
  FROM serialized
),
deduplicated AS (
  -- SHA-256 keeps the shuffle/grouping key compact instead of carrying the full
  -- serialized GA4 row through the duplicate grouping operation.
  SELECT
    source_table_suffix,
    event_fingerprint,
    ANY_VALUE(source_record) AS source_record,
    COUNT(*) AS duplicate_count
  FROM hashed
  GROUP BY source_table_suffix, event_fingerprint
),
expanded AS (
  -- Recreate one row per source duplicate with stable ordinals after grouping.
  SELECT
    source_table_suffix,
    event_fingerprint,
    duplicate_ordinal,
    source_record
  FROM deduplicated
  CROSS JOIN UNNEST(GENERATE_ARRAY(1, duplicate_count)) AS duplicate_ordinal
),
parameterized AS (
  -- Extract all required GA4 event parameters in one correlated array aggregation.
  SELECT
    source_table_suffix,
    event_fingerprint,
    duplicate_ordinal,
    source_record,
    (
      SELECT AS STRUCT
        MAX(IF(p.key = 'ga_session_id', p.value.int_value, NULL)) AS ga_session_id,
        MAX(IF(p.key = 'ga_session_number', p.value.int_value, NULL)) AS ga_session_number,
        MAX(IF(p.key = 'engagement_time_msec', p.value.int_value, NULL)) AS engagement_time_msec,
        MAX(IF(p.key = 'page_location', p.value.string_value, NULL)) AS page_location,
        MAX(IF(p.key = 'page_title', p.value.string_value, NULL)) AS page_title,
        MAX(IF(p.key = 'page_referrer', p.value.string_value, NULL)) AS page_referrer,
        MAX(IF(p.key = 'currency', p.value.string_value, NULL)) AS currency
      FROM UNNEST(source_record.event_params) AS p
    ) AS event_parameters
  FROM expanded
)
SELECT
  TO_HEX(SHA256(CONCAT(event_fingerprint, '|', CAST(duplicate_ordinal AS STRING)))) AS event_id,
  event_fingerprint,
  duplicate_ordinal,
  source_table_suffix,
  SAFE.PARSE_DATE('%Y%m%d', source_record.event_date) AS event_date,
  source_record.event_timestamp AS event_timestamp_micros,
  TIMESTAMP_MICROS(source_record.event_timestamp) AS event_timestamp,
  source_record.event_name,
  NULLIF(TRIM(source_record.user_pseudo_id), '') AS user_pseudo_id,
  NULLIF(TRIM(source_record.user_id), '') AS user_id,
  event_parameters.ga_session_id AS ga_session_id,
  event_parameters.ga_session_number AS ga_session_number,
  event_parameters.engagement_time_msec AS engagement_time_msec,
  event_parameters.page_location AS page_location,
  event_parameters.page_title AS page_title,
  event_parameters.page_referrer AS page_referrer,
  event_parameters.currency AS currency,
  NULLIF(TRIM(source_record.ecommerce.transaction_id), '') AS transaction_id,
  SAFE_CAST(source_record.ecommerce.total_item_quantity AS INT64) AS total_item_quantity,
  SAFE_CAST(source_record.ecommerce.purchase_revenue_in_usd AS NUMERIC) AS purchase_revenue_usd,
  SAFE_CAST(source_record.ecommerce.purchase_revenue AS NUMERIC) AS purchase_revenue_local,
  SAFE_CAST(source_record.ecommerce.refund_value_in_usd AS NUMERIC) AS refund_value_usd,
  SAFE_CAST(source_record.ecommerce.refund_value AS NUMERIC) AS refund_value_local,
  source_record.device.category AS device_category,
  source_record.device.operating_system AS operating_system,
  source_record.device.web_info.browser AS browser,
  source_record.traffic_source.source AS first_user_source,
  source_record.traffic_source.medium AS first_user_medium,
  source_record.traffic_source.name AS first_user_campaign,
  source_record.items AS source_items,
  ARRAY_LENGTH(source_record.items) AS item_count
FROM parameterized;

-- sql/10_staging/stg_item_events.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per source event-item position (event_id, item_offset).
-- Event-level purchase revenue is intentionally not copied into this table.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
OPTIONS(description = 'One row per position in the source event items array; no event-level revenue column.') AS
SELECT
  evt.event_id,
  evt.event_fingerprint,
  evt.event_date,
  evt.event_timestamp,
  evt.event_name,
  evt.user_pseudo_id,
  evt.user_id,
  evt.ga_session_id,
  IF(
    evt.user_pseudo_id IS NULL OR evt.ga_session_id IS NULL,
    NULL,
    TO_JSON_STRING(STRUCT(
      evt.user_pseudo_id AS user_pseudo_id,
      evt.ga_session_id AS ga_session_id
    ))
  ) AS session_key,
  item_offset,
  NULLIF(TRIM(item.item_id), '') AS product_id,
  NULLIF(TRIM(item.item_name), '') AS item_name,
  NULLIF(TRIM(item.item_brand), '') AS item_brand,
  NULLIF(TRIM(item.item_category), '') AS item_category,
  NULLIF(TRIM(item.item_variant), '') AS item_variant,
  SAFE_CAST(item.price AS NUMERIC) AS price_local,
  SAFE_CAST(item.price_in_usd AS NUMERIC) AS price_usd,
  SAFE_CAST(item.quantity AS INT64) AS quantity,
  SAFE_CAST(item.item_revenue_in_usd AS NUMERIC) AS item_revenue_usd
FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events` AS evt
CROSS JOIN UNNEST(evt.source_items) AS item WITH OFFSET AS item_offset;

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_sessions.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per (user_pseudo_id, ga_session_id).
-- The pair of columns is the key; session_key is a JSON-encoded representation of the pair.
-- Session date is the first source event_date observed for the pair in the sample window.
-- Event ordering uses event_timestamp only. Equal timestamps are ambiguous: this sample
-- does not expose GA4 batch_page_id/batch_ordering_id/batch_event_index ordering fields.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
OPTIONS(description = 'Identified sessions keyed by user_pseudo_id and GA4 ga_session_id; stage timestamps support order diagnostics only.') AS
WITH session_rollup AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    MIN(event_date) AS session_date,
    MIN(event_timestamp) AS first_event_timestamp,
    MAX(event_timestamp) AS last_event_timestamp,
    COUNT(*) AS event_count,
    COUNTIF(event_name = 'view_item') AS view_item_event_count,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_event_count,
    COUNTIF(event_name = 'begin_checkout') AS begin_checkout_event_count,
    COUNTIF(event_name = 'purchase') AS purchase_event_count,
    MIN(IF(event_name = 'view_item', event_timestamp, NULL)) AS first_view_item_timestamp,
    MIN(IF(event_name = 'add_to_cart', event_timestamp, NULL)) AS first_add_to_cart_timestamp,
    MIN(IF(event_name = 'begin_checkout', event_timestamp, NULL)) AS first_begin_checkout_timestamp,
    MIN(IF(event_name = 'purchase', event_timestamp, NULL)) AS first_purchase_timestamp,
    LOGICAL_OR(event_name = 'view_item') AS has_view_item,
    LOGICAL_OR(event_name = 'add_to_cart') AS has_add_to_cart,
    LOGICAL_OR(event_name = 'begin_checkout') AS has_begin_checkout,
    LOGICAL_OR(event_name = 'purchase') AS has_purchase,
    ARRAY_AGG(
      STRUCT(device_category, operating_system, browser,
             first_user_source, first_user_medium, first_user_campaign)
      ORDER BY event_timestamp ASC, event_id ASC
      LIMIT 1
    ) AS first_event_attributes
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
  GROUP BY user_pseudo_id, ga_session_id
)
SELECT
  user_pseudo_id,
  ga_session_id,
  TO_JSON_STRING(STRUCT(
    user_pseudo_id AS user_pseudo_id,
    ga_session_id AS ga_session_id
  )) AS session_key,
  session_date,
  first_event_timestamp,
  last_event_timestamp,
  event_count,
  view_item_event_count,
  add_to_cart_event_count,
  begin_checkout_event_count,
  purchase_event_count,
  first_view_item_timestamp,
  first_add_to_cart_timestamp,
  first_begin_checkout_timestamp,
  first_purchase_timestamp,
  has_view_item,
  has_add_to_cart,
  has_begin_checkout,
  has_purchase,
  first_event_attributes[OFFSET(0)].device_category AS device_category,
  first_event_attributes[OFFSET(0)].operating_system AS operating_system,
  first_event_attributes[OFFSET(0)].browser AS browser,
  first_event_attributes[OFFSET(0)].first_user_source AS first_user_source,
  first_event_attributes[OFFSET(0)].first_user_medium AS first_user_medium,
  first_event_attributes[OFFSET(0)].first_user_campaign AS first_user_campaign
FROM session_rollup;

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_transactions.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per non-empty ecommerce.transaction_id.
-- Repeated purchase events sharing an ID are diagnosed; the earliest received event is canonical.
-- event_timestamp is a GA4 received timestamp. Ties are deterministically broken by event_id,
-- not treated as evidence of true device-side ordering.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
OPTIONS(description = 'One canonical purchase row per non-empty transaction identifier.') AS
WITH purchase_events AS (
  SELECT *
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE event_name = 'purchase'
    AND transaction_id IS NOT NULL
),
ranked AS (
  SELECT
    *,
    COUNT(*) OVER (PARTITION BY transaction_id) AS purchase_event_count,
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id
      ORDER BY event_timestamp ASC, event_id ASC
    ) AS canonical_rank
  FROM purchase_events
)
SELECT
  transaction_id,
  event_id AS canonical_purchase_event_id,
  purchase_event_count,
  purchase_event_count > 1 AS duplicate_transaction_id,
  event_date AS purchase_date,
  event_timestamp AS purchase_timestamp,
  user_pseudo_id,
  user_id,
  CASE
    WHEN user_id IS NOT NULL THEN CONCAT('user_id:', user_id)
    WHEN user_pseudo_id IS NOT NULL THEN CONCAT('user_pseudo_id:', user_pseudo_id)
    ELSE NULL
  END AS customer_id,
  CASE
    WHEN user_id IS NOT NULL THEN 'user_id'
    WHEN user_pseudo_id IS NOT NULL THEN 'user_pseudo_id'
    ELSE NULL
  END AS customer_key_type,
  ga_session_id,
  IF(
    user_pseudo_id IS NULL OR ga_session_id IS NULL,
    NULL,
    TO_JSON_STRING(STRUCT(
      user_pseudo_id AS user_pseudo_id,
      ga_session_id AS ga_session_id
    ))
  ) AS session_key,
  currency,
  purchase_revenue_usd AS transaction_revenue_usd,
  purchase_revenue_local AS transaction_revenue_local,
  device_category,
  operating_system,
  browser,
  first_user_source,
  first_user_medium,
  first_user_campaign
FROM ranked
WHERE canonical_rank = 1;

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_transaction_items.sql
-- -----------------------------------------------------------------------------
-- Grain: one item position on the canonical purchase event for a transaction.
-- Event-level revenue is intentionally absent from this item-grain model.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transaction_items`
OPTIONS(description = 'Item rows belonging to the canonical purchase event for each transaction.') AS
SELECT
  txn.transaction_id,
  txn.purchase_date,
  txn.canonical_purchase_event_id AS event_id,
  item.item_offset,
  item.product_id,
  item.item_name,
  item.item_brand,
  item.item_category,
  item.item_variant,
  item.quantity,
  item.price_local,
  item.price_usd,
  item.item_revenue_usd,
  item.user_pseudo_id,
  txn.customer_id,
  txn.customer_key_type
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions` AS txn
JOIN `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events` AS item
  ON item.event_id = txn.canonical_purchase_event_id
WHERE item.event_name = 'purchase';

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_customer_purchases.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per identified customer key with at least one canonical transaction.
-- first_purchase_date is the first purchase observed inside the sample window, not lifetime-first.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_customer_purchases`
OPTIONS(description = 'Customer-level canonical transaction rollup within the fixed GA4 sample window.') AS
SELECT
  customer_id,
  customer_key_type,
  COUNT(*) AS frequency_transactions,
  MIN(purchase_date) AS first_purchase_date,
  MAX(purchase_date) AS last_purchase_date,
  SUM(transaction_revenue_usd) AS monetary_value_usd,
  COUNTIF(transaction_revenue_usd IS NOT NULL) AS transactions_with_usd_revenue,
  SAFE_DIVIDE(
    SUM(transaction_revenue_usd),
    CAST(COUNTIF(transaction_revenue_usd IS NOT NULL) AS NUMERIC)
  ) AS average_order_value_usd
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
WHERE customer_id IS NOT NULL
GROUP BY customer_id, customer_key_type;

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/dim_products.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per non-empty product identifier.
-- Descriptive attributes use the latest non-null observed value. Ties are deterministic.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.dim_products`
OPTIONS(description = 'Product dimension deduplicated by item_id; attribute inconsistencies are separately profiled.') AS
SELECT
  product_id,
  ARRAY_AGG(item_name IGNORE NULLS
            ORDER BY event_timestamp DESC, event_id DESC, item_offset DESC
            LIMIT 1)[SAFE_OFFSET(0)] AS product_name,
  ARRAY_AGG(item_brand IGNORE NULLS
            ORDER BY event_timestamp DESC, event_id DESC, item_offset DESC
            LIMIT 1)[SAFE_OFFSET(0)] AS brand,
  ARRAY_AGG(item_category IGNORE NULLS
            ORDER BY event_timestamp DESC, event_id DESC, item_offset DESC
            LIMIT 1)[SAFE_OFFSET(0)] AS category,
  MIN(event_date) AS first_seen_date,
  MAX(event_date) AS last_seen_date,
  COUNT(*) AS observed_item_rows
FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
WHERE product_id IS NOT NULL
GROUP BY product_id;

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_daily_kpis.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per GA4 event_date.
-- Event counts use event date; sessions use their first observed event date;
-- canonical transaction revenue/counts use purchase date.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_daily_kpis`
OPTIONS(description = 'Daily event, user, session, funnel reach, transaction, and gross purchase revenue KPIs.') AS
WITH event_daily AS (
  SELECT
    event_date,
    COUNT(*) AS event_count,
    COUNT(DISTINCT user_pseudo_id) AS active_users,
    COUNTIF(event_name = 'view_item') AS product_view_events,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_events,
    COUNTIF(event_name = 'begin_checkout') AS checkout_events,
    COUNTIF(event_name = 'purchase') AS purchase_events
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE event_date IS NOT NULL
  GROUP BY event_date
),
session_daily AS (
  SELECT
    session_date AS event_date,
    COUNT(*) AS sessions,
    COUNTIF(has_view_item) AS product_view_sessions,
    COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
    COUNTIF(has_begin_checkout) AS checkout_sessions,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
  WHERE session_date IS NOT NULL
  GROUP BY event_date
),
transaction_daily AS (
  SELECT
    purchase_date AS event_date,
    COUNT(*) AS distinct_transactions,
    COUNT(DISTINCT customer_id) AS purchasers,
    SUM(transaction_revenue_usd) AS gross_revenue_usd,
    SAFE_DIVIDE(
      SUM(transaction_revenue_usd),
      CAST(COUNTIF(transaction_revenue_usd IS NOT NULL) AS NUMERIC)
    ) AS average_order_value_usd
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
  WHERE purchase_date IS NOT NULL
  GROUP BY event_date
)
SELECT
  events.event_date,
  events.event_count,
  events.active_users,
  COALESCE(sessions.sessions, 0) AS sessions,
  events.product_view_events,
  COALESCE(sessions.product_view_sessions, 0) AS product_view_sessions,
  events.add_to_cart_events,
  COALESCE(sessions.add_to_cart_sessions, 0) AS add_to_cart_sessions,
  events.checkout_events,
  COALESCE(sessions.checkout_sessions, 0) AS checkout_sessions,
  events.purchase_events,
  COALESCE(transactions.distinct_transactions, 0) AS distinct_transactions,
  COALESCE(transactions.purchasers, 0) AS purchasers,
  transactions.gross_revenue_usd,
  transactions.average_order_value_usd,
  SAFE_DIVIDE(
    CAST(sessions.purchase_sessions AS NUMERIC),
    CAST(sessions.sessions AS NUMERIC)
  ) AS purchase_conversion_rate
FROM event_daily AS events
LEFT JOIN session_daily AS sessions USING (event_date)
LEFT JOIN transaction_daily AS transactions USING (event_date);

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_funnel_performance.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per session date and device dimension combination.
-- Rate expressions cast integer counts to NUMERIC to match the published contract.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_performance`
OPTIONS(description = 'Session-based funnel stage reach and conditional conversion rates by date/device.') AS
SELECT
  session_date AS event_date,
  device_category,
  operating_system,
  browser,
  COUNT(*) AS sessions,
  COUNTIF(has_view_item) AS product_view_sessions,
  COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
  COUNTIF(has_begin_checkout) AS checkout_sessions,
  COUNTIF(has_purchase) AS purchase_sessions,
  SAFE_DIVIDE(CAST(COUNTIF(has_add_to_cart) AS NUMERIC),
              CAST(COUNTIF(has_view_item) AS NUMERIC)) AS view_to_cart_rate,
  SAFE_DIVIDE(CAST(COUNTIF(has_begin_checkout) AS NUMERIC),
              CAST(COUNTIF(has_add_to_cart) AS NUMERIC)) AS cart_to_checkout_rate,
  SAFE_DIVIDE(CAST(COUNTIF(has_purchase) AS NUMERIC),
              CAST(COUNTIF(has_begin_checkout) AS NUMERIC)) AS checkout_to_purchase_rate,
  SAFE_DIVIDE(CAST(COUNTIF(has_purchase) AS NUMERIC),
              CAST(COUNT(*) AS NUMERIC)) AS session_purchase_conversion_rate
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
GROUP BY event_date, device_category, operating_system, browser;

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_product_performance.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per non-empty product_id. Product action counts are item rows,
-- not event counts; the daily mart exposes event-level counts separately.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_product_performance`
OPTIONS(description = 'Product-level item action, unit, revenue, and user measures.') AS
WITH item_actions AS (
  SELECT
    product_id,
    COUNTIF(event_name = 'view_item') AS product_view_item_rows,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_item_rows,
    COUNT(DISTINCT IF(event_name = 'view_item', user_pseudo_id, NULL)) AS product_view_users
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
  WHERE product_id IS NOT NULL
  GROUP BY product_id
),
purchase_items AS (
  SELECT
    product_id,
    COUNT(*) AS purchase_item_rows,
    SUM(quantity) AS units_sold,
    SUM(item_revenue_usd) AS item_revenue_usd,
    COUNT(DISTINCT user_pseudo_id) AS buyer_users
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transaction_items`
  WHERE product_id IS NOT NULL
  GROUP BY product_id
)
SELECT
  product.product_id,
  product.product_name,
  product.brand,
  product.category,
  COALESCE(actions.product_view_item_rows, 0) AS product_view_item_rows,
  COALESCE(actions.add_to_cart_item_rows, 0) AS add_to_cart_item_rows,
  COALESCE(purchases.purchase_item_rows, 0) AS purchase_item_rows,
  COALESCE(purchases.units_sold, 0) AS units_sold,
  purchases.item_revenue_usd,
  COALESCE(actions.product_view_users, 0) AS product_view_users,
  COALESCE(purchases.buyer_users, 0) AS buyer_users
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.dim_products` AS product
LEFT JOIN item_actions AS actions USING (product_id)
LEFT JOIN purchase_items AS purchases USING (product_id);

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_customer_cohorts.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per cohort month and activity month with observed purchases.
-- Retention means a repeat purchase in the month, not merely any site activity.
-- Cast counts to NUMERIC so retention_rate matches the published mart contract.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_cohorts`
OPTIONS(description = 'Monthly repeat-purchase cohort table for identified customers.') AS
WITH cohort_members AS (
  SELECT
    customer_id,
    DATE_TRUNC(first_purchase_date, MONTH) AS cohort_month
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_customer_purchases`
),
cohort_sizes AS (
  SELECT cohort_month, COUNT(*) AS cohort_customers
  FROM cohort_members
  GROUP BY cohort_month
),
customer_activity AS (
  SELECT DISTINCT
    txn.customer_id,
    cohort.cohort_month,
    DATE_TRUNC(txn.purchase_date, MONTH) AS activity_month
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions` AS txn
  JOIN cohort_members AS cohort USING (customer_id)
  WHERE txn.customer_id IS NOT NULL
),
retained AS (
  SELECT cohort_month, activity_month, COUNT(DISTINCT customer_id) AS retained_customers
  FROM customer_activity
  GROUP BY cohort_month, activity_month
)
SELECT
  retained.cohort_month,
  retained.activity_month,
  DATE_DIFF(retained.activity_month, retained.cohort_month, MONTH) AS months_since_first_purchase,
  sizes.cohort_customers,
  retained.retained_customers,
  SAFE_DIVIDE(
    CAST(retained.retained_customers AS NUMERIC),
    CAST(sizes.cohort_customers AS NUMERIC)
  ) AS retention_rate
FROM retained
JOIN cohort_sizes AS sizes USING (cohort_month);

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_customer_rfm.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per identified customer with one or more canonical transactions.
-- Snapshot date is the maximum event date in the observed source window.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_rfm`
OPTIONS(description = 'Historical recency, frequency, and monetary measures for identified purchasers.') AS
WITH snapshot AS (
  SELECT MAX(event_date) AS snapshot_date
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
)
SELECT
  customer.customer_id,
  customer.customer_key_type,
  snapshot.snapshot_date,
  customer.first_purchase_date,
  customer.last_purchase_date,
  DATE_DIFF(snapshot.snapshot_date, customer.last_purchase_date, DAY) AS recency_days,
  customer.frequency_transactions,
  customer.monetary_value_usd,
  customer.average_order_value_usd
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_customer_purchases` AS customer
CROSS JOIN snapshot;

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_device_performance.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per first-observed device category, OS, and browser.
-- Session counts are aggregated before joining transactions to prevent session fan-out.
-- Purchases without a complete session key cannot be assigned to a device segment.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_device_performance`
OPTIONS(description = 'Identified session, transaction, and gross purchase revenue measures by device segment.') AS
WITH session_metrics AS (
  SELECT
    device_category,
    operating_system,
    browser,
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_pseudo_id) AS active_users,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
  GROUP BY device_category, operating_system, browser
),
transaction_metrics AS (
  SELECT
    session.device_category,
    session.operating_system,
    session.browser,
    COUNT(txn.transaction_id) AS transactions,
    COUNT(DISTINCT txn.customer_id) AS purchasers,
    SUM(txn.transaction_revenue_usd) AS gross_revenue_usd,
    COUNTIF(txn.transaction_revenue_usd IS NOT NULL) AS revenue_transactions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions` AS session
  JOIN `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions` AS txn
    ON txn.user_pseudo_id = session.user_pseudo_id
    AND txn.ga_session_id = session.ga_session_id
  GROUP BY session.device_category, session.operating_system, session.browser
)
SELECT
  session.device_category,
  session.operating_system,
  session.browser,
  session.sessions,
  session.active_users,
  session.purchase_sessions,
  COALESCE(txn_metrics.transactions, 0) AS transactions,
  COALESCE(txn_metrics.purchasers, 0) AS purchasers,
  txn_metrics.gross_revenue_usd,
  SAFE_DIVIDE(
    txn_metrics.gross_revenue_usd,
    CAST(txn_metrics.revenue_transactions AS NUMERIC)
  ) AS average_order_value_usd,
  SAFE_DIVIDE(
    CAST(session.purchase_sessions AS NUMERIC),
    CAST(session.sessions AS NUMERIC)
  ) AS purchase_conversion_rate
FROM session_metrics AS session
LEFT JOIN transaction_metrics AS txn_metrics
  ON session.device_category IS NOT DISTINCT FROM txn_metrics.device_category
  AND session.operating_system IS NOT DISTINCT FROM txn_metrics.operating_system
  AND session.browser IS NOT DISTINCT FROM txn_metrics.browser;

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_session_funnel_segments.sql
-- -----------------------------------------------------------------------------
-- Grain: one identified session per primary product category observed on funnel-stage events.
-- Sessions without a category on any funnel event retain one NULL-category row.
-- Session attributes come from int_sessions, including first-user acquisition dimensions.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
OPTIONS(description = 'One row per identified session and primary item category observed on view, cart, checkout, or purchase events; NULL categories and no-stage sessions are retained.') AS
WITH funnel_event_categories AS (
  SELECT DISTINCT
    event.event_id,
    event.user_pseudo_id,
    event.ga_session_id,
    event.event_name,
    item.item_category AS product_category
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events` AS event
  LEFT JOIN `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events` AS item
    ON item.event_id = event.event_id
  WHERE event.event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND event.user_pseudo_id IS NOT NULL
    AND event.ga_session_id IS NOT NULL
),
session_category_flags AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    product_category,
    LOGICAL_OR(event_name = 'view_item') AS has_view_item,
    LOGICAL_OR(event_name = 'add_to_cart') AS has_add_to_cart,
    LOGICAL_OR(event_name = 'begin_checkout') AS has_begin_checkout,
    LOGICAL_OR(event_name = 'purchase') AS has_purchase
  FROM funnel_event_categories
  GROUP BY user_pseudo_id, ga_session_id, product_category
)
SELECT
  sessions.session_date AS event_date,
  sessions.user_pseudo_id,
  sessions.ga_session_id,
  sessions.session_key,
  flags.product_category,
  sessions.device_category,
  sessions.first_user_source,
  sessions.first_user_medium,
  COALESCE(flags.has_view_item, FALSE) AS has_view_item,
  COALESCE(flags.has_add_to_cart, FALSE) AS has_add_to_cart,
  COALESCE(flags.has_begin_checkout, FALSE) AS has_begin_checkout,
  COALESCE(flags.has_purchase, FALSE) AS has_purchase
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions` AS sessions
LEFT JOIN session_category_flags AS flags
  ON flags.user_pseudo_id = sessions.user_pseudo_id
 AND flags.ga_session_id = sessions.ga_session_id;

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_funnel_segment_performance.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per event_date, primary product category, device category,
-- and first-user source/medium. Counts are distinct session-category reach.
-- A session can be represented in more than one category; category totals are not additive.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
OPTIONS(description = 'Funnel stage reach by session date, primary item category, device category, and first-user source and medium; category rows are not additive across categories.') AS
SELECT
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium,
  COUNT(*) AS sessions,
  COUNTIF(has_view_item) AS product_view_sessions,
  COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
  COUNTIF(has_begin_checkout) AS checkout_sessions,
  COUNTIF(has_purchase) AS purchase_sessions,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_add_to_cart) AS NUMERIC),
    CAST(COUNTIF(has_view_item) AS NUMERIC)
  ) AS view_to_cart_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_begin_checkout) AS NUMERIC),
    CAST(COUNTIF(has_add_to_cart) AS NUMERIC)
  ) AS cart_to_checkout_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_purchase) AS NUMERIC),
    CAST(COUNTIF(has_begin_checkout) AS NUMERIC)
  ) AS checkout_to_purchase_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_purchase) AS NUMERIC),
    CAST(COUNT(*) AS NUMERIC)
  ) AS session_purchase_conversion_rate
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
GROUP BY
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium;
