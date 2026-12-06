-- One row per source event-item position. Event-level revenue is not copied here.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
OPTIONS(description = 'One row per item position within one staged event.') AS
SELECT
  event.event_id,
  event.event_fingerprint,
  event.event_date,
  event.event_timestamp,
  event.event_name,
  event.user_pseudo_id,
  event.user_id,
  event.ga_session_id,
  IF(event.user_pseudo_id IS NULL OR event.ga_session_id IS NULL, NULL,
     CONCAT(event.user_pseudo_id, ':', CAST(event.ga_session_id AS STRING))) AS session_key,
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
FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events` AS event
CROSS JOIN UNNEST(event.source_items) AS item WITH OFFSET AS item_offset;
