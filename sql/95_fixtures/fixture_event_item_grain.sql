-- Regression fixture proving why event revenue must stay at event grain.
CREATE TEMP TABLE fixture_events AS
SELECT
  'event-1' AS event_id,
  CAST(100 AS NUMERIC) AS event_revenue_usd,
  [
    STRUCT('sku-1' AS product_id, 1 AS quantity, CAST(40 AS NUMERIC) AS item_revenue_usd),
    STRUCT('sku-2' AS product_id, 2 AS quantity, CAST(60 AS NUMERIC) AS item_revenue_usd)
  ] AS items
UNION ALL
SELECT
  'event-2',
  CAST(25 AS NUMERIC),
  [STRUCT('sku-3' AS product_id, 1 AS quantity, CAST(25 AS NUMERIC) AS item_revenue_usd)];

ASSERT (SELECT SUM(event_revenue_usd) FROM fixture_events) = 125
  AS 'Event-level total should be 125 before item expansion';
ASSERT (SELECT COUNT(*) FROM fixture_events CROSS JOIN UNNEST(items)) = 3
  AS 'UNNEST should produce exactly three event-item rows';
ASSERT (
  SELECT SUM(event_revenue_usd)
  FROM fixture_events CROSS JOIN UNNEST(items)
) = 225 AS 'Summing event revenue after UNNEST multiplies event-level revenue';
ASSERT (
  SELECT SUM(item.item_revenue_usd)
  FROM fixture_events CROSS JOIN UNNEST(items) AS item
) = 125 AS 'Item revenue must be aggregated from item-level fields';
