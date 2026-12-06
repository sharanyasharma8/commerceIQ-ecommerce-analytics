-- Validate RFM uniqueness/cutoff and cohort month offsets, denominators, and rates.
WITH expected_snapshot AS (
  SELECT MAX(event_date) AS snapshot_date
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
),
rfm AS (
  SELECT
    COUNT(*) AS rfm_rows,
    COUNT(DISTINCT customer_id) AS distinct_customer_ids,
    COUNTIF(customer_id IS NULL) AS null_customer_ids,
    COUNTIF(snapshot_date IS NULL) AS null_snapshot_dates,
    COUNTIF(first_purchase_date IS NULL OR last_purchase_date IS NULL) AS null_purchase_dates,
    COUNTIF(first_purchase_date > last_purchase_date) AS invalid_purchase_date_order_rows,
    COUNTIF(recency_days < 0) AS negative_recency_rows,
    COUNTIF(frequency_transactions < 1) AS invalid_frequency_rows,
    COUNTIF(snapshot_date < last_purchase_date) AS snapshot_before_last_purchase_rows,
    COUNTIF(monetary_value_usd < 0 OR average_order_value_usd < 0) AS negative_rfm_financial_rows,
    COUNT(DISTINCT snapshot_date) AS distinct_snapshot_dates,
    COUNTIF(snapshot_date != expected_snapshot.snapshot_date) AS rows_with_wrong_snapshot_date
  FROM \`YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_rfm\`
  CROSS JOIN expected_snapshot
),
cohort AS (
  SELECT
    COUNT(*) AS cohort_rows,
    COUNTIF(cohort_month IS NULL OR activity_month IS NULL) AS null_cohort_dates,
    COUNTIF(cohort_month != DATE_TRUNC(cohort_month, MONTH)
            OR activity_month != DATE_TRUNC(activity_month, MONTH)) AS non_month_start_dates,
    COUNTIF(months_since_first_purchase < 0) AS negative_month_offsets,
    COUNTIF(
      months_since_first_purchase != DATE_DIFF(activity_month, cohort_month, MONTH)
    ) AS inconsistent_month_offsets,
    COUNTIF(cohort_customers <= 0) AS invalid_cohort_denominators,
    COUNTIF(retained_customers > cohort_customers) AS retained_above_cohort_rows,
    COUNTIF(months_since_first_purchase = 0 AND retained_customers != cohort_customers) AS invalid_month_zero_rows,
    COUNTIF(
      retention_rate IS NULL
      OR retention_rate < 0
      OR retention_rate > 1
      OR ABS(retention_rate - SAFE_DIVIDE(
        CAST(retained_customers AS NUMERIC),
        CAST(cohort_customers AS NUMERIC)
      )) > 0.000001
    ) AS invalid_retention_rates
  FROM \`YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts\`
),
cohort_denominators AS (
  SELECT COUNT(*) AS cohorts_with_inconsistent_denominators
  FROM (
    SELECT cohort_month
    FROM \`YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts\`
    GROUP BY cohort_month
    HAVING COUNT(DISTINCT cohort_customers) != 1
  )
)
SELECT
  rfm.*,
  cohort.*,
  cohort_denominators.cohorts_with_inconsistent_denominators,
  IF(
    rfm.rfm_rows = rfm.distinct_customer_ids
    AND rfm.null_customer_ids = 0
    AND rfm.null_snapshot_dates = 0
    AND rfm.null_purchase_dates = 0
    AND rfm.invalid_purchase_date_order_rows = 0
    AND rfm.negative_recency_rows = 0
    AND rfm.invalid_frequency_rows = 0
    AND rfm.snapshot_before_last_purchase_rows = 0
    AND rfm.negative_rfm_financial_rows = 0
    AND rfm.distinct_snapshot_dates <= 1
    AND rfm.rows_with_wrong_snapshot_date = 0,
    'PASS', 'FAIL'
  ) AS rfm_status,
  IF(
    cohort.null_cohort_dates = 0
    AND cohort.non_month_start_dates = 0
    AND cohort.negative_month_offsets = 0
    AND cohort.inconsistent_month_offsets = 0
    AND cohort.invalid_cohort_denominators = 0
    AND cohort.retained_above_cohort_rows = 0
    AND cohort.invalid_month_zero_rows = 0
    AND cohort.invalid_retention_rates = 0
    AND cohort_denominators.cohorts_with_inconsistent_denominators = 0,
    'PASS', 'FAIL'
  ) AS cohort_status
FROM rfm
CROSS JOIN cohort
CROSS JOIN cohort_denominators;
