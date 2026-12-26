-- Q15: Weekly Night Orders per Assigned User (Novelty Effect Check, Weeks 9–16)
-- Includes ALL assigned users in every week's denominator (incl. 0-order users).
WITH group_totals AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
weeks AS (
    SELECT 9 AS week_num UNION ALL SELECT 10 UNION ALL SELECT 11 UNION ALL SELECT 12
    UNION ALL SELECT 13 UNION ALL SELECT 14 UNION ALL SELECT 15 UNION ALL SELECT 16
),
weekly_orders AS (
    SELECT
        CAST((julianday(o.order_date_ist) - julianday('2026-09-28')) / 7 AS INTEGER) + 9 AS week_num,
        e.experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT o.customer_id) AS converting_users
    FROM orders_delivered AS o
    INNER JOIN experiment_assignment AS e
        ON o.customer_id = e.customer_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND o.order_hour_ist BETWEEN 0 AND 3
    GROUP BY week_num, e.experiment_group
),
grid AS (
    SELECT
        w.week_num,
        date('2026-09-28', '+' || ((w.week_num - 9) * 7) || ' days') AS week_start_ist,
        date('2026-09-28', '+' || ((w.week_num - 9) * 7 + 6) || ' days') AS week_end_ist,
        g.experiment_group,
        g.assigned_users,
        COALESCE(wo.night_orders, 0) AS night_orders,
        COALESCE(wo.converting_users, 0) AS converting_users,
        1.0 * COALESCE(wo.night_orders, 0) / g.assigned_users AS orders_per_user
    FROM weeks AS w
    CROSS JOIN group_totals AS g
    LEFT JOIN weekly_orders AS wo
        ON w.week_num = wo.week_num
       AND g.experiment_group = wo.experiment_group
)
SELECT
    g.week_num,
    g.week_start_ist,
    g.week_end_ist,
    g.experiment_group,
    g.assigned_users,
    g.converting_users,
    g.night_orders,
    ROUND(g.orders_per_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        CASE
            WHEN g.experiment_group = 'free_delivery' THEN
                100.0 * (g.orders_per_user - c.orders_per_user) / c.orders_per_user
            ELSE 0.0
        END,
        2
    ) AS pct_lift_vs_control
FROM grid AS g
LEFT JOIN grid AS c
    ON g.week_num = c.week_num
   AND c.experiment_group = 'control'
ORDER BY g.week_num, g.experiment_group DESC;
