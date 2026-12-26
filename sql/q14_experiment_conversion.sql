-- Q14: Experiment Night Conversion, Orders per Assigned User, and Night AOV (since 2026-09-28)
-- Includes ALL assigned users in experiment_assignment (incl. zero-order users) as denominator.
-- Refunds aggregated by parent_order_id before joining for future-proof join safety.
WITH refunds_agg AS (
    SELECT
        parent_order_id,
        SUM(gmv) AS refund_gmv_negative
    FROM refunds
    GROUP BY parent_order_id
),
user_night AS (
    SELECT
        o.customer_id,
        COUNT(*) AS night_orders,
        SUM(o.gmv) AS night_gmv,
        SUM(o.gmv + COALESCE(r.refund_gmv_negative, 0.0)) AS night_net_gmv,
        SUM(o.delivery_fee) AS night_delivery_fee,
        SUM(o.discount) AS night_discount
    FROM orders_delivered AS o
    LEFT JOIN refunds_agg AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND o.order_hour_ist BETWEEN 0 AND 3
    GROUP BY o.customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN COALESCE(u.night_orders, 0) > 0 THEN 1 ELSE 0 END) AS users_with_night_order,
    ROUND(100.0 * SUM(CASE WHEN COALESCE(u.night_orders, 0) > 0 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_conversion_rate_pct,
    SUM(COALESCE(u.night_orders, 0)) AS total_night_orders,
    ROUND(1.0 * SUM(COALESCE(u.night_orders, 0)) / COUNT(*), 6) AS night_orders_per_assigned_user,
    ROUND(SUM(COALESCE(u.night_gmv, 0.0)), 2) AS total_night_gmv_inr,
    ROUND(SUM(COALESCE(u.night_gmv, 0.0)) / SUM(COALESCE(u.night_orders, 0)), 2) AS night_aov_inr,
    ROUND(SUM(COALESCE(u.night_net_gmv, 0.0)) / SUM(COALESCE(u.night_orders, 0)), 2) AS night_net_aov_inr,
    ROUND(SUM(COALESCE(u.night_delivery_fee, 0.0)) / SUM(COALESCE(u.night_orders, 0)), 2) AS avg_delivery_fee_per_night_order_inr,
    ROUND(SUM(COALESCE(u.night_discount, 0.0)) / SUM(COALESCE(u.night_orders, 0)), 2) AS avg_discount_per_night_order_inr
FROM experiment_assignment AS e
LEFT JOIN user_night AS u
    ON e.customer_id = u.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;
