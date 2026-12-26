-- Q7: Which city has the most negative contribution margin per night order?
-- Fixed night store costs come from store_night_calendar (all night-enabled store-nights
-- including zero-order nights) grouped by city.
WITH params AS (
    SELECT
        gross_margin_on_goods,
        packaging_cost_per_order
    FROM cost_parameters
    WHERE id = 1
),
city_night_store_cost AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(night_store_cost_inr) AS total_night_store_cost_inr
    FROM store_night_calendar
    GROUP BY city
),
city_night_orders AS (
    SELECT
        o.city,
        COUNT(*) AS night_orders,
        SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS total_net_revenue_inr,
        SUM(p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.gmv, 0.0)) + o.delivery_fee) AS total_net_rev_refund_margin_adj_inr,
        SUM(COALESCE(r.gmv, 0.0)) AS total_refund_gmv_negative_inr,
        SUM(rc.rider_cost_per_order) AS total_rider_cost_inr,
        SUM(p.packaging_cost_per_order) AS total_packaging_cost_inr
    FROM orders_delivered AS o
    INNER JOIN cost_rider_by_hour AS rc
        ON o.order_hour_ist = rc.hour
    CROSS JOIN params AS p
    LEFT JOIN refunds AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND o.order_hour_ist BETWEEN 0 AND 3
    GROUP BY o.city
)
SELECT
    RANK() OVER (
        ORDER BY (o.total_net_revenue_inr - o.total_rider_cost_inr - o.total_packaging_cost_inr - sc.total_night_store_cost_inr) / o.night_orders ASC
    ) AS worst_city_rank,
    o.city,
    o.night_orders,
    sc.store_nights,
    ROUND(sc.total_night_store_cost_inr / o.night_orders, 2) AS avg_night_store_cost_inr,
    ROUND(
        (o.total_net_revenue_inr - o.total_rider_cost_inr - o.total_packaging_cost_inr - sc.total_night_store_cost_inr) / o.night_orders,
        2
    ) AS cm_per_night_order_strict_inr,
    ROUND(
        (o.total_net_rev_refund_margin_adj_inr - o.total_rider_cost_inr - o.total_packaging_cost_inr - sc.total_night_store_cost_inr) / o.night_orders,
        2
    ) AS cm_per_night_order_margin_refund_adj_inr,
    ROUND(
        (o.total_net_revenue_inr + o.total_refund_gmv_negative_inr - o.total_rider_cost_inr - o.total_packaging_cost_inr - sc.total_night_store_cost_inr) / o.night_orders,
        2
    ) AS cm_per_night_order_full_refund_adj_inr
FROM city_night_orders AS o
INNER JOIN city_night_store_cost AS sc
    ON o.city = sc.city
ORDER BY cm_per_night_order_strict_inr ASC;
