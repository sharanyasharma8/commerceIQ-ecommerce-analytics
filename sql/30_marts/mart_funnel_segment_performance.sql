-- Grain: one row per event_date, primary product category, device category,
-- and first-user source/medium. Counts are distinct session-category reach.
-- A session can be represented in more than one category; category totals are not additive.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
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
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
GROUP BY
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium;
