-- Q16: Experiment Night Contribution Margin per Assigned User & per Night Order (since 2026-09-28)
-- Fixed night store cost (INR 2,300/store-night from store_night_calendar) is allocated
-- proportionally to each group's orders on that exact (store_id, night_date_ist).
-- Zero-order store-nights are verified in store_night_calendar (0 occurred in this 56-night window;
-- total calendar cost = INR 2,060,800.00 = sum of allocated cost across groups).
-- Reports BOTH variable CM (before fixed store-night cost) and fully allocated CM,
-- plus strict cost_sheet.json and refund-adjusted sensitivities transparently.
WITH params AS (
    SELECT
        gross_margin_on_goods,
        packaging_cost_per_order
    FROM cost_parameters
    WHERE id = 1
),
refunds_agg AS (
    SELECT
        parent_order_id,
        SUM(gmv) AS refund_gmv_negative
    FROM refunds
    GROUP BY parent_order_id
),
store_night_cost AS (
    SELECT
        store_id,
        night_date_ist,
        night_order_count,
        night_store_cost_inr,
        CASE
            WHEN night_order_count > 0 THEN 1.0 * night_store_cost_inr / night_order_count
            ELSE 0.0
        END AS allocated_store_cost_per_order
    FROM store_night_calendar
),
order_cm AS (
    SELECT
        e.experiment_group,
        o.customer_id,
        o.order_id,
        (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_rev_strict,
        (p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.refund_gmv_negative, 0.0)) + o.delivery_fee) AS net_rev_margin_refund_adj,
        COALESCE(r.refund_gmv_negative, 0.0) AS refund_gmv_negative,
        rc.rider_cost_per_order,
        p.packaging_cost_per_order,
        snc.allocated_store_cost_per_order
    FROM orders_delivered AS o
    INNER JOIN experiment_assignment AS e
        ON o.customer_id = e.customer_id
    INNER JOIN cost_rider_by_hour AS rc
        ON o.order_hour_ist = rc.hour
    INNER JOIN store_night_cost AS snc
        ON o.store_id = snc.store_id
       AND o.order_date_ist = snc.night_date_ist
    CROSS JOIN params AS p
    LEFT JOIN refunds_agg AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND o.order_hour_ist BETWEEN 0 AND 3
),
group_users AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
)
SELECT
    gu.experiment_group,
    gu.assigned_users,
    COUNT(oc.order_id) AS night_orders,
    ROUND(SUM(oc.net_rev_strict), 2) AS total_net_revenue_strict_inr,
    ROUND(SUM(oc.allocated_store_cost_per_order), 2) AS allocated_store_night_cost_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order), 2) AS total_var_cm_strict_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order) / COUNT(oc.order_id), 2) AS var_cm_per_night_order_strict_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order) / gu.assigned_users, 4) AS var_cm_per_assigned_user_strict_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order), 2) AS total_full_cm_strict_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / COUNT(oc.order_id), 2) AS full_cm_per_night_order_strict_inr,
    ROUND(SUM(oc.net_rev_strict - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / gu.assigned_users, 4) AS full_cm_per_assigned_user_strict_inr,
    ROUND(SUM(oc.net_rev_margin_refund_adj - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / COUNT(oc.order_id), 2) AS full_cm_per_night_order_margin_refund_adj_inr,
    ROUND(SUM(oc.net_rev_margin_refund_adj - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / gu.assigned_users, 4) AS full_cm_per_assigned_user_margin_refund_adj_inr,
    ROUND(SUM(oc.net_rev_strict + oc.refund_gmv_negative - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / COUNT(oc.order_id), 2) AS full_cm_per_night_order_full_refund_adj_inr,
    ROUND(SUM(oc.net_rev_strict + oc.refund_gmv_negative - oc.rider_cost_per_order - oc.packaging_cost_per_order - oc.allocated_store_cost_per_order) / gu.assigned_users, 4) AS full_cm_per_assigned_user_full_refund_adj_inr
FROM group_users AS gu
LEFT JOIN order_cm AS oc
    ON gu.experiment_group = oc.experiment_group
GROUP BY gu.experiment_group, gu.assigned_users
ORDER BY gu.experiment_group DESC;
