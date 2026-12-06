-- Grain: one row per non-empty product_id. Product action counts are item rows,
-- not event counts; the daily mart exposes event-level counts separately.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_marts.mart_product_performance`
OPTIONS(description = 'Product-level item action, unit, revenue, and user measures.') AS
WITH item_actions AS (
  SELECT
    product_id,
    COUNTIF(event_name = 'view_item') AS product_view_item_rows,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_item_rows,
    COUNT(DISTINCT IF(event_name = 'view_item', user_pseudo_id, NULL)) AS product_view_users
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
  WHERE product_id IS NOT NULL
  GROUP BY product_id
),
purchase_items AS (
  SELECT
    product_id,
    COUNT(*) AS purchase_item_rows,
    SUM(quantity) AS units_sold,
    SUM(item_revenue_usd) AS item_revenue_usd,
    COUNT(DISTINCT user_pseudo_id) AS buyer_users
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transaction_items`
  WHERE product_id IS NOT NULL
  GROUP BY product_id
)
SELECT
  product.product_id,
  product.product_name,
  product.brand,
  product.category,
  COALESCE(actions.product_view_item_rows, 0) AS product_view_item_rows,
  COALESCE(actions.add_to_cart_item_rows, 0) AS add_to_cart_item_rows,
  COALESCE(purchases.purchase_item_rows, 0) AS purchase_item_rows,
  COALESCE(purchases.units_sold, 0) AS units_sold,
  purchases.item_revenue_usd,
  COALESCE(actions.product_view_users, 0) AS product_view_users,
  COALESCE(purchases.buyer_users, 0) AS buyer_users
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.dim_products` AS product
LEFT JOIN item_actions AS actions USING (product_id)
LEFT JOIN purchase_items AS purchases USING (product_id);
