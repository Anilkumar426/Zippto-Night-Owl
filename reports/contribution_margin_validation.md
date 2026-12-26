# Zippto Night Owl — Contribution Margin Validation (M2 Hour & City Breakdown)

**SQL Query:** `sql/q17_contribution_margin_hour_city.sql`  
**Database:** `data/processed/zippto_analytics.db`  
**Overall Validation Verdict:** **PASS (10 / 10 checks passed)**  
**Existing SQL files / reports modified:** **None**  
**Dashboard built:** **No**

---

## 1. Primary Formula & Refund Treatment Decision (From Actual Project Files)

### Verbatim Source Definitions
- **`data/raw/cost_sheet.json`:**
  - `gross_margin_on_goods`: `0.22` (22%)
  - `packaging_cost_per_order`: `7.0`
  - `night_store_cost_per_store_per_night_inr`: `2300.0`
  - `notes`: *"Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."*
- **`questions.md`:**
  - **Q2:** explicitly specifies *"net GMV (GMV minus refunds)"*.
  - **Q6:** specifies *"net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders"* — **does not** specify subtracting refunds from contribution margin.
  - **Q9:** explicitly specifies *"refund rate (refunded GMV as % of GMV)"*.
- **Refund record check (`refunds_cleaned.csv`):** `discount = 0.0` and `delivery_fee = 0.0` on all `10,005` refund rows; only `gmv` is negative (partial/full refunds of 20%–100% of parent GMV, median 60%).

### Decision (No Unstated Assumptions)
- **Primary Contribution Margin Formula (matches `cost_sheet.json` literally):**
  - `net_revenue_strict = 0.22 × (gmv − discount) + delivery_fee`
  - `cm_strict = net_revenue_strict − rider_cost_per_order − 7.0 − allocated_night_store_cost`
- **Alternative Refund Treatments (kept strictly as sensitivity columns):**
  1. **Sensitivity A (`margin_refund_adj`):** Applies the 22% margin after deducting refunded GMV: `0.22 × (gmv − discount + refund_gmv_negative) + delivery_fee − costs`. *(Appropriate if refunded goods are returned/recovered and Zippto loses only its 22% commission/margin.)*
  2. **Sensitivity B (`full_refund_adj`):** Deducts 100% of refunded GMV: `cm_strict + refund_gmv_negative`. *(Conservative worst case where Zippto absorbs 100% of refunded grocery value with zero vendor recovery.)*

---

## 2. Hour-Wise Contribution Margin (`00:00–03:59 IST`, All Cities)

*(Order-weighted store-night cost allocation per `cost_sheet.json`: each order gets `INR 2,300 / night_order_count` of its store-night.)*

| city | hour_ist | night_orders | total_net_rev_strict_inr | total_rider_cost_inr | total_pkg_cost_inr | total_allocated_store_cost_inr | avg_store_cost_per_order_inr | total_cm_strict_inr | cm_per_order_strict_inr | cm_per_order_margin_refund_adj_inr | cm_per_order_full_refund_adj_inr |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ALL | 0 | 12,281 | 1,398,222.61 | 712,298.00 | 85,967.00 | 860,804.01 | 70.09 | -260,846.40 | -21.24 | -24.17 | -34.55 |
| ALL | 1 | 8,796 | 995,672.93 | 510,168.00 | 61,572.00 | 616,061.38 | 70.04 | -192,128.45 | -21.84 | -24.41 | -33.52 |
| ALL | 2 | 5,303 | 604,185.41 | 307,574.00 | 37,121.00 | 373,785.71 | 70.49 | -114,295.30 | -21.55 | -24.32 | -34.12 |
| ALL | 3 | 2,963 | 338,500.62 | 171,854.00 | 20,741.00 | 210,148.90 | 70.92 | -64,243.27 | -21.68 | -25.10 | -37.23 |

### Fixed-Cost Allocation Sensitivity (Equal-Hour Split: INR 575 / Store-Hour vs. Order-Weighted)

| IST Hour Window | Night Orders | Order-Weighted Store Cost (INR) | Order-Weighted CM/Order (INR) | Equal-Hour Store Cost (INR) | Equal-Hour CM/Order (INR) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `00:00–00:59` | 12,281 | 860,804.01 | -21.24 | 515,200.00 | +6.90 |
| `01:00–01:59` | 8,796 | 616,061.38 | -21.84 | 515,200.00 | -10.38 |
| `02:00–02:59` | 5,303 | 373,785.71 | -21.55 | 515,200.00 | -48.22 |
| `03:00–03:59` | 2,963 | 210,148.90 | -21.68 | 515,200.00 | -124.64 |

**Crucial operational insight for the CFO:**
- Under `cost_sheet.json`'s **order-weighted** allocation, CM/order appears roughly flat around **`INR −20` to `−23`** across `00:00–03:59 IST` because busiest hours absorb more of the store-night's fixed cost.
- Under an **equal-hour** staffing/operating view (`INR 2,300 / 4 = INR 575/store-hour`), **`00:00–00:59 IST` is actually profitable (`INR +6.90/order`)**, while **`03:00–03:59 IST` bleeds `INR -124.64/order`** — pointing directly to **closing the 02:00–04:00 tail** as a high-ROI lever to test!

---

## 3. City-Wise All-Night Contribution Margin (`CITY_ALL_NIGHT`)

| city | hour_ist | night_orders | total_net_rev_strict_inr | total_rider_cost_inr | total_pkg_cost_inr | total_allocated_store_cost_inr | avg_store_cost_per_order_inr | total_cm_strict_inr | cm_per_order_strict_inr | cm_per_order_margin_refund_adj_inr | cm_per_order_full_refund_adj_inr |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | ALL | 10,070 | 1,151,934.28 | 584,060.00 | 70,490.00 | 515,200.00 | 51.16 | -17,815.72 | -1.77 | -4.69 | -15.06 |
| Gurugram | ALL | 5,239 | 590,355.05 | 303,862.00 | 36,673.00 | 515,200.00 | 98.34 | -265,379.95 | -50.65 | -53.49 | -63.53 |
| Hyderabad | ALL | 5,061 | 580,268.83 | 293,538.00 | 35,427.00 | 515,200.00 | 101.80 | -263,896.17 | -52.14 | -54.67 | -63.64 |
| Mumbai | ALL | 8,973 | 1,014,023.42 | 520,434.00 | 62,811.00 | 515,200.00 | 57.42 | -84,421.58 | -9.41 | -12.34 | -22.73 |

**Total Night Portfolio Check (`TOTAL_NIGHT`):**

| city | hour_ist | night_orders | total_net_rev_strict_inr | total_rider_cost_inr | total_pkg_cost_inr | total_allocated_store_cost_inr | avg_store_cost_per_order_inr | total_cm_strict_inr | cm_per_order_strict_inr | cm_per_order_margin_refund_adj_inr | cm_per_order_full_refund_adj_inr |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ALL | ALL | 29,343 | 3,336,581.57 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | 70.23 | -631,513.43 | -21.52 | -24.36 | -34.44 |

---

## 4. City-Wise × Hour-Wise Contribution Margin (16 Cells)

| city | hour_ist | night_orders | total_net_rev_strict_inr | total_rider_cost_inr | total_pkg_cost_inr | total_allocated_store_cost_inr | avg_store_cost_per_order_inr | total_cm_strict_inr | cm_per_order_strict_inr | cm_per_order_margin_refund_adj_inr | cm_per_order_full_refund_adj_inr |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | 0 | 4,223 | 484,226.64 | 244,934.00 | 29,561.00 | 215,734.71 | 51.09 | -6,003.07 | -1.42 | -4.46 | -15.22 |
| Bengaluru | 1 | 3,025 | 343,520.53 | 175,450.00 | 21,175.00 | 154,937.86 | 51.22 | -8,042.33 | -2.66 | -5.74 | -16.66 |
| Bengaluru | 2 | 1,807 | 207,863.38 | 104,806.00 | 12,649.00 | 92,266.18 | 51.06 | -1,857.80 | -1.03 | -3.42 | -11.88 |
| Bengaluru | 3 | 1,015 | 116,323.73 | 58,870.00 | 7,105.00 | 52,261.25 | 51.49 | -1,912.52 | -1.88 | -4.82 | -15.25 |
| Gurugram | 0 | 2,118 | 238,076.03 | 122,844.00 | 14,826.00 | 208,866.53 | 98.61 | -108,460.50 | -51.21 | -54.18 | -64.71 |
| Gurugram | 1 | 1,589 | 177,990.55 | 92,162.00 | 11,123.00 | 155,269.20 | 97.72 | -80,563.65 | -50.70 | -52.96 | -60.97 |
| Gurugram | 2 | 967 | 109,780.84 | 56,086.00 | 6,769.00 | 95,441.98 | 98.70 | -48,516.14 | -50.17 | -52.46 | -60.56 |
| Gurugram | 3 | 565 | 64,507.63 | 32,770.00 | 3,955.00 | 55,622.29 | 98.45 | -27,839.66 | -49.27 | -54.14 | -71.39 |
| Hyderabad | 0 | 2,133 | 244,671.75 | 123,714.00 | 14,931.00 | 217,288.42 | 101.87 | -111,261.67 | -52.16 | -54.60 | -63.26 |
| Hyderabad | 1 | 1,476 | 168,473.94 | 85,608.00 | 10,332.00 | 150,610.81 | 102.04 | -78,076.87 | -52.90 | -54.98 | -62.38 |
| Hyderabad | 2 | 932 | 107,971.05 | 54,056.00 | 6,524.00 | 94,662.91 | 101.57 | -47,271.86 | -50.72 | -54.24 | -66.72 |
| Hyderabad | 3 | 520 | 59,152.08 | 30,160.00 | 3,640.00 | 52,637.86 | 101.23 | -27,285.78 | -52.47 | -54.86 | -63.31 |
| Mumbai | 0 | 3,807 | 431,248.19 | 220,806.00 | 26,649.00 | 218,914.35 | 57.50 | -35,121.17 | -9.23 | -12.29 | -23.14 |
| Mumbai | 1 | 2,706 | 305,687.90 | 156,948.00 | 18,942.00 | 155,243.50 | 57.37 | -25,445.60 | -9.40 | -11.85 | -20.52 |
| Mumbai | 2 | 1,597 | 178,570.14 | 92,626.00 | 11,179.00 | 91,414.65 | 57.24 | -16,649.50 | -10.43 | -13.47 | -24.26 |
| Mumbai | 3 | 863 | 98,517.19 | 50,054.00 | 6,041.00 | 49,627.50 | 57.51 | -7,205.31 | -8.35 | -12.01 | -25.00 |

---

## 5. Zero-Order Store-Night Verification

- **`store_night_calendar` rows:** `896` (`16` night-enabled stores × `56` nights, `2026-09-28` to `2026-11-22` IST)
- **Non-night-enabled stores mistakenly included:** `0`
- **Zero-order store-nights observed in actual data:** **`0`** (minimum delivered orders on any single store-night = `10`, total delivered night orders = `29,343`)
- **Total fixed night store cost in calendar:** **`INR 2,060,800.00`** (`896 × 2,300.00`)
- **Zero-order protection in SQL (`q17`):** Uses a `zero_order_unalloc` CTE so any future `night_order_count = 0` store-night cost is explicitly preserved in `TOTAL_NIGHT` rather than silently dropped.

---

## 6. Validation Results (PASS / FAIL Summary)

| Validation Check | Result | Evidence |
| :--- | :---: | :--- |
| Complete store-night calendar (16 × 56 = 896) | **PASS** | rows=896, stores=16, nights=56, non_night_enabled=0 |
| Zero-order store-night handling | **PASS** | zero_order_store_nights=0 (min orders/night = 10; calendar cross-join + zero_order_unalloc CTE still protect future zero-order nights) |
| Fixed cost conservation — no join duplication | **PASS** | expected=2,060,800.00, hour_sum=2,060,800.00, city_hour_sum=2,060,800.00, city_sum=2,060,800.00, total=2,060,800.00 |
| Order count conservation across all grains | **PASS** | expected=29,343, hour=29,343, city_hour=29,343, city=29,343 |
| SQL vs Pandas — Hour-wise CM/order | **PASS** | max abs diff = INR 0.0030 |
| SQL vs Pandas — City × Hour CM/order (16 cells) | **PASS** | max abs diff = INR 0.0046 |
| SQL vs Pandas — City all-night CM/order (4 cities) | **PASS** | max abs diff = INR 0.0047 |
| Q17 total night CM/order matches Q6 | **PASS** | Q6=-21.52, Q17=-21.52, diff=+0.0000 |
| Q17 city all-night CM/order matches Q7 (all 4 cities) | **PASS** | max abs diff = INR 0.0000 |
| Refund discount & delivery_fee check | **PASS** | non-zero refund discount=0, delivery_fee=0 |

---

## 7. Remaining Limitations & Unresolved Assumptions

1. **Refund economic ownership is not documented in `cost_sheet.json`:** Whether Zippto bears 0%, 22% margin loss, or 100% of refunded GMV cannot be determined from the raw files — all three figures are therefore reported side by side.
2. **Hour-level fixed cost allocation:** `cost_sheet.json` specifies spreading INR 2,300 across a *store-night's* orders (order-weighted), which hides the extreme unprofitability of the low-volume `03:00–03:59 IST` tail; the equal-hour split sensitivity (`INR 575/store-hour`) is shown explicitly above without replacing the primary formula.
3. **No fixed store cost for daytime operations:** Day CM/order excludes any daytime fixed rent/staffing cost because none is provided in `cost_sheet.json`.
4. **No cost data for cancelled orders:** Only delivered orders are evaluated (per `questions.md`).
5. **No city/hour-level refund recovery rate or vendor chargeback table.**
