# Zippto Night Owl — SQL Analytics Results

**Database:** `data/processed/zippto_analytics.db` (SQLite, `PRAGMA foreign_keys = ON`, 0 FK violations)  
**Source Verification:** `reports/final_cleaning_verification.md` — **PASS (8 / 8 checks verified)**  
**Definitions:** Night = `00:00–04:00 IST` | Launch cutoff = `2026-09-28 00:00:00+05:30` | Delivered orders only | Refunds attributed to parent orders | All 896 store-nights included from `store_night_calendar`.  
**Dashboard status:** Not built yet (awaiting review).

---

## Database Tables Loaded

| Table | Rows |
| :--- | ---: |
| `customers` | 42,000 |
| `experiment_assignment` | 42,000 |
| `riders` | 240 |
| `stores` | 28 |
| `cost_rider_by_hour` | 24 |
| `cost_parameters` | 1 |
| `orders_delivered` | 316,981 |
| `orders_cancelled` | 8,661 |
| `refunds` | 10,005 |
| `store_night_calendar` | 896 |
| `cleaning_audit_summary` | 10 |
| `duplicate_audit_matrix` | 6 |

---

## Question 1: How many delivered orders are there after cleaning (all 16 weeks)?

- **SQL file:** `sql/q01_delivered_orders.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match)**

### SQL Query
```sql
-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS total_delivered_orders,
    MIN(order_date_ist) AS min_order_date_ist,
    MAX(order_date_ist) AS max_order_date_ist
FROM orders_delivered;
```

### Result
| total_delivered_orders | min_order_date_ist | max_order_date_ist |
| ---: | :--- | :--- |
| 316,981 | 2026-08-03 | 2026-11-22 |

### Explanation
After deduplication, test-row removal, cancellation separation, and refund separation, **316,981** delivered orders remain across the full 16-week period (`2026-08-03` to `2026-11-22` IST).

## Question 2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

- **SQL file:** `sql/q02_net_gmv_by_city.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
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
```

### Result
| city_rank | city | delivered_orders | gross_gmv_inr | refunded_gmv_inr | net_gmv_inr |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 1 | Bengaluru | 58,749 | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
| 2 | Mumbai | 53,326 | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
| 3 | Gurugram | 31,009 | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
| 4 | Hyderabad | 30,642 | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

### Explanation
**Bengaluru** ranks #1 in post-launch Net GMV at **INR 32,123,771.74**, followed by **Mumbai** (**INR 29,164,027.49**), **Gurugram** (**INR 17,017,372.66**), and **Hyderabad** (**INR 16,815,852.52**). Refunds are attributed via `parent_order_id`.

## Question 3: What share of orders since launch are night orders (%)?

- **SQL file:** `sql/q03_night_order_share.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
-- Q3: What share of orders since launch are night orders (%)?
-- Night = 00:00 to 04:00 IST (order_hour_ist IN (0, 1, 2, 3)).
SELECT
    SUM(CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN order_hour_ist NOT BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS day_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(
        100.0 * SUM(CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS night_order_share_pct
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30';
```

### Result
| night_orders | day_orders | total_orders_since_launch | night_order_share_pct |
| ---: | ---: | ---: | ---: |
| 29,343 | 144,383 | 173,726 | 16.89 |

### Explanation
Night orders (`00:00–04:00 IST`) account for **16.89%** of delivered orders since launch (29,343 of 173,726).

## Question 4: What is the average order value (GMV) of night orders and of day orders since launch?

- **SQL file:** `sql/q04_aov_night_vs_day.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(AVG(gmv), 2) AS avg_order_value_inr
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
```

### Result
| day_part | delivered_orders | total_gmv_inr | avg_order_value_inr |
| :--- | ---: | ---: | ---: |
| night | 29,343 | 13,940,154.26 | 475.08 |
| day | 144,383 | 83,063,651.18 | 575.30 |

### Explanation
Night AOV is **INR 475.08** vs. day AOV of **INR 575.30** (difference: **INR -100.22**).

## Question 5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

- **SQL file:** `sql/q05_on_time_pct.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
-- Q5: What is the on-time % (delivered within the promised minutes) for night and day orders since launch?
SELECT
    CASE WHEN order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes
FROM orders_delivered
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
```

### Result
| day_part | delivered_orders | on_time_orders | on_time_pct | avg_delivered_minutes | avg_promised_minutes |
| :--- | ---: | ---: | ---: | ---: | ---: |
| night | 29,343 | 23,566 | 80.31 | 12.51 | 15.00 |
| day | 144,383 | 96,136 | 66.58 | 9.12 | 10.00 |

### Explanation
Night orders achieve **80.31%** on-time delivery (against a 15-minute promise) compared with **66.58%** for day orders (against a 10-minute promise).

## Question 6: What is the contribution margin per order for night and for day orders since launch (including store-nights with no orders)?

- **SQL file:** `sql/q06_contribution_margin_per_order.sql`
- **Cross-validation vs. Pandas:** **PASS (all 3 formulas match within rounding)**

### SQL Query
```sql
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
```

### Result
| day_part | delivered_orders | avg_net_revenue_inr | avg_rider_cost_inr | avg_packaging_cost_inr | total_night_store_cost_inr | avg_night_store_cost_inr | cm_per_order_strict_inr | cm_per_order_margin_refund_adj_inr | cm_per_order_full_refund_adj_inr |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| night | 29,343 | 113.71 | 58.00 | 7.00 | 2,060,800.00 | 70.23 | -21.52 | -24.36 | -34.44 |
| day | 144,383 | 138.99 | 34.81 | 7.00 | 0.00 | 0.00 | 97.17 | 94.88 | 86.76 |

### Explanation
Using the literal `cost_sheet.json` formula (including all 896 store-nights = INR 2,060,800.00), night CM/order is **INR -21.52** vs. day CM/order of **INR +97.17**. Both refund-adjusted sensitivities (22% margin on refunded GMV, and 100% refunded GMV deducted) are shown transparently side-by-side.

## Question 7: Which city has the most negative contribution margin per night order?

- **SQL file:** `sql/q07_most_negative_city_night_cm.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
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
```

### Result
| worst_city_rank | city | night_orders | store_nights | avg_night_store_cost_inr | cm_per_night_order_strict_inr | cm_per_night_order_margin_refund_adj_inr | cm_per_night_order_full_refund_adj_inr |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Hyderabad | 5,061 | 224 | 101.80 | -52.14 | -54.67 | -63.64 |
| 2 | Gurugram | 5,239 | 224 | 98.34 | -50.65 | -53.49 | -63.53 |
| 3 | Mumbai | 8,973 | 224 | 57.42 | -9.41 | -12.34 | -22.73 |
| 4 | Bengaluru | 10,070 | 224 | 51.16 | -1.77 | -4.69 | -15.06 |

### Explanation
**Hyderabad** has the most negative contribution margin per night order at **INR -52.14** strict (margin-refund-adjusted: **INR -54.67**; full-refund-adjusted: **INR -63.64**), primarily driven by lower order density spreading the fixed INR 2,300/night store cost across fewer orders (avg **INR 101.80**/order).

## Question 8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

- **SQL file:** `sql/q08_night_repeat_rate.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
-- Q8: Night repeat rate — of customers with at least one night order since launch,
-- what % placed 2 or more?
WITH night_orders_per_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_delivered
    WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
      AND order_hour_ist BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(
        100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS night_repeat_rate_pct
FROM night_orders_per_customer;
```

### Result
| total_night_customers | repeat_night_customers | night_repeat_rate_pct |
| ---: | ---: | ---: |
| 8,968 | 7,687 | 85.72 |

### Explanation
Of **8,968** customers who placed at least one night order since launch, **7,687** placed 2 or more — a night repeat rate of **85.72%**.

## Question 9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

- **SQL file:** `sql/q09_refund_rate.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
-- Refunds are linked via parent_order_id so night/day and launch-date attribution
-- strictly use the PARENT order timestamp (avoiding the +6h refund timestamp lag).
SELECT
    CASE WHEN o.order_hour_ist BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END) AS refunded_orders_count,
    ROUND(SUM(o.gmv), 2) AS total_gmv_inr,
    ROUND(SUM(ABS(COALESCE(r.gmv, 0.0))), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(ABS(COALESCE(r.gmv, 0.0))) / SUM(o.gmv), 2) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_orders_pct
FROM orders_delivered AS o
LEFT JOIN refunds AS r
    ON o.order_id = r.parent_order_id
WHERE o.created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY day_part
ORDER BY day_part DESC;
```

### Result
| day_part | delivered_orders | refunded_orders_count | total_gmv_inr | refunded_gmv_inr | refund_rate_gmv_pct | refund_rate_orders_pct |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| night | 29,343 | 1,357 | 13,940,154.26 | 378,998.28 | 2.72 | 4.62 |
| day | 144,383 | 4,320 | 83,063,651.18 | 1,503,782.75 | 1.81 | 2.99 |

### Explanation
Refund rate (% of GMV, attributed strictly via parent order timestamps) is **2.72%** for night orders vs. **1.81%** for day orders.

## Question 10: How many duplicate order rows did you remove?

- **SQL file:** `sql/q10_duplicate_rows_removed.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match to cleaning_audit.json)**

### SQL Query
```sql
-- Q10: How many duplicate order rows did you remove?
-- Queried dynamically from audit tables populated from cleaning_audit.json (no hardcoding).
SELECT
    bucket,
    exact_duplicates,
    non_exact_duplicates,
    total_duplicates
FROM duplicate_audit_matrix
UNION ALL
SELECT
    'TOTAL_ALL_BUCKETS' AS bucket,
    SUM(exact_duplicates) AS exact_duplicates,
    SUM(non_exact_duplicates) AS non_exact_duplicates,
    SUM(total_duplicates) AS total_duplicates
FROM duplicate_audit_matrix;
```

### Result
| bucket | exact_duplicates | non_exact_duplicates | total_duplicates |
| :--- | ---: | ---: | ---: |
| DELIVERED_non_test | 1,048 | 2,413 | 3,461 |
| DELIVERED_test | 5 | 11 | 16 |
| CANCELLED_non_test | 37 | 64 | 101 |
| CANCELLED_test | 1 | 0 | 1 |
| REFUNDED_non_test | 42 | 81 | 123 |
| REFUNDED_test | 0 | 0 | 0 |
| TOTAL_ALL_BUCKETS | 1,133 | 2,569 | 3,702 |

### Explanation
**3,702** total duplicate rows were removed with zero double-counting (**1,133** exact duplicates + **2,569** non-exact duplicate `order_id` rows). Sub-buckets are displayed so narrower definitions remain transparent (e.g., `3,461` delivered non-test duplicates only).

## Question 11: How many raw rows have timestamps stamped in UTC?

- **SQL file:** `sql/q11_raw_utc_rows.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match; parts sum with diff=0)**

### SQL Query
```sql
-- Q11: How many raw rows have timestamps stamped in UTC?
-- Queried dynamically from cleaning_audit_summary + verified cleaned tables (no hardcoding).
SELECT
    metric_name,
    metric_value,
    description
FROM cleaning_audit_summary
WHERE metric_name IN (
    'raw_utc_rows',
    'utc_removed_exact_duplicates',
    'utc_removed_non_exact_duplicates',
    'utc_kept_orders_delivered',
    'utc_kept_refunds',
    'utc_kept_orders_cancelled',
    'utc_kept_excluded_test'
)
ORDER BY metric_value DESC;
```

### Result
| metric_name | metric_value | description |
| :--- | ---: | :--- |
| raw_utc_rows | 102,224 | Total originally UTC-stamped ('Z') raw rows in data/raw/orders.csv |
| utc_kept_orders_delivered | 94,603 | UTC-stamped rows converted to IST and kept in orders_delivered |
| utc_kept_refunds | 2,932 | UTC-stamped rows converted to IST and kept in refunds |
| utc_kept_orders_cancelled | 2,583 | UTC-stamped rows converted to IST and kept in orders_cancelled |
| utc_removed_non_exact_duplicates | 1,677 | UTC-stamped raw rows removed as non-exact duplicate order_ids (Step 4) |
| utc_kept_excluded_test | 249 | UTC-stamped rows converted to IST and isolated in orders_excluded_test |
| utc_removed_exact_duplicates | 180 | UTC-stamped raw rows removed as exact duplicates (Step 1) |

### Explanation
**102,224** raw rows in `data/raw/orders.csv` carried UTC (`'Z'`) timestamps (`100%` of `legacy_pos` rows). Every single row is reconciled across removed duplicates and the four cleaned/audit tables.

## Question 12: Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?

- **SQL file:** `sql/q12_experiment_night_orders_lift.sql`
- **Cross-validation vs. Pandas:** **PASS (exact match within rounding)**

### SQL Query
```sql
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
```

### Result
| experiment_group | assigned_users | total_night_orders | users_with_night_order | night_orders_per_assigned_user | pct_lift_vs_control |
| :--- | ---: | ---: | ---: | ---: | ---: |
| free_delivery | 21,098 | 15,754 | 4,542 | 0.7467 | 14.85 |
| control | 20,902 | 13,589 | 4,426 | 0.6501 | 0.00 |

### Explanation
Using all assigned users as denominator (`21,098` free delivery vs. `20,902` control, incl. 0-order users), free-delivery users placed **0.7467** night orders/user vs. **0.6501** for control — a **+14.85%** lift.

