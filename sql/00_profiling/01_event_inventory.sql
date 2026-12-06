-- Event names, counts, user coverage, and observed date bounds.
-- Suffix predicate limits the scan to the documented three-month source window.
SELECT
  event_name,
  COUNT(*) AS event_count,
  COUNT(DISTINCT user_pseudo_id) AS pseudonymous_users,
  COUNT(DISTINCT event_date) AS active_dates,
  MIN(SAFE.PARSE_DATE('%Y%m%d', event_date)) AS first_event_date,
  MAX(SAFE.PARSE_DATE('%Y%m%d', event_date)) AS last_event_date
FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*\`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY event_name
ORDER BY event_count DESC;
