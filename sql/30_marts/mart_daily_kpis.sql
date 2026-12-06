-- Grain: one row per GA4 event_date.
-- Event counts use event date; sessions use their first observed event date;
-- canonical transaction revenue/counts use purchase date.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_marts.mart_daily_kpis\`
OPTIONS(description = 'Daily event, user, session, funnel reach, transaction, and gross purchase revenue KPIs.') AS
WITH event_daily AS (
  SELECT
    event_date,
    COUNT(*) AS event_count,
    COUNT(DISTINCT user_pseudo_id) AS active_users,
    COUNTIF(event_name = 'view_item') AS product_view_events,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_events,
    COUNTIF(event_name = 'begin_checkout') AS checkout_events,
    COUNTIF(event_name = 'purchase') AS purchase_events
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE event_date IS NOT NULL
  GROUP BY event_date
),
session_daily AS (
  SELECT
    session_date AS event_date,
    COUNT(*) AS sessions,
    COUNTIF(has_view_item) AS product_view_sessions,
    COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
    COUNTIF(has_begin_checkout) AS checkout_sessions,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
  WHERE session_date IS NOT NULL
  GROUP BY event_date
),
transaction_daily AS (
  SELECT
    purchase_date AS event_date,
    COUNT(*) AS distinct_transactions,
    COUNT(DISTINCT customer_id) AS purchasers,
    SUM(transaction_revenue_usd) AS gross_revenue_usd,
    SAFE_DIVIDE(
      SUM(transaction_revenue_usd),
      CAST(COUNTIF(transaction_revenue_usd IS NOT NULL) AS NUMERIC)
    ) AS average_order_value_usd
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
  WHERE purchase_date IS NOT NULL
  GROUP BY event_date
)
SELECT
  events.event_date,
  events.event_count,
  events.active_users,
  COALESCE(sessions.sessions, 0) AS sessions,
  events.product_view_events,
  COALESCE(sessions.product_view_sessions, 0) AS product_view_sessions,
  events.add_to_cart_events,
  COALESCE(sessions.add_to_cart_sessions, 0) AS add_to_cart_sessions,
  events.checkout_events,
  COALESCE(sessions.checkout_sessions, 0) AS checkout_sessions,
  events.purchase_events,
  COALESCE(transactions.distinct_transactions, 0) AS distinct_transactions,
  COALESCE(transactions.purchasers, 0) AS purchasers,
  transactions.gross_revenue_usd,
  transactions.average_order_value_usd,
  SAFE_DIVIDE(
    CAST(sessions.purchase_sessions AS NUMERIC),
    CAST(sessions.sessions AS NUMERIC)
  ) AS purchase_conversion_rate
FROM event_daily AS events
LEFT JOIN session_daily AS sessions USING (event_date)
LEFT JOIN transaction_daily AS transactions USING (event_date);
