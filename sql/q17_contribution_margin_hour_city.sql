-- Q17: Contribution Margin by Night Hour, by City & Night Hour, and by City (All Night Orders)
-- Primary formula follows data/raw/cost_sheet.json verbatim:
--   Net revenue = gross_margin_on_goods * (gmv - discount) + delivery_fee
--   CM (strict) = Net revenue - rider_cost_per_order - packaging_cost_per_order - allocated_store_cost_per_order
--
-- Fixed night store cost (INR 2,300 per night-enabled store per night since 2026-09-28 IST)
-- is taken from store_night_calendar (all 896 store-nights, incl. any zero-order store-nights)
-- and allocated per order inside each (store_id, night_date_ist) to prevent join duplication.
-- Alternative refund treatments are provided alongside as sensitivity columns only.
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
store_night_alloc AS (
    SELECT
        store_id,
        city,
        night_date_ist,
        night_order_count,
        night_store_cost_inr,
        CASE
            WHEN night_order_count > 0 THEN 1.0 * night_store_cost_inr / night_order_count
            ELSE 0.0
        END AS allocated_store_cost_per_order
    FROM store_night_calendar
),
zero_order_unalloc AS (
    SELECT
        COALESCE(SUM(night_store_cost_inr), 0.0) AS zero_order_cost_inr,
        COUNT(*) AS zero_order_store_nights
    FROM store_night_calendar
    WHERE night_order_count = 0
),
order_level AS (
    SELECT
        o.order_id,
        o.city,
        o.order_hour_ist,
        o.gmv,
        o.discount,
        o.delivery_fee,
        COALESCE(r.refund_gmv_negative, 0.0) AS refund_gmv_negative,
        rc.rider_cost_per_order,
        p.packaging_cost_per_order,
        sna.allocated_store_cost_per_order,
        (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_rev_strict,
        (p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.refund_gmv_negative, 0.0)) + o.delivery_fee) AS net_rev_margin_refund_adj
    FROM orders_delivered AS o
    INNER JOIN cost_rider_by_hour AS rc
        ON o.order_hour_ist = rc.hour
    INNER JOIN store_night_alloc AS sna
        ON o.store_id = sna.store_id
       AND o.order_date_ist = sna.night_date_ist
    CROSS JOIN params AS p
    LEFT JOIN refunds_agg AS r
        ON o.order_id = r.parent_order_id
    WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND o.order_hour_ist BETWEEN 0 AND 3
),
by_hour AS (
    SELECT
        'HOUR' AS grain,
        'ALL' AS city,
        CAST(order_hour_ist AS TEXT) AS hour_ist,
        COUNT(*) AS night_orders,
        SUM(net_rev_strict) AS total_net_rev_strict,
        SUM(net_rev_margin_refund_adj) AS total_net_rev_m_adj,
        SUM(refund_gmv_negative) AS total_refund_neg,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost_per_order) AS total_pkg_cost,
        SUM(allocated_store_cost_per_order) AS total_store_cost
    FROM order_level
    GROUP BY order_hour_ist
),
by_city_hour AS (
    SELECT
        'CITY_HOUR' AS grain,
        city,
        CAST(order_hour_ist AS TEXT) AS hour_ist,
        COUNT(*) AS night_orders,
        SUM(net_rev_strict) AS total_net_rev_strict,
        SUM(net_rev_margin_refund_adj) AS total_net_rev_m_adj,
        SUM(refund_gmv_negative) AS total_refund_neg,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost_per_order) AS total_pkg_cost,
        SUM(allocated_store_cost_per_order) AS total_store_cost
    FROM order_level
    GROUP BY city, order_hour_ist
),
by_city AS (
    SELECT
        'CITY_ALL_NIGHT' AS grain,
        city,
        'ALL' AS hour_ist,
        COUNT(*) AS night_orders,
        SUM(net_rev_strict) AS total_net_rev_strict,
        SUM(net_rev_margin_refund_adj) AS total_net_rev_m_adj,
        SUM(refund_gmv_negative) AS total_refund_neg,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost_per_order) AS total_pkg_cost,
        SUM(allocated_store_cost_per_order) AS total_store_cost
    FROM order_level
    GROUP BY city
),
total_night AS (
    SELECT
        'TOTAL_NIGHT' AS grain,
        'ALL' AS city,
        'ALL' AS hour_ist,
        COUNT(*) AS night_orders,
        SUM(net_rev_strict) AS total_net_rev_strict,
        SUM(net_rev_margin_refund_adj) AS total_net_rev_m_adj,
        SUM(refund_gmv_negative) AS total_refund_neg,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost_per_order) AS total_pkg_cost,
        SUM(allocated_store_cost_per_order) + (SELECT zero_order_cost_inr FROM zero_order_unalloc) AS total_store_cost
    FROM order_level
),
combined AS (
    SELECT * FROM by_hour
    UNION ALL SELECT * FROM by_city_hour
    UNION ALL SELECT * FROM by_city
    UNION ALL SELECT * FROM total_night
)
SELECT
    grain,
    city,
    hour_ist,
    night_orders,
    ROUND(total_net_rev_strict, 2) AS total_net_rev_strict_inr,
    ROUND(total_rider_cost, 2) AS total_rider_cost_inr,
    ROUND(total_pkg_cost, 2) AS total_pkg_cost_inr,
    ROUND(total_store_cost, 2) AS total_allocated_store_cost_inr,
    ROUND(total_store_cost / night_orders, 2) AS avg_store_cost_per_order_inr,
    ROUND(total_net_rev_strict - total_rider_cost - total_pkg_cost - total_store_cost, 2) AS total_cm_strict_inr,
    ROUND((total_net_rev_strict - total_rider_cost - total_pkg_cost - total_store_cost) / night_orders, 2) AS cm_per_order_strict_inr,
    ROUND((total_net_rev_m_adj - total_rider_cost - total_pkg_cost - total_store_cost) / night_orders, 2) AS cm_per_order_margin_refund_adj_inr,
    ROUND((total_net_rev_strict + total_refund_neg - total_rider_cost - total_pkg_cost - total_store_cost) / night_orders, 2) AS cm_per_order_full_refund_adj_inr
FROM combined
ORDER BY
    CASE grain
        WHEN 'HOUR' THEN 1
        WHEN 'CITY_HOUR' THEN 2
        WHEN 'CITY_ALL_NIGHT' THEN 3
        ELSE 4
    END,
    city,
    hour_ist;
