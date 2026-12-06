-- Grain: one row per first-observed device category, OS, and browser.
-- Session counts are aggregated before joining transactions to prevent session fan-out.
-- Purchases without a complete session key cannot be assigned to a device segment.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_marts.mart_device_performance\`
OPTIONS(description = 'Identified session, transaction, and gross purchase revenue measures by device segment.') AS
WITH session_metrics AS (
  SELECT
    device_category,
    operating_system,
    browser,
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_pseudo_id) AS active_users,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
  GROUP BY device_category, operating_system, browser
),
transaction_metrics AS (
  SELECT
    session.device_category,
    session.operating_system,
    session.browser,
    COUNT(txn.transaction_id) AS transactions,
    COUNT(DISTINCT txn.customer_id) AS purchasers,
    SUM(txn.transaction_revenue_usd) AS gross_revenue_usd,
    COUNTIF(txn.transaction_revenue_usd IS NOT NULL) AS revenue_transactions
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\` AS session
  JOIN \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\` AS txn
    ON txn.user_pseudo_id = session.user_pseudo_id
    AND txn.ga_session_id = session.ga_session_id
  GROUP BY session.device_category, session.operating_system, session.browser
)
SELECT
  session.device_category,
  session.operating_system,
  session.browser,
  session.sessions,
  session.active_users,
  session.purchase_sessions,
  COALESCE(txn_metrics.transactions, 0) AS transactions,
  COALESCE(txn_metrics.purchasers, 0) AS purchasers,
  txn_metrics.gross_revenue_usd,
  SAFE_DIVIDE(
    txn_metrics.gross_revenue_usd,
    CAST(txn_metrics.revenue_transactions AS NUMERIC)
  ) AS average_order_value_usd,
  SAFE_DIVIDE(
    CAST(session.purchase_sessions AS NUMERIC),
    CAST(session.sessions AS NUMERIC)
  ) AS purchase_conversion_rate
FROM session_metrics AS session
LEFT JOIN transaction_metrics AS txn_metrics
  ON session.device_category IS NOT DISTINCT FROM txn_metrics.device_category
  AND session.operating_system IS NOT DISTINCT FROM txn_metrics.operating_system
  AND session.browser IS NOT DISTINCT FROM txn_metrics.browser;
