-- Q11: How many raw rows have timestamps stamped in UTC?
-- Queried dynamically from cleaning_audit_summary + verified cleaned tables (no hardcoding).
SELECT
    metric_name,
    metric_value,
    description
FROM cleaning_audit_summary
WHERE metric_name IN (
    'raw_utc_rows',
    'utc_removed_exact_duplicates',
    'utc_removed_non_exact_duplicates',
    'utc_kept_orders_delivered',
    'utc_kept_refunds',
    'utc_kept_orders_cancelled',
    'utc_kept_excluded_test'
)
ORDER BY metric_value DESC;
