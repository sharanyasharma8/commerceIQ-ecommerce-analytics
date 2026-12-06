-- CommerceIQ one-run BigQuery build
-- Project: commerceiq-ecommerce-analytics
-- Source: bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*
-- Source window: 2020-11-01 through 2021-01-31
-- Usage: Run this complete script in BigQuery Studio using GoogleSQL.
-- This creates/replaces the staging, intermediate, and six mart tables.
-- It is safe to rerun. Sandbox storage/processing limits still apply.
-- The source modular SQL files remain the maintainable model definitions.

CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_staging`
OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_intermediate`
OPTIONS(location = 'US');
CREATE SCHEMA IF NOT EXISTS `commerceiq-ecommerce-analytics.commerceiq_marts`
OPTIONS(location = 'US');


-- -----------------------------------------------------------------------------
-- sql/10_staging/stg_events.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per source GA4 event row, including exact duplicates.
-- event_id is a deterministic analytical surrogate, not a GA4 source primary key.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
OPTIONS(description = 'One row per source GA4 event; raw items retained as an array and event revenue retained at event grain.') AS
WITH source_rows AS (
  SELECT _TABLE_SUFFIX AS source_table_suffix, source_record
  FROM (
    SELECT _TABLE_SUFFIX, t AS source_record
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS t
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
  )
),
serialized AS (
  SELECT source_table_suffix, source_record, TO_JSON_STRING(source_record) AS source_record_json
  FROM source_rows
),
ranked AS (
  SELECT
    *,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY source_table_suffix, source_record_json
      ORDER BY source_record.event_timestamp, source_record.event_name
    ) AS duplicate_ordinal
  FROM serialized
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
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'ga_session_number') AS ga_session_number,
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'engagement_time_msec') AS engagement_time_msec,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_location') AS page_location,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_title') AS page_title,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_referrer') AS page_referrer,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'currency') AS currency,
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
FROM ranked;

-- -----------------------------------------------------------------------------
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
