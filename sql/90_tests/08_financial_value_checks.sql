-- Negative purchase/refund/item amounts fail. Null revenue remains visible as WARN.
WITH event_financials AS (
  SELECT
    COUNTIF(event_name = 'purchase') AS purchase_events,
    COUNTIF(event_name = 'purchase' AND purchase_revenue_usd IS NULL) AS null_purchase_revenue_usd_rows,
    COUNTIF(event_name = 'purchase' AND purchase_revenue_local IS NULL) AS null_purchase_revenue_local_rows,
    COUNTIF(event_name = 'purchase' AND (purchase_revenue_usd < 0 OR purchase_revenue_local < 0)) AS negative_purchase_revenue_rows,
    COUNTIF(event_name = 'refund' AND (refund_value_usd < 0 OR refund_value_local < 0)) AS negative_refund_value_rows,
    COUNTIF(event_name = 'refund' AND refund_value_usd IS NULL AND refund_value_local IS NULL) AS null_refund_value_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
),
item_financials AS (
  SELECT
    COUNT(*) AS item_rows,
    COUNTIF(event_name = 'purchase' AND item_revenue_usd IS NULL) AS null_purchase_item_revenue_rows,
    COUNTIF(item_revenue_usd < 0) AS negative_item_revenue_rows,
    COUNTIF(price_usd < 0 OR price_local < 0) AS negative_item_price_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
)
SELECT
  event_financials.*,
  item_financials.*,
  CASE
    WHEN negative_purchase_revenue_rows > 0
      OR negative_refund_value_rows > 0
      OR negative_item_revenue_rows > 0
      OR negative_item_price_rows > 0 THEN 'FAIL'
    WHEN null_purchase_revenue_usd_rows > 0
      OR null_purchase_revenue_local_rows > 0
      OR null_refund_value_rows > 0
      OR null_purchase_item_revenue_rows > 0 THEN 'WARN'
    ELSE 'PASS'
  END AS status
FROM event_financials CROSS JOIN item_financials;
