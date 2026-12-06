-- Missing identifiers are reported as WARN, not silently imputed.
WITH coverage AS (
  SELECT
    COUNT(*) AS event_rows,
    COUNTIF(user_pseudo_id IS NULL) AS missing_user_pseudo_id,
    COUNTIF(user_id IS NULL) AS missing_user_id,
    COUNTIF(ga_session_id IS NULL) AS missing_ga_session_id,
    COUNTIF(user_pseudo_id IS NULL OR ga_session_id IS NULL) AS missing_complete_session_key
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
)
SELECT
  *,
  SAFE_DIVIDE(missing_user_pseudo_id, event_rows) AS missing_user_pseudo_id_rate,
  SAFE_DIVIDE(missing_complete_session_key, event_rows) AS missing_session_key_rate,
  IF(missing_user_pseudo_id = 0 AND missing_complete_session_key = 0, 'PASS', 'WARN') AS status
FROM coverage;
