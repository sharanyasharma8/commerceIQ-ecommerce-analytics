-- Grain: one row per identified customer key with at least one canonical transaction.
-- first_purchase_date is the first purchase observed inside the sample window, not lifetime-first.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_customer_purchases\`
OPTIONS(description = 'Customer-level canonical transaction rollup within the fixed GA4 sample window.') AS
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
    CAST(COUNTIF(transaction_revenue_usd IS NOT NULL) AS NUMERIC)
  ) AS average_order_value_usd
FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
WHERE customer_id IS NOT NULL
GROUP BY customer_id, customer_key_type;
