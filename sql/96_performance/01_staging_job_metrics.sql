-- Job metrics for baseline and optimised builds and reads.
-- Run in the US region with access to job metadata.
-- Keep the source and date window the same.
SELECT
  job_id,
  creation_time,
  user_email,
  destination_table.table_id AS destination_table,
  cache_hit,
  total_bytes_processed,
  total_bytes_billed,
  total_slot_ms,
  TIMESTAMP_DIFF(end_time, start_time, MILLISECOND) AS execution_ms,
  statement_type,
  LEFT(query, 1200) AS query_excerpt,
  error_result
FROM `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  AND REGEXP_CONTAINS(query, r'commerceiq_staging\.stg_events(_baseline)?')
ORDER BY creation_time DESC
LIMIT 100;
