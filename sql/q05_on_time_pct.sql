-- Q5: What is the on-time % (delivered within the promised minutes) for night and day orders since launch?
SELECT
    CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
