# Zippto Night Owl — Dashboard Validation Report (Vertical Left Sidebar Redesign)

**Dashboard File:** `dashboard/app.py`  
**Data Source:** `data/processed/zippto_analytics.db` (SQLite, opened strictly read-only via `mode=ro`)  
**Tech Stack:** Streamlit `1.68.0`, Plotly `7.2.0`, SciPy `1.16.1`, Pandas `2.3.1`, NumPy `2.2.6`  
**Source Datasets / Cleaning Outputs / SQL Queries / Statistical Modules Modified:** **None**

---

## 1. Vertical Left Sidebar & Workspace Design

- **Dark Navy Left Sidebar (`#101D35`, ~238–248px width):**
  - Header: **ZIPPTO** / *Night Owl Analytics*
  - Seven vertical one-word navigation items (stacked vertically, zero horizontal tabs) with subtle teal (`#168C83`) active highlight:
    1. `Overview`
    2. `Trends`
    3. `Cities`
    4. `Economics`
    5. `Experiment`
    6. `Quality`
    7. `Reports`
  - Collapsible **`Filters`** expander below navigation: `City`, `Include pre-launch (W1–W8)`, `Week`, `Period`, `Experiment Group`, `Margin Basis`, and `Clear Filters`.
  - Footer: **India AI Hackathon** / *Data Analytics | Gen AI*
- **Main Workspace (`#F4F7FB`):** Header displaying **Zippto Night Owl** / *Night-Time Order Performance & Experiment Intelligence*, active section, reporting period, and database last-updated timestamp, paired with white rounded KPI cards (`#FFFFFF`, subtle shadow).

---

## 2. Seven Navigation Sections

| # | Option | Verified Content & Charts |
| :- | :--- | :--- |
| 1 | `Overview` | 7 core KPI cards (`Total Orders`, `Night Orders`, `Night Share`, `Night AOV`, `Night Margin`, `Repeat Rate`, `On-Time Rate`) + `Day Margin`, Night vs Day CM chart, Weekly Order Trends, City Night CM chart, CM Summary table, Executive Insights |
| 2 | `Trends` | Daily Order Trends, Weekly Order Trends, Night vs Day Comparison, Weekly AOV Trends, Weekly Refund Trends (% GMV), Weekly On-Time Delivery Trends |
| 3 | `Cities` | Bengaluru, Mumbai, Gurugram, Hyderabad: weakest-city callout (Hyderabad `−₹52.14/order`), horizontal Night CM/order chart (red = negative, green = positive), Net GMV, Total Orders, Night Share %, full table |
| 4 | `Economics` | Revenue & cost breakdown (Net Revenue, Rider, Packaging, Store-Night Fixed Costs), Strict vs Refund-Adjusted Night vs Day CM comparison, Unit Economics Bridge, Hourly Night CM (`00:00–03:59 IST`, sensitivity warning included), City-wise Profitability |
| 5 | `Experiment` | Free Delivery vs Control: highlighted conclusion banner (`+14.85%` orders/user, `−₹12.48` var CM/user), 8 KPI cards, Orders/User, Conversion, Revenue & CM, Daytime Spillover (`p = 0.2752`), Weekly Experiment Performance, Novelty Effect fade (`W9 +36.57%` → `W16 −0.03%`, `p = 0.0022`), 95% CIs & p-values table |
| 6 | `Quality` | Duplicate records (`3,702`: `1,133` exact + `2,569` non-exact), Test orders excluded (`900`), UTC records (`102,224`), Refund reconciliation (`10,005`), Store-night calendar (`896`), verified validation badges (`8/8`, `12/12`, `10/10`, `14/14`, `12/12 pytest`) |
| 7 | `Reports` | Read-only Documentation Center displaying clean cards with file-existence checks, inline Markdown viewer (`Open Report` / `Close`), and `.md` `Download` buttons for all 7 verified project reports (`cfo_memo.md`, `experiment_analysis.md`, `data_quality_report.md`, `sql_analysis_results.md`, `contribution_margin_validation.md`, `dashboard_validation.md`, `ai_judgment.md`), plus an `Open Reports` shortcut on `Overview` |

---

## 3. Validation Results (Dashboard vs. Validated SQL & Experiment Reports)

| Metric | Validated Report Value | Dashboard (`load_data()`) | Status |
| :--- | ---: | ---: | :---: |
| Q1 — Total delivered orders (16 wks) | `316,981` | `316,981` | **PASS** |
| Q2 — Net GMV: Bengaluru (post-launch) | `32,123,771.74` | `32,123,771.74` | **PASS** |
| Q2 — Net GMV: Mumbai (post-launch) | `29,164,027.49` | `29,164,027.49` | **PASS** |
| Q2 — Net GMV: Gurugram (post-launch) | `17,017,372.66` | `17,017,372.66` | **PASS** |
| Q2 — Net GMV: Hyderabad (post-launch) | `16,815,852.52` | `16,815,852.52` | **PASS** |
| Q3 — Night order share % | `16.89%` | `16.89%` | **PASS** |
| Q4 — Night / Day AOV (INR) | `475.08` / `575.30` | `475.08` / `575.30` | **PASS** |
| Q5 — Night / Day On-Time % | `80.31%` / `66.58%` | `80.31%` / `66.58%` | **PASS** |
| Q6 — Night / Day CM per order (Strict) | `-21.52` / `+97.17` | `-21.52` / `+97.17` | **PASS** |
| Q6 — Night / Day CM per order (Margin-adj) | `-24.36` / `+94.88` | `-24.36` / `+94.88` | **PASS** |
| Q6 — Night / Day CM per order (Full-adj) | `-34.44` / `+86.76` | `-34.44` / `+86.76` | **PASS** |
| Q7 — City Night CM (HYD / GUR / MUM / BLR) | `-52.14` / `-50.65` / `-9.41` / `-1.77` | `-52.14` / `-50.65` / `-9.41` / `-1.77` | **PASS** |
| Q9 — Night / Day Refund Rate (% GMV) | `2.72%` / `1.81%` | `2.72%` / `1.81%` | **PASS** |
| Q17 — Fixed Store Cost Conservation (INR) | `2,060,800.00` | `2,060,800.00` | **PASS** |
| M4 — Assigned Users / Night Orders | `42,000` / `29,343` | `42,000` / `29,343` | **PASS** |
| M4 — Orders/User Lift & Welch p-value | `+14.85%` (`1.66e-10`) | `+14.85%` (`1.66e-10`) | **PASS** |
| M4 — Conversion Lift & z-test p-value | `+1.67%` (`0.3773`) | `+1.67%` (`0.3773`) | **PASS** |
| M4 — Night AOV Lift & Cluster SE p-value | `+0.21%` (`0.7081`) | `+0.21%` (`0.7081`) | **PASS** |
| M4 — Var CM / User & Full CM / User Diff | `-12.48` / `-19.17` | `-12.48` / `-19.17` | **PASS** |
| M4 — Daytime Spillover Diff & p-value | `+0.0326` (`0.2752`) | `+0.0326` (`0.2752`) | **PASS** |

---

## 4. Runtime, Filter & Automated Test Results

- **Streamlit `AppTest` (all 7 vertical nav options, Documentation Center, & filters, `0` horizontal tabs):**
  - `PASS vertical nav: Overview`
  - `PASS vertical nav: Trends`
  - `PASS vertical nav: Cities`
  - `PASS vertical nav: Economics`
  - `PASS vertical nav: Experiment`
  - `PASS vertical nav: Quality`
  - `PASS vertical nav: Reports`
  - `PASS Overview -> Reports shortcut`
  - `PASS Reports viewer opens cfo_memo.md cleanly`
  - `PASS Reports viewer closes cleanly`
  - `PASS sidebar filter: City (Bengaluru, Hyderabad)`
  - `PASS sidebar filter: Period (Night)`
  - `PASS sidebar filter: Experiment Group (Control)`
  - `PASS sidebar filter: Margin Basis (margin_adj)`
  - `PASS sidebar filter: Clear Filters reset`
  - `PASS empty City filter handled safely`
- **Automated Data Cleaning Pytest Suite (`python -m pytest tests/test_data_cleaning.py -v`):** **`12 passed in 2.45s`**.

**Launch command:**
```powershell
streamlit run dashboard/app.py
```
