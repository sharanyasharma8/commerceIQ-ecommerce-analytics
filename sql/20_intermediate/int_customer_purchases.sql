-- Grain: one row per identified customer key across the observed export window.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_intermediate.int_customer_purchases`
OPTIONS(description = 'Customer-level rollup of canonical transactions in the sample window.') AS
SELECT
  customer_id,
  customer_key_type,
  COUNT(*) AS frequency_transactions,
  MIN(purchase_date) AS first_purchase_date,
  MAX(purchase_date) AS last_purchase_date,
  SUM(transaction_revenue_usd) AS monetary_value_usd,
  COUNTIF(transaction_revenue_usd IS NOT NULL) AS transactions_with_usd_revenue,
  SAFE_DIVIDE(
    SUM(transaction_revenue_usd),
    COUNTIF(transaction_revenue_usd IS NOT NULL)
  ) AS average_order_value_usd
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions`
WHERE customer_id IS NOT NULL
GROUP BY customer_id, customer_key_type;
