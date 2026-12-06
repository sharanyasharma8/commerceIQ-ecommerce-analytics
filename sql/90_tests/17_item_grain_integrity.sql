-- Validate uniqueness of the item position key and item-row count preservation.
WITH duplicates AS (
  SELECT COUNT(*) AS duplicate_event_item_keys
  FROM (
    SELECT event_id, item_offset
    FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events\`
    GROUP BY event_id, item_offset
    HAVING COUNT(*) > 1
  )
),
source_count AS (
  SELECT SUM(item_count) AS expected_item_rows
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
),
item_count AS (
  SELECT COUNT(*) AS staged_item_rows
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events\`
)
SELECT
  duplicates.duplicate_event_item_keys,
  source_count.expected_item_rows,
  item_count.staged_item_rows,
  IF(duplicates.duplicate_event_item_keys = 0
     AND COALESCE(source_count.expected_item_rows, 0) = item_count.staged_item_rows,
     'PASS', 'FAIL') AS status
FROM duplicates CROSS JOIN source_count CROSS JOIN item_count;
