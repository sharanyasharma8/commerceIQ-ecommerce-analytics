-- Grain: one row per non-empty product/item identifier.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_intermediate.dim_products`
OPTIONS(description = 'Product dimension deduplicated by item_id from observed event-item rows.') AS
SELECT
  product_id,
  ARRAY_AGG(item_name IGNORE NULLS ORDER BY event_timestamp DESC LIMIT 1)[SAFE_OFFSET(0)] AS product_name,
  ARRAY_AGG(item_brand IGNORE NULLS ORDER BY event_timestamp DESC LIMIT 1)[SAFE_OFFSET(0)] AS brand,
  ARRAY_AGG(item_category IGNORE NULLS ORDER BY event_timestamp DESC LIMIT 1)[SAFE_OFFSET(0)] AS category,
  MIN(event_date) AS first_seen_date,
  MAX(event_date) AS last_seen_date,
  COUNT(*) AS observed_item_rows
FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
WHERE product_id IS NOT NULL
GROUP BY product_id;
