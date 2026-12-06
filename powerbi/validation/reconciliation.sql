
-- CommerceIQ mart reconciliation references (BigQuery Standard SQL)
-- Run only after Account 1 provisions all six v1.0 curated marts.
-- Set the BigQuery query's default project to pDataProjectId before running.
-- Do not query raw GA4 events here.

DECLARE start_date DATE DEFAULT DATE '2020-11-01';
DECLARE end_date DATE DEFAULT DATE '2021-01-31';

-- 1. Executive KPI reference. Purchase Revenue and Transactions should match
-- the first two values at the same selected date filter. Average Daily AOV
-- and Average Daily Purchase Conversion are intentionally unweighted means.
SELECT
  SUM(gross_revenue_usd) AS purchase_revenue_usd,
  SUM(distinct_transactions) AS transactions,
  AVG(average_order_value_usd) AS average_daily_aov_usd,
  AVG(purchase_conversion_rate) AS average_daily_purchase_conversion_rate,
  SUM(product_view_sessions) AS product_view_sessions
FROM commerceiq_marts.mart_daily_kpis
WHERE event_date BETWEEN start_date AND end_date;

-- 1b. Daily Funnel counts/rates used by the Executive Overview session cards.
-- Compare each event_date row with the DAX output using the Date relationship.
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

-- 1c. Selected-range card totals for exactly the same date window.
SELECT
  SUM(sessions) AS identified_sessions,
  SUM(purchase_sessions) AS purchase_sessions,
  SAFE_DIVIDE(
    CAST(SUM(purchase_sessions) AS NUMERIC),
    CAST(SUM(sessions) AS NUMERIC)
  ) AS session_purchase_conversion_rate
FROM commerceiq_marts.mart_funnel_performance
WHERE event_date BETWEEN start_date AND end_date;

-- 2. Product conversion and item-level revenue at the contract product grain.
-- Compare buyer_users / product_view_users per product (descriptive ratio, not a probability); do not interpret
-- cross-product unique-user totals as distinct people.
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

-- 3. Cohort retention at its exact cohort_month x activity_month grain.
SELECT
  cohort_month,
  activity_month,
  months_since_first_purchase,
  cohort_customers,
  retained_customers,
  retention_rate
FROM commerceiq_marts.mart_customer_cohorts
WHERE activity_month BETWEEN DATE_TRUNC(start_date, MONTH) AND DATE_TRUNC(end_date, MONTH)
ORDER BY cohort_month, months_since_first_purchase;


-- 3b. New versus repeat purchasers by activity month.
-- Cohorts are disjoint customer groups, so summing retained_customers across
-- cohort_month yields distinct purchasers per activity month.
SELECT
  activity_month,
  SUM(IF(months_since_first_purchase = 0, retained_customers, 0)) AS new_purchasers,
  SUM(IF(months_since_first_purchase > 0, retained_customers, 0)) AS repeat_purchasers
FROM `commerceiq_marts.mart_customer_cohorts`
GROUP BY activity_month
ORDER BY activity_month;

-- 4. Funnel stage reach at the date x device x OS x browser grain.
-- These are reach-session counts and may overlap; they are not ordered events.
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

-- 5. Device snapshot reference; it is not date-sliceable.
SELECT
  device_category,
  operating_system,
  browser,
  sessions,
  purchase_sessions,
  transactions,
  purchasers,
  gross_revenue_usd,
  average_order_value_usd,
  purchase_conversion_rate
FROM commerceiq_marts.mart_device_performance
ORDER BY device_category, operating_system, browser;

-- 6. Customer snapshot reference; customer_id is not displayed in report visuals.
SELECT
  COUNT(*) AS purchasing_customers,
  COUNTIF(frequency_transactions = 1) AS one_time_purchasers,
  COUNTIF(frequency_transactions > 1) AS repeat_purchasers,
  SAFE_DIVIDE(COUNTIF(frequency_transactions > 1), COUNT(*)) AS repeat_purchase_rate,
  AVG(frequency_transactions) AS average_transactions_per_customer,
  AVG(recency_days) AS average_recency_days,
  AVG(monetary_value_usd) AS mean_observed_monetary_value_usd
FROM commerceiq_marts.mart_customer_rfm;
