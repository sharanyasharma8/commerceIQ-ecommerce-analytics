-- Grain: one row per identified customer with one or more canonical transactions.
-- Snapshot date is the maximum event date in the observed source window.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_rfm`
OPTIONS(description = 'Historical recency, frequency, and monetary measures for identified purchasers.') AS
WITH snapshot AS (
  SELECT MAX(event_date) AS snapshot_date
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
)
SELECT
  customer.customer_id,
  customer.customer_key_type,
  snapshot.snapshot_date,
  customer.first_purchase_date,
  customer.last_purchase_date,
  DATE_DIFF(snapshot.snapshot_date, customer.last_purchase_date, DAY) AS recency_days,
  customer.frequency_transactions,
  customer.monetary_value_usd,
  customer.average_order_value_usd
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_customer_purchases` AS customer
CROSS JOIN snapshot;
