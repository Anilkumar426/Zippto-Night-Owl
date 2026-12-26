-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS total_delivered_orders,
    MIN(order_date_ist) AS min_order_date_ist,
    MAX(order_date_ist) AS max_order_date_ist
FROM orders_delivered;
