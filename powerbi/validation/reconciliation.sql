
-- CommerceIQ mart reconciliation references (BigQuery Standard SQL)
-- Set the BigQuery query's default project to commerceiq-ecommerce-analytics.
-- All queries use the six curated marts only; do not query raw GA4 events.

DECLARE start_date DATE DEFAULT DATE '2020-11-01';
DECLARE end_date DATE DEFAULT DATE '2021-01-31';

-- 1a. Daily Executive KPIs. Compare one row per date with DAX query 1a.
SELECT
  event_date,
  SUM(gross_revenue_usd) AS purchase_revenue_usd,
  SUM(distinct_transactions) AS transactions,
  AVG(average_order_value_usd) AS mean_daily_aov_usd,
  AVG(purchase_conversion_rate) AS average_daily_purchase_conversion_rate,
  SUM(product_view_sessions) AS product_view_sessions
FROM commerceiq_marts.mart_daily_kpis
WHERE event_date BETWEEN start_date AND end_date
GROUP BY event_date
ORDER BY event_date;

-- 1b. Selected-period Executive KPIs. Compare with DAX query 1b.
-- AOV and daily conversion are unweighted means of daily values by design.
SELECT
  SUM(gross_revenue_usd) AS purchase_revenue_usd,
  SUM(distinct_transactions) AS transactions,
  AVG(average_order_value_usd) AS mean_daily_aov_usd,
  AVG(purchase_conversion_rate) AS average_daily_purchase_conversion_rate,
  SUM(product_view_sessions) AS product_view_sessions
FROM commerceiq_marts.mart_daily_kpis
WHERE event_date BETWEEN start_date AND end_date;

-- 2a. Daily Funnel session counts used by the Executive session cards.
-- Compare one row per event_date with DAX query 2a.
SELECT
  event_date,
  SUM(sessions) AS identified_sessions,
  SUM(purchase_sessions) AS purchase_sessions,
  SAFE_DIVIDE(
    CAST(SUM(purchase_sessions) AS NUMERIC),
    CAST(SUM(sessions) AS NUMERIC)
  ) AS session_purchase_conversion_rate
FROM commerceiq_marts.mart_funnel_performance
WHERE event_date BETWEEN start_date AND end_date
GROUP BY event_date
ORDER BY event_date;

-- 2b. Selected-period Funnel card totals. Compare with DAX query 2b.
SELECT
  SUM(sessions) AS identified_sessions,
  SUM(purchase_sessions) AS purchase_sessions,
  SAFE_DIVIDE(
    CAST(SUM(purchase_sessions) AS NUMERIC),
    CAST(SUM(sessions) AS NUMERIC)
  ) AS session_purchase_conversion_rate
FROM commerceiq_marts.mart_funnel_performance
WHERE event_date BETWEEN start_date AND end_date;

-- 3. Product metrics at the exact product_id grain.
-- The buyer/viewer user ratio is descriptive, not a conversion probability.
-- Do not sum distinct-user counts across products.
SELECT
  product_id,
  category,
  product_name,
  product_view_item_rows,
  add_to_cart_item_rows,
  purchase_item_rows,
  units_sold,
  item_revenue_usd,
  buyer_users,
  product_view_users,
  SAFE_DIVIDE(buyer_users, product_view_users) AS buyer_to_viewer_user_ratio
FROM commerceiq_marts.mart_product_performance
ORDER BY product_id;

-- 4. Cohort retention at cohort_month x activity_month grain.
-- Filter activity months to the same date range as the DAX comparison.
SELECT
  cohort_month,
  activity_month,
  months_since_first_purchase,
  cohort_customers,
  retained_customers,
  retention_rate
FROM commerceiq_marts.mart_customer_cohorts
WHERE activity_month BETWEEN DATE_TRUNC(start_date, MONTH) AND DATE_TRUNC(end_date, MONTH)
ORDER BY cohort_month, activity_month, months_since_first_purchase;

-- 5. New and repeat purchasers by activity month.
-- Cohort groups are disjoint, so their retained-customer counts can be summed.
SELECT
  activity_month,
  SUM(IF(months_since_first_purchase = 0, retained_customers, 0)) AS new_purchasers,
  SUM(IF(months_since_first_purchase > 0, retained_customers, 0)) AS repeat_purchasers
FROM commerceiq_marts.mart_customer_cohorts
GROUP BY activity_month
ORDER BY activity_month;

-- 6. Funnel reach metrics at date x device x operating system x browser grain.
-- Stage counts may overlap and do not prove event order.
SELECT
  event_date,
  device_category,
  operating_system,
  browser,
  sessions,
  product_view_sessions,
  add_to_cart_sessions,
  checkout_sessions,
  purchase_sessions,
  view_to_cart_rate,
  cart_to_checkout_rate,
  checkout_to_purchase_rate,
  session_purchase_conversion_rate
FROM commerceiq_marts.mart_funnel_performance
WHERE event_date BETWEEN start_date AND end_date
ORDER BY event_date, device_category, operating_system, browser;

-- 7. Device snapshot at its exact device_category x OS x browser grain.
-- This is a full-window snapshot and is not date-sliceable.
SELECT
  device_category,
  operating_system,
  browser,
  sessions,
  active_users,
  purchase_sessions,
  transactions,
  purchasers,
  gross_revenue_usd,
  average_order_value_usd,
  purchase_conversion_rate
FROM commerceiq_marts.mart_device_performance
ORDER BY device_category, operating_system, browser;

-- 8. Customer RFM snapshot summary. Customer IDs are not exposed in the report.
SELECT
  COUNT(*) AS purchasing_customers,
  COUNTIF(frequency_transactions = 1) AS one_time_purchasers,
  COUNTIF(frequency_transactions > 1) AS repeat_purchasers,
  SAFE_DIVIDE(COUNTIF(frequency_transactions > 1), COUNT(*)) AS repeat_purchase_rate,
  AVG(frequency_transactions) AS average_transactions_per_customer,
  AVG(recency_days) AS average_recency_days,
  AVG(monetary_value_usd) AS mean_observed_monetary_value_usd
FROM commerceiq_marts.mart_customer_rfm;


-- 9. v1.1 funnel segmentation at its exact session-category mart grain.
-- Counts are session-category pairs, not unique sessions across categories.
-- Source and medium are first-user acquisition fields, not session attribution.
SELECT
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium,
  sessions AS session_category_pairs,
  product_view_sessions AS product_view_pairs,
  add_to_cart_sessions AS add_to_cart_pairs,
  checkout_sessions AS checkout_pairs,
  purchase_sessions AS purchase_pairs,
  view_to_cart_rate,
  cart_to_checkout_rate,
  checkout_to_purchase_rate,
  session_purchase_conversion_rate
FROM commerceiq_marts.mart_funnel_segment_performance
WHERE event_date BETWEEN start_date AND end_date
ORDER BY
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium;
