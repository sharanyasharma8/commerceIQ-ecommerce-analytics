-- Grain: one row per source event-item position (event_id, item_offset).
-- Event-level purchase revenue is intentionally not copied into this table.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events\`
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
FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\` AS evt
CROSS JOIN UNNEST(evt.source_items) AS item WITH OFFSET AS item_offset;
