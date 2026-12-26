-- Q12: Experiment — how many night orders per assigned user did the free-delivery group
-- and the control group place since launch, and what is the % lift?
-- Denominator MUST include ALL assigned users in experiment_assignment (incl. 0-order users).
WITH user_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND order_hour_ist BETWEEN 0 AND 3
    GROUP BY customer_id
),
group_stats AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(u.night_orders, 0)) AS total_night_orders,
        1.0 * SUM(COALESCE(u.night_orders, 0)) / COUNT(*) AS night_orders_per_assigned_user,
        SUM(CASE WHEN COALESCE(u.night_orders, 0) > 0 THEN 1 ELSE 0 END) AS users_with_night_order
    FROM experiment_assignment AS e
    LEFT JOIN user_night_orders AS u
        ON e.customer_id = u.customer_id
    GROUP BY e.experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    g.users_with_night_order,
    ROUND(g.night_orders_per_assigned_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        CASE
            WHEN g.experiment_group = 'free_delivery' THEN
                100.0 * (
                    g.night_orders_per_assigned_user
                    - (SELECT night_orders_per_assigned_user FROM group_stats WHERE experiment_group = 'control')
                ) / (SELECT night_orders_per_assigned_user FROM group_stats WHERE experiment_group = 'control')
            ELSE 0.0
        END,
        2
    ) AS pct_lift_vs_control
FROM group_stats AS g
ORDER BY g.experiment_group DESC;
