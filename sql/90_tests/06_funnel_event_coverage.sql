-- Event counts and identified-session reach are distinct measures.
-- Zero events is WARN; identified sessions exceeding event rows is impossible and fails.
WITH event_counts AS (
  SELECT event_name, COUNT(*) AS event_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
  WHERE event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
  GROUP BY event_name
),
session_counts AS (
  SELECT
    COUNTIF(has_view_item) AS view_item_sessions,
    COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
    COUNTIF(has_begin_checkout) AS begin_checkout_sessions,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
)
SELECT
  event_name,
  COALESCE(event_rows, 0) AS event_rows,
  CASE event_name
    WHEN 'view_item' THEN session_counts.view_item_sessions
    WHEN 'add_to_cart' THEN session_counts.add_to_cart_sessions
    WHEN 'begin_checkout' THEN session_counts.begin_checkout_sessions
    WHEN 'purchase' THEN session_counts.purchase_sessions
  END AS identified_sessions,
  CASE
    WHEN COALESCE(event_rows, 0) = 0 THEN 'WARN'
    WHEN CASE event_name
      WHEN 'view_item' THEN session_counts.view_item_sessions
      WHEN 'add_to_cart' THEN session_counts.add_to_cart_sessions
      WHEN 'begin_checkout' THEN session_counts.begin_checkout_sessions
      WHEN 'purchase' THEN session_counts.purchase_sessions
    END > event_rows THEN 'FAIL'
    ELSE 'PASS'
  END AS status
FROM UNNEST(['view_item', 'add_to_cart', 'begin_checkout', 'purchase']) AS event_name
LEFT JOIN event_counts USING (event_name)
CROSS JOIN session_counts
ORDER BY event_name;
