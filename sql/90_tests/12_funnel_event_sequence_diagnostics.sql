-- Session-level event-order diagnostics, not a sequential funnel pass/fail test.
-- GA4 event_timestamp is a received timestamp. Equal timestamps are ambiguous;
-- batch ordering fields are absent from published examples of this sample's schema.
WITH diagnostics AS (
  SELECT
    COUNT(*) AS identified_sessions,
    COUNTIF(first_view_item_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp < first_view_item_timestamp) AS cart_timestamp_before_view,
    COUNTIF(first_view_item_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp = first_view_item_timestamp) AS tied_view_cart_timestamps,
    COUNTIF(first_add_to_cart_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp < first_add_to_cart_timestamp) AS checkout_timestamp_before_cart,
    COUNTIF(first_add_to_cart_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp = first_add_to_cart_timestamp) AS tied_cart_checkout_timestamps,
    COUNTIF(first_begin_checkout_timestamp IS NOT NULL
            AND first_purchase_timestamp IS NOT NULL
            AND first_purchase_timestamp < first_begin_checkout_timestamp) AS purchase_timestamp_before_checkout,
    COUNTIF(first_begin_checkout_timestamp IS NOT NULL
            AND first_purchase_timestamp IS NOT NULL
            AND first_purchase_timestamp = first_begin_checkout_timestamp) AS tied_checkout_purchase_timestamps
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
)
SELECT
  *,
  CASE
    WHEN cart_timestamp_before_view > 0
      OR checkout_timestamp_before_cart > 0
      OR purchase_timestamp_before_checkout > 0
      OR tied_view_cart_timestamps > 0
      OR tied_cart_checkout_timestamps > 0
      OR tied_checkout_purchase_timestamps > 0 THEN 'WARN'
    ELSE 'PASS'
  END AS event_order_diagnostic_status
FROM diagnostics;
