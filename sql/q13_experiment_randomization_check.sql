-- Q13: Experiment Randomization Balance Check
-- Uses available pre-treatment customer characteristics:
--   1) Sample size & city distribution (all 42,000 assigned users)
--   2) Customer tenure in days as of launch date (2026-09-28)
--   3) Pre-launch (2026-08-03 to 2026-09-27) day-order activity & GMV per assigned user
WITH pre_launch_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv
    FROM orders_delivered
    WHERE created_at_ist < '2026-09-28 00:00:00+05:30'
    GROUP BY customer_id
),
user_base AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        c.city,
        (julianday('2026-09-28') - julianday(c.signup_date)) AS tenure_days_at_launch,
        COALESCE(p.pre_orders, 0) AS pre_orders,
        COALESCE(p.pre_gmv, 0.0) AS pre_gmv
    FROM experiment_assignment AS e
    INNER JOIN customers AS c
        ON e.customer_id = c.customer_id
    LEFT JOIN pre_launch_orders AS p
        ON e.customer_id = p.customer_id
)
SELECT
    experiment_group,
    city,
    COUNT(*) AS assigned_users,
    ROUND(AVG(tenure_days_at_launch), 2) AS avg_tenure_days,
    SUM(CASE WHEN pre_orders > 0 THEN 1 ELSE 0 END) AS pre_active_users,
    ROUND(AVG(pre_orders), 4) AS avg_pre_launch_orders_per_user,
    ROUND(AVG(pre_gmv), 2) AS avg_pre_launch_gmv_per_user
FROM user_base
GROUP BY experiment_group, city
ORDER BY city, experiment_group DESC;
