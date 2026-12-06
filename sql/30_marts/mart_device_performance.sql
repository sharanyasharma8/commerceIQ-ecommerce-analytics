-- Grain: one row per first-observed device category, OS, and browser.
-- Session counts are aggregated before transaction joins to prevent fan-out.
-- Transactions are attributed through the session key; purchases without a
-- complete session key cannot be assigned to a device segment.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_device_performance`
OPTIONS(description = 'Session, transaction, and revenue measures by device segment.') AS
WITH session_metrics AS (
  SELECT
    device_category,
    operating_system,
    browser,
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_pseudo_id) AS active_users,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
  GROUP BY device_category, operating_system, browser
),
transaction_metrics AS (
  SELECT
    session.device_category,
    session.operating_system,
    session.browser,
    COUNT(transaction.transaction_id) AS transactions,
    COUNT(DISTINCT transaction.customer_id) AS purchasers,
    SUM(transaction.transaction_revenue_usd) AS gross_revenue_usd,
    COUNTIF(transaction.transaction_revenue_usd IS NOT NULL) AS revenue_transactions
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions` AS session
  JOIN `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions` AS transaction
    ON transaction.user_pseudo_id = session.user_pseudo_id
    AND transaction.ga_session_id = session.ga_session_id
  GROUP BY session.device_category, session.operating_system, session.browser
)
SELECT
  session.device_category,
  session.operating_system,
  session.browser,
  session.sessions,
  session.active_users,
  session.purchase_sessions,
  COALESCE(transaction.transactions, 0) AS transactions,
  COALESCE(transaction.purchasers, 0) AS purchasers,
  transaction.gross_revenue_usd,
  SAFE_DIVIDE(transaction.gross_revenue_usd, transaction.revenue_transactions) AS average_order_value_usd,
  SAFE_DIVIDE(session.purchase_sessions, session.sessions) AS purchase_conversion_rate
FROM session_metrics AS session
LEFT JOIN transaction_metrics AS transaction
  ON session.device_category IS NOT DISTINCT FROM transaction.device_category
  AND session.operating_system IS NOT DISTINCT FROM transaction.operating_system
  AND session.browser IS NOT DISTINCT FROM transaction.browser;
