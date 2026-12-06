-- Reconcile all-session and stage reach to the existing general funnel at date/device grain.
-- Distinct session keys across categories are used because category rows are non-additive.
WITH segmented AS (
  SELECT
    event_date,
    device_category,
    COUNT(DISTINCT session_key) AS sessions,
    COUNT(DISTINCT IF(has_view_item, session_key, NULL)) AS product_view_sessions,
    COUNT(DISTINCT IF(has_add_to_cart, session_key, NULL)) AS add_to_cart_sessions,
    COUNT(DISTINCT IF(has_begin_checkout, session_key, NULL)) AS checkout_sessions,
    COUNT(DISTINCT IF(has_purchase, session_key, NULL)) AS purchase_sessions
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  GROUP BY event_date, device_category
),
general AS (
  SELECT
    event_date,
    device_category,
    SUM(sessions) AS sessions,
    SUM(product_view_sessions) AS product_view_sessions,
    SUM(add_to_cart_sessions) AS add_to_cart_sessions,
    SUM(checkout_sessions) AS checkout_sessions,
    SUM(purchase_sessions) AS purchase_sessions
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_performance`
  GROUP BY event_date, device_category
)
SELECT
  COALESCE(segmented.event_date, general.event_date) AS event_date,
  COALESCE(segmented.device_category, general.device_category) AS device_category,
  segmented.sessions AS segmented_sessions,
  general.sessions AS general_sessions,
  segmented.product_view_sessions AS segmented_product_view_sessions,
  general.product_view_sessions AS general_product_view_sessions,
  segmented.add_to_cart_sessions AS segmented_add_to_cart_sessions,
  general.add_to_cart_sessions AS general_add_to_cart_sessions,
  segmented.checkout_sessions AS segmented_checkout_sessions,
  general.checkout_sessions AS general_checkout_sessions,
  segmented.purchase_sessions AS segmented_purchase_sessions,
  general.purchase_sessions AS general_purchase_sessions,
  IF(
    segmented.sessions = general.sessions
    AND segmented.product_view_sessions = general.product_view_sessions
    AND segmented.add_to_cart_sessions = general.add_to_cart_sessions
    AND segmented.checkout_sessions = general.checkout_sessions
    AND segmented.purchase_sessions = general.purchase_sessions,
    'PASS',
    'FAIL'
  ) AS status
FROM segmented
FULL OUTER JOIN general
  ON segmented.event_date IS NOT DISTINCT FROM general.event_date
 AND segmented.device_category IS NOT DISTINCT FROM general.device_category
ORDER BY event_date, device_category;
