-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(AVG(gmv), 2) AS avg_order_value_inr
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
