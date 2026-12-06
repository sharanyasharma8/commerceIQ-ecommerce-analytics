-- Grain: one row per cohort month and activity month with observed purchases.
-- Retention means a repeat purchase in the month, not merely any site activity.
-- Cast counts to NUMERIC so retention_rate matches the published mart contract.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts`
OPTIONS(description = 'Monthly repeat-purchase cohort table for identified customers.') AS
WITH cohort_members AS (
  SELECT
    customer_id,
    DATE_TRUNC(first_purchase_date, MONTH) AS cohort_month
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_customer_purchases`
),
cohort_sizes AS (
  SELECT cohort_month, COUNT(*) AS cohort_customers
  FROM cohort_members
  GROUP BY cohort_month
),
customer_activity AS (
  SELECT DISTINCT
    txn.customer_id,
    cohort.cohort_month,
    DATE_TRUNC(txn.purchase_date, MONTH) AS activity_month
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions` AS txn
  JOIN cohort_members AS cohort USING (customer_id)
  WHERE txn.customer_id IS NOT NULL
),
retained AS (
  SELECT cohort_month, activity_month, COUNT(DISTINCT customer_id) AS retained_customers
  FROM customer_activity
  GROUP BY cohort_month, activity_month
)
SELECT
  retained.cohort_month,
  retained.activity_month,
  DATE_DIFF(retained.activity_month, retained.cohort_month, MONTH) AS months_since_first_purchase,
  sizes.cohort_customers,
  retained.retained_customers,
  SAFE_DIVIDE(
    CAST(retained.retained_customers AS NUMERIC),
    CAST(sizes.cohort_customers AS NUMERIC)
  ) AS retention_rate
FROM retained
JOIN cohort_sizes AS sizes USING (cohort_month);
