# Zippto Night Owl — M4 Experiment Analysis & Refund Join Safety Audit

**Database:** `data/processed/zippto_analytics.db`  
**Post-launch window:** `2026-09-28 00:00:00+05:30` to `2026-11-22 23:59:59+05:30` (8 weeks, W9–W16)  
**Statistical libraries:** `scipy 1.16.1` + `numpy 2.2.6` *(Note: `statsmodels` is not installed in this environment; exact cluster-robust sandwich SEs and Welch/z/chi-square tests were implemented analytically with zero approximations.)*  
**Existing Q1–Q12 files overwritten:** **None**  
**Dashboard built:** **No** (pending review)

---

## 1. Refund Join Safety Verification (Q2, Q6, Q7, Q9)

| Verification Check | Observed Result | Status |
| :--- | :--- | :---: |
| Total rows in `refunds` vs. distinct `parent_order_id` | `10,005` vs. `10,005` | SAFE (1:1) |
| Multi-refund `parent_order_id`s in SQLite `refunds` | `0` (enforced by `UNIQUE` constraint) | SAFE |
| Multi-refund `base_id`s in raw `data/raw/orders.csv` (deduped) | `0` (`10,005` unique refunds → `10,005` unique parents) | SAFE |
| Row expansion on `orders_delivered LEFT JOIN refunds` (all 16 wks) | `316,981` → `316,981` (`diff = 0`) | SAFE |
| Row expansion on `orders_delivered LEFT JOIN refunds` (since launch) | `173,726` → `173,726` (`diff = 0`) | SAFE |

**Conclusion:** **None** of Q2, Q6, Q7, or Q9 overcount GMV, revenue, or order counts. Existing SQL files (`q02`, `q06`, `q07`, `q09`) and `reports/sql_analysis_results.md` remain exact and unchanged — therefore **`q02_corrected.sql`, `q06_corrected.sql`, `q07_corrected.sql`, and `q09_corrected.sql` are NOT required** and were not created. As future-proofing best practice, all new queries (`q14`, `q16`) pre-aggregate `refunds` by `parent_order_id` in a CTE before joining.

---

## 2. Experiment Setup & Manipulation Check

- **SQL:** `sql/q14_experiment_conversion.sql`
- **Treatment verified cleanly on actual `delivery_fee` values (night orders since launch):**

| experiment_group | delivery_fee | orders |
| :--- | ---: | ---: |
| control | 25.00 | 13,589 |
| free_delivery | 0.00 | 15,754 |

- **Interpretation:** `100%` of `free_delivery` night orders paid **`INR 0.00`** delivery fee, `100%` of `control` night orders paid **`INR 25.00`**, and daytime orders paid **`INR 15.00`** in both groups. The treatment executed cleanly with zero contamination on delivery fee.

---

## 3. Randomization Balance Checks (Pre-Treatment)

- **SQL:** `sql/q13_experiment_randomization_check.sql`

| Check | Control (`n = 20,902`) | Free Delivery (`n = 21,098`) | Test Statistic | p-value | Verdict |
| :--- | ---: | ---: | ---: | ---: | :--- |
| **Sample Ratio Mismatch (SRM, 50/50)** | 20,902 (49.77%) | 21,098 (50.23%) | chi2 = 0.9147 (df=1) | 0.3389 | Not significant (p >= 0.05) (No SRM) |
| **City distribution (4 cities)** | see table below | see table below | chi2 = 2.4062 (df=3) | 0.4925 | Not significant (p >= 0.05) (Balanced) |
| **Avg tenure at launch (days)** | 256.57 | 253.62 | t = -2.6180 | 0.0088 | Significant (p < 0.05) (diff = -2.95 d) |
| **Pre-launch day orders / user (W1–W8)** | 3.4141 | 3.4076 | t = -0.2202 | 0.8257 | Not significant (p >= 0.05) (Balanced) |
| **Pre-launch day GMV / user (W1–W8)** | INR 1,972.91 | INR 1,961.78 | t = -0.6223 | 0.5337 | Not significant (p >= 0.05) (Balanced) |

### City Split Verification
| City | Control | Free Delivery | Free Delivery Share |
| :--- | ---: | ---: | ---: |
| Bengaluru | 7,119 | 7,255 | 50.47% |
| Gurugram | 3,798 | 3,729 | 49.54% |
| Hyderabad | 3,731 | 3,727 | 49.97% |
| Mumbai | 6,254 | 6,387 | 50.53% |

**Plain-language conclusion:** SRM, city mix, pre-launch day orders, and pre-launch day GMV are **balanced** (`p >= 0.05`). Average tenure shows a **small statistically significant difference** of `-2.95` days (`253.62` vs. `256.57` days, `p = 0.0088`), which is only ~1.1% in practical magnitude due to the large sample (`n = 42,000`). Pre-launch purchasing behavior is statistically indistinguishable across arms, so randomization is practically sound — controlling for tenure via CUPED/regression is noted as an optional follow-up check.

---

## 4. Main Experiment Outcomes (Since `2026-09-28`, All 42,000 Assigned Users)

- **SQL:** `sql/q14_experiment_conversion.sql` & `sql/q16_experiment_margin.sql`

### 4.1 Raw Group Summary (`q14_experiment_conversion.sql`)
| experiment_group | assigned_users | users_with_night_order | night_conversion_rate_pct | total_night_orders | night_orders_per_assigned_user | total_night_gmv_inr | night_aov_inr | night_net_aov_inr | avg_delivery_fee_per_night_order_inr | avg_discount_per_night_order_inr |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| free_delivery | 21,098 | 4,542 | 21.53 | 15,754 | 0.7467 | 7,491,593.21 | 475.54 | 462.67 | 0.00 | 10.73 |
| control | 20,902 | 4,426 | 21.18 | 13,589 | 0.6501 | 6,448,561.05 | 474.54 | 461.56 | 25.00 | 10.97 |

### 4.2 Contribution Margin Summary (`q16_experiment_margin.sql`)
| experiment_group | assigned_users | night_orders | total_net_revenue_strict_inr | allocated_store_night_cost_inr | total_var_cm_strict_inr | var_cm_per_night_order_strict_inr | var_cm_per_assigned_user_strict_inr | total_full_cm_strict_inr | full_cm_per_night_order_strict_inr | full_cm_per_assigned_user_strict_inr | full_cm_per_night_order_margin_refund_adj_inr | full_cm_per_assigned_user_margin_refund_adj_inr | full_cm_per_night_order_full_refund_adj_inr | full_cm_per_assigned_user_full_refund_adj_inr |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| free_delivery | 21,098 | 15,754 | 1,610,978.58 | 1,105,490.53 | 586,968.58 | 37.26 | 27.82 | -518,521.94 | -32.91 | -24.58 | -35.74 | -26.69 | -45.78 | -34.18 |
| control | 20,902 | 13,589 | 1,725,602.99 | 955,309.47 | 842,317.99 | 61.99 | 40.30 | -112,991.48 | -8.31 | -5.41 | -11.17 | -7.26 | -21.29 | -13.84 |

### 4.3 Hypothesis Tests, % Lift & 95% Confidence Intervals

| Metric | Control | Free Delivery | Abs Diff (T − C) | % Lift vs. Control | 95% CI of Diff | p-value | Statistical Result |
| :--- | ---: | ---: | ---: | ---: | :--- | ---: | :--- |
| Night conversion rate (%) | 21.1750 | 21.5281 | +0.3531 | +1.67% | [-0.4307, +1.1369] | 0.3773 | Not significant (p >= 0.05) |
| Night orders / assigned user | 0.6501 | 0.7467 | +0.0966 | +14.85% | [+0.0670, +0.1262] | 1.66e-10 | Significant (p < 0.001) |
| Night AOV (order-level, cluster SE) | INR 474.5427 | INR 475.5359 | INR +0.9932 | +0.21% | [INR -4.2074, INR +6.1939] | 0.7081 | Not significant (p >= 0.05) |
| Variable CM / assigned user (strict) | INR 40.2984 | INR 27.8211 | INR -12.4774 | -30.96% | [INR -14.1554, INR -10.7993] | < 1e-16 | Significant (p < 0.001) |
| Full alloc CM / assigned user (strict) | INR -5.4058 | INR -24.5768 | INR -19.1711 | -354.64% | [INR -20.5000, INR -17.8421] | < 1e-16 | Significant (p < 0.001) |
| Full alloc CM / user (margin-refund adj) | INR -7.2620 | INR -26.6898 | INR -19.4278 | -267.53% | [INR -20.8073, INR -18.0483] | < 1e-16 | Significant (p < 0.001) |
| Full alloc CM / user (full-refund adj) | INR -13.8434 | INR -34.1813 | INR -20.3380 | -146.92% | [INR -22.2288, INR -18.4472] | < 1e-16 | Significant (p < 0.001) |
| Variable CM / night order (cluster SE) | INR 61.9853 | INR 37.2584 | INR -24.7269 | -39.89% | [INR -25.8683, INR -23.5855] | < 1e-16 | Significant (p < 0.001) |
| Full alloc CM / night order (cluster SE) | INR -8.3149 | INR -32.9137 | INR -24.5987 | -295.84% | [INR -26.1697, INR -23.0278] | < 1e-16 | Significant (p < 0.001) |
| Bonus: Day orders / user (spillover check) | 3.4213 | 3.4539 | +0.0326 | +0.95% | [-0.0260, +0.0912] | 0.2752 | Not significant (p >= 0.05) |

**Non-parametric robustness check (night orders / assigned user):** Mann-Whitney U = `222,638,186`, `p = 0.0160` — **Significant (p < 0.05)**, confirming the Welch's t-test finding even without assuming normality.

### Key Business Insight for the CFO
- **Volume vs. Profit Paradox:** Free night delivery produced a statistically significant **+14.85% lift in night orders per assigned user** (`0.7467` vs. `0.6501`, `p = 1.66e-10`) — driven primarily by higher repeat frequency among night users rather than new-user conversion (`+1.67%`, `p = 0.3773`).
- **Wait — why did profit DROP?!** Each waived **INR 25.00** delivery fee cut **variable contribution margin per night order** from **INR 61.99** (control) to **INR 37.26** (free delivery) — a drop of **INR -24.73/order** (`p = < 1e-16`).
- **Bottom-line incremental profit per assigned user (variable CM, before sunk fixed store cost):** **INR -12.48 / user** (`95% CI: [INR -14.16, INR -10.80]`, `p = < 1e-16`), totaling **INR -263,247.90** across the `21,098` treated users (while total variable CM was **INR 586,968.58** treated vs. **INR 842,317.99** control).
- **Important nuance on full allocated CM:** Because fixed night store cost (`INR 2,300/store-night`) is spread across more total orders inside each store-night, freeing up volume slightly reduces fixed cost per order (`full_cm_per_night_order` improves per order when diluted across control+treatment), **but variable CM per assigned user is the true causal profit metric** because the stores stay open either way.

---

## 5. Weekly Trend & Novelty Effect Check (Weeks 9–16)

- **SQL:** `sql/q15_experiment_weekly_trend.sql`

| Week | Dates (IST) | Control Orders/User | Free Delivery Orders/User | Abs Diff | 95% CI | % Lift | p-value | Sig (α=0.05) |
| :--- | :--- | ---: | ---: | ---: | :--- | ---: | ---: | :---: |
| W9 | `2026-09-28 to 2026-10-04` | 0.0794 | 0.1084 | +0.0290 | [+0.0222, +0.0358] | +36.57% | < 1e-16 | Yes |
| W10 | `2026-10-05 to 2026-10-11` | 0.0789 | 0.1003 | +0.0214 | [+0.0149, +0.0280] | +27.19% | 1.31e-10 | Yes |
| W11 | `2026-10-12 to 2026-10-18` | 0.0851 | 0.0954 | +0.0103 | [+0.0037, +0.0169] | +12.05% | 0.0023 | Yes |
| W12 | `2026-10-19 to 2026-10-25` | 0.0790 | 0.0904 | +0.0114 | [+0.0051, +0.0177] | +14.42% | 0.0004 | Yes |
| W13 | `2026-10-26 to 2026-11-01` | 0.0801 | 0.0883 | +0.0082 | [+0.0019, +0.0145] | +10.19% | 0.0112 | Yes |
| W14 | `2026-11-02 to 2026-11-08` | 0.0815 | 0.0917 | +0.0102 | [+0.0038, +0.0166] | +12.51% | 0.0017 | Yes |
| W15 | `2026-11-09 to 2026-11-15` | 0.0819 | 0.0880 | +0.0061 | [-0.0003, +0.0125] | +7.47% | 0.0620 | No |
| W16 | `2026-11-16 to 2026-11-22` | 0.0843 | 0.0842 | -0.0000 | [-0.0063, +0.0063] | -0.03% | 0.9940 | No |

**Linear trend test across Weeks 9–16 (novelty check):**
- **Slope of `% lift` over week number:** `-4.258` percentage points/week (`R² = 0.814`, **`p = 0.0022`** — **Significant (p < 0.05)**)
- **Slope of absolute diff (orders/user) over week number:** `-0.00337` orders/user/week (`R² = 0.825`, **`p = 0.0018`** — **Significant (p < 0.05)**)
- **Plain-language interpretation:** There is **strong statistical evidence of a fading novelty effect!** The `% lift` drops sharply from **+36.57%** in Week 9 to **-0.03%** in Week 16 (`slope = -4.258 pp/week`, `R² = 0.814`, `p = 0.0022`). By Weeks 15–16, the lift is **no longer statistically significant** (`p >= 0.05`). The pooled 8-week lift (`+14.85%`) therefore **overstates** the steady-state volume effect while permanently waiving INR 25/order!

---

## 6. Statistical Methods Explained in Simple Language

1. **Chi-square Goodness-of-Fit (SRM check):** Checks whether the observed split (`21,098` vs. `20,902`) could plausibly happen by pure 50/50 coin-flipping.
2. **Chi-square Test of Independence (City balance):** Checks whether the experiment groups have the same city proportions.
3. **Two-Proportion z-test (Conversion rate):** Compares the fraction of assigned users who placed ≥1 night order between treatment and control.
4. **Welch's t-test (User-level averages):** Compares average orders/user, tenure, pre-launch activity, and margin/user between two groups without assuming equal variance in both groups.
5. **Mann-Whitney U test (Robustness check):** A rank-based test that checks if one group tends to have higher order counts without relying on bell-curve assumptions (helpful because most users place `0` night orders).
6. **Cluster-Robust t-test (Order-level AOV & CM/order):** Since repeat customers place multiple orders, orders from the same customer are correlated. Clustering standard errors by `customer_id` prevents falsely narrow confidence intervals.
7. **OLS Linear Trend Test (Novelty check):** Fits a straight line through the 8 weekly lifts to test whether the effect is genuinely shrinking week over week.

---

## 7. Data Limitations & Unavailable Attributes

- **No customer demographics** (age, gender, income, device type, membership tier) exist in `customers.csv` — randomization checks use only `city`, `signup_date` (tenure), and pre-launch day-order history.
- **No session / app-open / cart-abandonment logs** — funnel conversion beyond delivered orders cannot be measured.
- **No `delivered_minutes` or cost data for `CANCELLED` orders** — experiment evaluates delivered orders only.
- **No fixed store cost for daytime operations** — margin comparisons evaluate incremental night-store fixed costs only (per `cost_sheet.json`).
- **Fixed store-night cost allocation assumption:** `q16` allocates each night's `INR 2,300` across both experiment groups sitting inside the same store; therefore **variable CM per assigned user** is highlighted as the causal profit metric for deciding whether to keep free delivery.
- **`statsmodels` not installed:** Statistical inference used `scipy 1.16.1` and `numpy 2.2.6` (exact formulas verified analytically).
- **8-week window:** Novelty effects beyond week 16 cannot be determined from this dataset.
