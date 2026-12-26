-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
-- Refunds are linked via parent_order_id so night/day and launch-date attribution
-- strictly use the PARENT order timestamp (avoiding the +6h refund timestamp lag).
SELECT
    CASE WHEN o.order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END) AS refunded_orders_count,
    ROUND(SUM(o.gmv), 2) AS total_gmv_inr,
    ROUND(SUM(ABS(COALESCE(r.gmv, 0.0))), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(ABS(COALESCE(r.gmv, 0.0))) / SUM(o.gmv), 2) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_orders_pct
FROM orders_delivered AS o
LEFT JOIN refunds AS r
    ON o.order_id = r.parent_order_id
WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
