-- Failure conditions: negative month offset, retained > cohort, rate outside [0,1],
-- or first-month retention different from 100%.
SELECT
  cohort_month,
  activity_month,
  months_since_first_purchase,
  cohort_customers,
  retained_customers,
  retention_rate,
  'FAIL' AS status
FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts`
WHERE months_since_first_purchase < 0
   OR retained_customers > cohort_customers
   OR retention_rate < 0
   OR retention_rate > 1
   OR (months_since_first_purchase = 0 AND ABS(retention_rate - 1) > 0.000001)
ORDER BY cohort_month, activity_month;
