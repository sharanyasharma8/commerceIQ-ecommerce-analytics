-- Grain: one row per session date and device dimension combination.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_performance`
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
  SAFE_DIVIDE(COUNTIF(has_add_to_cart), COUNTIF(has_view_item)) AS view_to_cart_rate,
  SAFE_DIVIDE(COUNTIF(has_begin_checkout), COUNTIF(has_add_to_cart)) AS cart_to_checkout_rate,
  SAFE_DIVIDE(COUNTIF(has_purchase), COUNTIF(has_begin_checkout)) AS checkout_to_purchase_rate,
  SAFE_DIVIDE(COUNTIF(has_purchase), COUNT(*)) AS session_purchase_conversion_rate
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
GROUP BY event_date, device_category, operating_system, browser;
