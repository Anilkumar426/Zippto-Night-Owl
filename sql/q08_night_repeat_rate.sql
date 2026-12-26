-- Q8: Night repeat rate — of customers with at least one night order since launch,
-- what % placed 2 or more?
WITH night_orders_per_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND order_hour_ist BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(
        100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS night_repeat_rate_pct
FROM night_orders_per_customer;
