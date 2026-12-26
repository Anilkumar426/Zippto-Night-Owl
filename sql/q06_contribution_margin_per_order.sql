-- Q6: Contribution margin per order for night and day orders since launch
-- (net revenue after discounts, minus rider cost, packaging and night store cost,
-- including store-nights with no orders).
--
-- Primary metric follows cost_sheet.json literally:
--   Net revenue = gross_margin_on_goods * (gmv - discount) + delivery_fee
--   Fixed night store cost comes from store_night_calendar (ALL 896 store-nights,
--   including zero-order nights) and applies only to night orders.
-- Two refund sensitivities are also reported transparently (not assumed).
WITH params AS (
    SELECT
        gross_margin_on_goods,
        packaging_cost_per_order
    FROM cost_parameters
    WHERE id = 1
),
night_fixed_cost AS (
    SELECT
        'night' AS day_part,
        SUM(night_store_cost_inr) AS total_night_store_cost_inr
    FROM store_night_calendar
),
order_economics AS (
    SELECT
        CASE WHEN o.order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
        o.gmv,
        o.discount,
        o.delivery_fee,
        COALESCE(r.gmv, 0.0) AS refund_gmv_negative,
        rc.rider_cost_per_order,
        p.packaging_cost_per_order,
        (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_strict,
        (p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.gmv, 0.0)) + o.delivery_fee) AS net_revenue_refund_margin_adj
    FROM orders_delivered AS o
    INNER JOIN cost_rider_by_hour AS rc
        ON o.order_hour_ist = rc.hour
    CROSS JOIN params AS p
    LEFT JOIN refunds AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
),
agg AS (
    SELECT
        day_part,
        COUNT(*) AS delivered_orders,
        SUM(net_revenue_strict) AS total_net_revenue_inr,
        SUM(net_revenue_refund_margin_adj) AS total_net_rev_refund_margin_adj_inr,
        SUM(refund_gmv_negative) AS total_refund_gmv_negative_inr,
        SUM(rider_cost_per_order) AS total_rider_cost_inr,
        SUM(packaging_cost_per_order) AS total_packaging_cost_inr
    FROM order_economics
    GROUP BY day_part
)
SELECT
    a.day_part,
    a.delivered_orders,
    ROUND(a.total_net_revenue_inr / a.delivered_orders, 2) AS avg_net_revenue_inr,
    ROUND(a.total_rider_cost_inr / a.delivered_orders, 2) AS avg_rider_cost_inr,
    ROUND(a.total_packaging_cost_inr / a.delivered_orders, 2) AS avg_packaging_cost_inr,
    ROUND(COALESCE(nf.total_night_store_cost_inr, 0.0), 2) AS total_night_store_cost_inr,
    ROUND(COALESCE(nf.total_night_store_cost_inr, 0.0) / a.delivered_orders, 2) AS avg_night_store_cost_inr,
    ROUND(
        (a.total_net_revenue_inr - a.total_rider_cost_inr - a.total_packaging_cost_inr - COALESCE(nf.total_night_store_cost_inr, 0.0))
        / a.delivered_orders,
        2
    ) AS cm_per_order_strict_inr,
    ROUND(
        (a.total_net_rev_refund_margin_adj_inr - a.total_rider_cost_inr - a.total_packaging_cost_inr - COALESCE(nf.total_night_store_cost_inr, 0.0))
        / a.delivered_orders,
        2
    ) AS cm_per_order_margin_refund_adj_inr,
    ROUND(
        (a.total_net_revenue_inr + a.total_refund_gmv_negative_inr - a.total_rider_cost_inr - a.total_packaging_cost_inr - COALESCE(nf.total_night_store_cost_inr, 0.0))
        / a.delivered_orders,
        2
    ) AS cm_per_order_full_refund_adj_inr
FROM agg AS a
LEFT JOIN night_fixed_cost AS nf
    ON a.day_part = nf.day_part
ORDER BY a.day_part DESC;
