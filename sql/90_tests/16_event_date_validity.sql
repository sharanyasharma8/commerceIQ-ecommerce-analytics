-- Ensure every event date parses and remains within the requested source window.
-- Invalid dates would be excluded from date-based marts and therefore fail.
SELECT
  COUNT(*) AS event_rows,
  COUNTIF(event_date IS NULL) AS invalid_or_null_event_dates,
  COUNTIF(event_date < DATE '2020-11-01' OR event_date > DATE '2021-01-31') AS out_of_window_event_dates,
  IF(
    COUNTIF(event_date IS NULL) = 0
    AND COUNTIF(event_date < DATE '2020-11-01' OR event_date > DATE '2021-01-31') = 0,
    'PASS', 'FAIL'
  ) AS status
FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`;
