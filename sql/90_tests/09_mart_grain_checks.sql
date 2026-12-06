-- No returned rows (zero duplicate key groups) means all mart grains pass.
WITH duplicate_keys AS (
  SELECT 'mart_daily_kpis' AS mart_name, COUNT(*) AS duplicate_key_groups
  FROM (
    SELECT event_date FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_daily_kpis`
    GROUP BY event_date HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_funnel_performance', COUNT(*)
  FROM (
    SELECT event_date, device_category, operating_system, browser
    FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_performance`
    GROUP BY event_date, device_category, operating_system, browser HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_product_performance', COUNT(*)
  FROM (
    SELECT product_id FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_product_performance`
    GROUP BY product_id HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_customer_cohorts', COUNT(*)
  FROM (
    SELECT cohort_month, activity_month
    FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts`
    GROUP BY cohort_month, activity_month HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_customer_rfm', COUNT(*)
  FROM (
    SELECT customer_id FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_rfm`
    GROUP BY customer_id HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_device_performance', COUNT(*)
  FROM (
    SELECT device_category, operating_system, browser
    FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_device_performance`
    GROUP BY device_category, operating_system, browser HAVING COUNT(*) > 1
  )
)
SELECT
  mart_name,
  duplicate_key_groups,
  IF(duplicate_key_groups = 0, 'PASS', 'FAIL') AS status
FROM duplicate_keys
ORDER BY mart_name;
