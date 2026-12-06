-- Validate uniqueness of (event_id, item_offset), parent linkage, offset range, and row preservation.
WITH item_integrity AS (
  SELECT
    COUNT(*) AS staged_item_rows,
    COUNTIF(item.event_id IS NULL OR item.item_offset IS NULL) AS null_item_key_rows,
    COUNTIF(parent.event_id IS NULL) AS orphan_item_rows,
    COUNTIF(parent.item_count IS NULL) AS item_rows_with_null_parent_array_length,
    COUNTIF(item.item_offset < 0 OR item.item_offset >= parent.item_count) AS out_of_range_item_offsets
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events\` AS item
  LEFT JOIN \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\` AS parent
    ON item.event_id = parent.event_id
),
duplicate_keys AS (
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
)
SELECT
  item_integrity.*,
  duplicate_keys.duplicate_event_item_keys,
  source_count.expected_item_rows,
  IF(
    duplicate_keys.duplicate_event_item_keys = 0
    AND item_integrity.null_item_key_rows = 0
    AND item_integrity.orphan_item_rows = 0
    AND item_integrity.item_rows_with_null_parent_array_length = 0
    AND item_integrity.out_of_range_item_offsets = 0
    AND COALESCE(source_count.expected_item_rows, 0) = item_integrity.staged_item_rows,
    'PASS', 'FAIL'
  ) AS status
FROM item_integrity
CROSS JOIN duplicate_keys
CROSS JOIN source_count;
