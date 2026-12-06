-- Diagnostic only: item revenue is not assumed to equal order-level purchase revenue.
-- Mismatches are REVIEW, not FAIL, because source semantics may differ.
WITH item_totals AS (
  SELECT
    transaction_id,
    COUNT(*) AS purchase_item_rows,
    COUNTIF(item_revenue_usd IS NULL) AS item_rows_missing_revenue,
    SUM(item_revenue_usd) AS item_revenue_usd
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transaction_items\`
  GROUP BY transaction_id
)
SELECT
  txn.transaction_id,
  txn.transaction_revenue_usd AS order_revenue_usd,
  item.item_revenue_usd,
  item.purchase_item_rows,
  item.item_rows_missing_revenue,
  ABS(txn.transaction_revenue_usd - item.item_revenue_usd) AS absolute_difference_usd,
  CASE
    WHEN txn.transaction_revenue_usd IS NULL OR item.item_revenue_usd IS NULL THEN 'UNAVAILABLE'
    WHEN ABS(txn.transaction_revenue_usd - item.item_revenue_usd) > 0.01 THEN 'REVIEW'
    ELSE 'MATCH'
  END AS reconciliation_status
FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\` AS txn
LEFT JOIN item_totals AS item USING (transaction_id)
ORDER BY absolute_difference_usd DESC, txn.transaction_id;
