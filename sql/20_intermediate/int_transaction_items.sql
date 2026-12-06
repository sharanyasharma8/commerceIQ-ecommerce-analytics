-- Grain: one item position on the canonical purchase event for a transaction.
-- Event-level revenue is intentionally absent from this item-grain model.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transaction_items`
OPTIONS(description = 'Item rows belonging to the canonical purchase event for each transaction.') AS
SELECT
  transaction.transaction_id,
  transaction.purchase_date,
  transaction.canonical_purchase_event_id AS event_id,
  item.item_offset,
  item.product_id,
  item.item_name,
  item.item_brand,
  item.item_category,
  item.item_variant,
  item.quantity,
  item.price_local,
  item.price_usd,
  item.item_revenue_usd,
  item.user_pseudo_id,
  transaction.customer_id,
  transaction.customer_key_type
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions` AS transaction
JOIN `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events` AS item
  ON item.event_id = transaction.canonical_purchase_event_id
WHERE item.event_name = 'purchase';
