-- Q3: What share of orders since launch are night orders (%)?
-- Night = 00:00 to 04:00 IST (order_hour_ist IN (0, 1, 2, 3)).
SELECT
    SUM(CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN order_hour_ist NOT BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS day_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(
        100.0 * SUM(CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS night_order_share_pct
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30';
