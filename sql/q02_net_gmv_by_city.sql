-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- Note: refunds.gmv is stored as a negative value and joined to its parent delivered order
-- so launch-date attribution strictly follows the parent order timestamp (IST).
WITH order_refunds AS (
    SELECT
        o.city,
        o.gmv AS order_gmv,
        COALESCE(r.gmv, 0.0) AS refund_gmv_negative
    FROM orders_delivered AS o
    LEFT JOIN refunds AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
)
SELECT
    RANK() OVER (ORDER BY SUM(order_gmv + refund_gmv_negative) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(order_gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(ABS(refund_gmv_negative)), 2) AS refunded_gmv_inr,
    ROUND(SUM(order_gmv + refund_gmv_negative), 2) AS net_gmv_inr
FROM order_refunds
GROUP BY city
ORDER BY city_rank;
