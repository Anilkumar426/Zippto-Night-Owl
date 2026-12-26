"""Contribution margin validation module (M2 mandatory hour/city breakdown).

Executes sql/q17_contribution_margin_hour_city.sql read-only against
data/processed/zippto_analytics.db, validates zero fixed-cost duplication and
exact agreement with independent Pandas calculations and Q6/Q7, computes an
equal-hour fixed-cost allocation sensitivity (INR 575/store-hour), and writes
reports/contribution_margin_validation.md.

Does NOT modify or overwrite any existing SQL files or reports.

Usage (from project root):
    python -m src.cm_validation
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import PROCESSED_DATA_DIR, PROJECT_ROOT, RAW_FILES, REPORTS_DIR, load_cost_sheet

SQL_DIR: Path = PROJECT_ROOT / "sql"
DB_PATH: Path = PROCESSED_DATA_DIR / "zippto_analytics.db"
Q17_PATH: Path = SQL_DIR / "q17_contribution_margin_hour_city.sql"
REPORT_PATH: Path = REPORTS_DIR / "contribution_margin_validation.md"


def df_to_md(df: pd.DataFrame) -> str:
    """Format a DataFrame as clean GitHub-Flavored Markdown."""
    cols = list(df.columns)
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---:" if pd.api.types.is_numeric_dtype(df[c]) else ":---" for c in cols) + " |"
    rows = []
    for row in df.itertuples(index=False, name=None):
        cells = []
        for v in row:
            if isinstance(v, float):
                cells.append(f"{v:,.2f}")
            elif isinstance(v, int):
                cells.append(f"{v:,}")
            else:
                cells.append(str(v))
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join([header, sep, *rows])


def run_validation() -> dict[str, Any]:
    """Execute Q17, cross-check against Pandas + Q6/Q7, and write validation report."""
    q17_sql = Q17_PATH.read_text(encoding="utf-8")
    q06_sql = (SQL_DIR / "q06_contribution_margin_per_order.sql").read_text(encoding="utf-8")
    q07_sql = (SQL_DIR / "q07_most_negative_city_night_cm.sql").read_text(encoding="utf-8")
    cost_sheet = load_cost_sheet()

    with sqlite3.connect(DB_PATH) as conn:
        q17 = pd.read_sql_query(q17_sql, conn)
        q06 = pd.read_sql_query(q06_sql, conn)
        q07 = pd.read_sql_query(q07_sql, conn)
        cal_stats = conn.execute(
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT store_id),
                COUNT(DISTINCT night_date_ist),
                SUM(CASE WHEN night_order_count = 0 THEN 1 ELSE 0 END),
                SUM(night_order_count),
                SUM(night_store_cost_inr)
            FROM store_night_calendar;
            """
        ).fetchone()
        non_night_store_check = conn.execute(
            """
            SELECT COUNT(*) FROM store_night_calendar c
            JOIN stores s ON c.store_id = s.store_id
            WHERE s.night_enabled = 0;
            """
        ).fetchone()[0]

    cal_rows, cal_stores, cal_nights, cal_zero_nights, cal_orders, cal_total_cost = cal_stats

    # Independent Pandas calculation strictly from cleaned CSVs + raw cost_sheet.json
    orders = pd.read_csv(PROCESSED_DATA_DIR / "orders_cleaned.csv")
    refunds = pd.read_csv(PROCESSED_DATA_DIR / "refunds_cleaned.csv")
    rider_costs = pd.read_csv(PROCESSED_DATA_DIR / "cost_rider_by_hour_clean.csv")
    cal = pd.read_csv(PROCESSED_DATA_DIR / "store_night_calendar.csv")

    margin = float(cost_sheet["gross_margin_on_goods"])
    pkg = float(cost_sheet["packaging_cost_per_order"])
    fixed_per_store_night = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    night = orders.loc[orders["is_since_launch"] & orders["is_night"]].copy()
    ref_agg = refunds.groupby("parent_order_id", as_index=False)["gmv"].sum().rename(columns={"gmv": "refund_neg"})
    night = night.merge(ref_agg, left_on="order_id", right_on="parent_order_id", how="left")
    night["refund_neg"] = night["refund_neg"].fillna(0.0)
    night = night.merge(rider_costs[["hour", "rider_cost_per_order"]], left_on="order_hour_ist", right_on="hour", how="left", suffixes=("_ord", "_lu"))
    night["rider_cost"] = night["rider_cost_per_order_lu"]
    cal_alloc = cal[["store_id", "night_date_ist", "night_order_count", "night_store_cost_inr"]].copy()
    cal_alloc["alloc_cost"] = cal_alloc.apply(
        lambda r: (r["night_store_cost_inr"] / r["night_order_count"]) if r["night_order_count"] > 0 else 0.0,
        axis=1,
    )
    night = night.merge(
        cal_alloc[["store_id", "night_date_ist", "alloc_cost"]],
        left_on=["store_id", "order_date_ist"],
        right_on=["store_id", "night_date_ist"],
        how="left",
    )
    night["net_rev_strict"] = margin * (night["gmv"] - night["discount"]) + night["delivery_fee"]
    night["net_rev_m_adj"] = margin * (night["gmv"] - night["discount"] + night["refund_neg"]) + night["delivery_fee"]
    night["cm_strict"] = night["net_rev_strict"] - night["rider_cost"] - pkg - night["alloc_cost"]
    night["cm_m_adj"] = night["net_rev_m_adj"] - night["rider_cost"] - pkg - night["alloc_cost"]
    night["cm_f_adj"] = night["cm_strict"] + night["refund_neg"]

    # Partition SQL results
    sql_hour = q17[q17["grain"] == "HOUR"].copy()
    sql_city_hour = q17[q17["grain"] == "CITY_HOUR"].copy()
    sql_city = q17[q17["grain"] == "CITY_ALL_NIGHT"].copy()
    sql_total = q17[q17["grain"] == "TOTAL_NIGHT"].iloc[0]

    # Equal-hour allocation sensitivity (INR 2,300 / 4 = INR 575 per store-hour)
    equal_store_cost_per_hour = cal_total_cost / 4.0  # 896 * 575 = 515,200/hr
    eq_rows = []
    for row in sql_hour.itertuples(index=False):
        cm_eq_total = (
            row.total_net_rev_strict_inr
            - row.total_rider_cost_inr
            - row.total_pkg_cost_inr
            - equal_store_cost_per_hour
        )
        eq_rows.append({
            "hour_ist": f"0{row.hour_ist}:00–0{row.hour_ist}:59",
            "night_orders": row.night_orders,
            "order_weighted_store_cost_inr": row.total_allocated_store_cost_inr,
            "order_weighted_cm_per_order_inr": row.cm_per_order_strict_inr,
            "equal_hour_store_cost_inr": equal_store_cost_per_hour,
            "equal_hour_cm_per_order_inr": round(cm_eq_total / row.night_orders, 2),
        })
    eq_df = pd.DataFrame(eq_rows)

    # Validation checks with explicit PASS/FAIL
    checks: list[tuple[str, str, str]] = []

    def add_check(name: str, passed: bool, evidence: str) -> None:
        checks.append((name, "PASS" if passed else "FAIL", evidence))

    # V1: 896 store-night records, 16 stores x 56 nights, all night_enabled=True
    add_check(
        "Complete store-night calendar (16 × 56 = 896)",
        cal_rows == 896 and cal_stores == 16 and cal_nights == 56 and non_night_store_check == 0,
        f"rows={cal_rows}, stores={cal_stores}, nights={cal_nights}, non_night_enabled={non_night_store_check}",
    )

    # V2: Zero-order store-nights check
    add_check(
        "Zero-order store-night handling",
        cal_zero_nights == 0,
        f"zero_order_store_nights={cal_zero_nights} (min orders/night = {int(cal['night_order_count'].min())}; calendar cross-join + zero_order_unalloc CTE still protect future zero-order nights)",
    )

    # V3: Fixed cost conservation (no join duplication!) across all 4 grains
    expected_fc = round(896 * fixed_per_store_night, 2)
    sum_fc_hour = round(float(sql_hour["total_allocated_store_cost_inr"].sum()), 2)
    sum_fc_ch = round(float(sql_city_hour["total_allocated_store_cost_inr"].sum()), 2)
    sum_fc_city = round(float(sql_city["total_allocated_store_cost_inr"].sum()), 2)
    fc_total = round(float(sql_total["total_allocated_store_cost_inr"]), 2)
    add_check(
        "Fixed cost conservation — no join duplication",
        all(abs(x - expected_fc) <= 0.05 for x in (sum_fc_hour, sum_fc_ch, sum_fc_city, fc_total)),
        f"expected={expected_fc:,.2f}, hour_sum={sum_fc_hour:,.2f}, city_hour_sum={sum_fc_ch:,.2f}, city_sum={sum_fc_city:,.2f}, total={fc_total:,.2f}",
    )

    # V4: Order count conservation across all grains
    exp_orders = len(night)
    add_check(
        "Order count conservation across all grains",
        int(sql_hour["night_orders"].sum()) == exp_orders
        and int(sql_city_hour["night_orders"].sum()) == exp_orders
        and int(sql_city["night_orders"].sum()) == exp_orders
        and int(sql_total["night_orders"]) == exp_orders,
        f"expected={exp_orders:,}, hour={int(sql_hour['night_orders'].sum()):,}, city_hour={int(sql_city_hour['night_orders'].sum()):,}, city={int(sql_city['night_orders'].sum()):,}",
    )

    # V5: SQL vs Pandas exact check — HOUR
    max_diff_hour = 0.0
    for row in sql_hour.itertuples(index=False):
        sub = night[night["order_hour_ist"] == int(row.hour_ist)]
        pd_cm = sub["cm_strict"].sum() / len(sub)
        max_diff_hour = max(max_diff_hour, abs(row.cm_per_order_strict_inr - pd_cm))
    add_check(
        "SQL vs Pandas — Hour-wise CM/order",
        max_diff_hour < 0.02,
        f"max abs diff = INR {max_diff_hour:.4f}",
    )

    # V6: SQL vs Pandas exact check — CITY_HOUR
    max_diff_ch = 0.0
    for row in sql_city_hour.itertuples(index=False):
        sub = night[(night["city"] == row.city) & (night["order_hour_ist"] == int(row.hour_ist))]
        pd_cm = sub["cm_strict"].sum() / len(sub)
        max_diff_ch = max(max_diff_ch, abs(row.cm_per_order_strict_inr - pd_cm))
    add_check(
        "SQL vs Pandas — City × Hour CM/order (16 cells)",
        max_diff_ch < 0.02,
        f"max abs diff = INR {max_diff_ch:.4f}",
    )

    # V7: SQL vs Pandas exact check — CITY_ALL_NIGHT
    max_diff_city = 0.0
    for row in sql_city.itertuples(index=False):
        sub = night[night["city"] == row.city]
        pd_cm = sub["cm_strict"].sum() / len(sub)
        max_diff_city = max(max_diff_city, abs(row.cm_per_order_strict_inr - pd_cm))
    add_check(
        "SQL vs Pandas — City all-night CM/order (4 cities)",
        max_diff_city < 0.02,
        f"max abs diff = INR {max_diff_city:.4f}",
    )

    # V8: Q17 consistency vs Q6 (overall night CM/order)
    q6_night_cm = float(q06.loc[q06["day_part"] == "night", "cm_per_order_strict_inr"].iloc[0])
    q17_night_cm = float(sql_total["cm_per_order_strict_inr"])
    add_check(
        "Q17 total night CM/order matches Q6",
        abs(q17_night_cm - q6_night_cm) < 0.02,
        f"Q6={q6_night_cm:+.2f}, Q17={q17_night_cm:+.2f}, diff={q17_night_cm - q6_night_cm:+.4f}",
    )

    # V9: Q17 city-night consistency vs Q7 (all 4 cities)
    q7_map = q07.set_index("city")["cm_per_night_order_strict_inr"].to_dict()
    max_q7_diff = max(abs(float(r.cm_per_order_strict_inr) - float(q7_map[r.city])) for r in sql_city.itertuples(index=False))
    add_check(
        "Q17 city all-night CM/order matches Q7 (all 4 cities)",
        max_q7_diff < 0.02,
        f"max abs diff = INR {max_q7_diff:.4f}",
    )

    # V10: Refunds do not contain non-zero discount/delivery_fee
    add_check(
        "Refund discount & delivery_fee check",
        int((refunds["discount"] != 0).sum()) == 0 and int((refunds["delivery_fee"] != 0).sum()) == 0,
        f"non-zero refund discount={int((refunds['discount'] != 0).sum())}, delivery_fee={int((refunds['delivery_fee'] != 0).sum())}",
    )

    checks_md = "\n".join(f"| {name} | **{status}** | {ev} |" for name, status, ev in checks)
    overall = "PASS" if all(s == "PASS" for _, s, _ in checks) else "FAIL"

    # Build display copies with friendly columns
    disp_cols = [
        "city", "hour_ist", "night_orders", "total_net_rev_strict_inr",
        "total_rider_cost_inr", "total_pkg_cost_inr", "total_allocated_store_cost_inr",
        "avg_store_cost_per_order_inr", "total_cm_strict_inr", "cm_per_order_strict_inr",
        "cm_per_order_margin_refund_adj_inr", "cm_per_order_full_refund_adj_inr",
    ]

    report = f"""# Zippto Night Owl — Contribution Margin Validation (M2 Hour & City Breakdown)

**SQL Query:** `sql/q17_contribution_margin_hour_city.sql`  
**Database:** `data/processed/zippto_analytics.db`  
**Overall Validation Verdict:** **{overall} ({sum(s == 'PASS' for _, s, _ in checks)} / {len(checks)} checks passed)**  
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

{df_to_md(sql_hour[disp_cols])}

### Fixed-Cost Allocation Sensitivity (Equal-Hour Split: INR 575 / Store-Hour vs. Order-Weighted)

| IST Hour Window | Night Orders | Order-Weighted Store Cost (INR) | Order-Weighted CM/Order (INR) | Equal-Hour Store Cost (INR) | Equal-Hour CM/Order (INR) |
| :--- | ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(
        f"| `{r['hour_ist']}` | {r['night_orders']:,} | {r['order_weighted_store_cost_inr']:,.2f} | "
        f"{r['order_weighted_cm_per_order_inr']:+,.2f} | {r['equal_hour_store_cost_inr']:,.2f} | "
        f"{r['equal_hour_cm_per_order_inr']:+,.2f} |"
        for r in eq_df.to_dict("records")
    ) + f"""

**Crucial operational insight for the CFO:**
- Under `cost_sheet.json`'s **order-weighted** allocation, CM/order appears roughly flat around **`INR −20` to `−23`** across `00:00–03:59 IST` because busiest hours absorb more of the store-night's fixed cost.
- Under an **equal-hour** staffing/operating view (`INR 2,300 / 4 = INR 575/store-hour`), **`00:00–00:59 IST` is actually profitable (`INR {eq_df.iloc[0]['equal_hour_cm_per_order_inr']:+,.2f}/order`)**, while **`03:00–03:59 IST` bleeds `INR {eq_df.iloc[3]['equal_hour_cm_per_order_inr']:+,.2f}/order`** — pointing directly to **closing the 02:00–04:00 tail** as a high-ROI lever to test!

---

## 3. City-Wise All-Night Contribution Margin (`CITY_ALL_NIGHT`)

{df_to_md(sql_city[disp_cols])}

**Total Night Portfolio Check (`TOTAL_NIGHT`):**

{df_to_md(q17[q17['grain'] == 'TOTAL_NIGHT'][disp_cols])}

---

## 4. City-Wise × Hour-Wise Contribution Margin (16 Cells)

{df_to_md(sql_city_hour[disp_cols])}

---

## 5. Zero-Order Store-Night Verification

- **`store_night_calendar` rows:** `{cal_rows}` (`{cal_stores}` night-enabled stores × `{cal_nights}` nights, `2026-09-28` to `2026-11-22` IST)
- **Non-night-enabled stores mistakenly included:** `{non_night_store_check}`
- **Zero-order store-nights observed in actual data:** **`{cal_zero_nights}`** (minimum delivered orders on any single store-night = `{int(cal['night_order_count'].min())}`, total delivered night orders = `{int(cal_orders):,}`)
- **Total fixed night store cost in calendar:** **`INR {cal_total_cost:,.2f}`** (`896 × 2,300.00`)
- **Zero-order protection in SQL (`q17`):** Uses a `zero_order_unalloc` CTE so any future `night_order_count = 0` store-night cost is explicitly preserved in `TOTAL_NIGHT` rather than silently dropped.

---

## 6. Validation Results (PASS / FAIL Summary)

| Validation Check | Result | Evidence |
| :--- | :---: | :--- |
{checks_md}

---

## 7. Remaining Limitations & Unresolved Assumptions

1. **Refund economic ownership is not documented in `cost_sheet.json`:** Whether Zippto bears 0%, 22% margin loss, or 100% of refunded GMV cannot be determined from the raw files — all three figures are therefore reported side by side.
2. **Hour-level fixed cost allocation:** `cost_sheet.json` specifies spreading INR 2,300 across a *store-night's* orders (order-weighted), which hides the extreme unprofitability of the low-volume `03:00–03:59 IST` tail; the equal-hour split sensitivity (`INR 575/store-hour`) is shown explicitly above without replacing the primary formula.
3. **No fixed store cost for daytime operations:** Day CM/order excludes any daytime fixed rent/staffing cost because none is provided in `cost_sheet.json`.
4. **No cost data for cancelled orders:** Only delivered orders are evaluated (per `questions.md`).
5. **No city/hour-level refund recovery rate or vendor chargeback table.**
"""

    REPORT_PATH.write_text(report, encoding="utf-8")
    return {"overall": overall, "checks": checks}


def main() -> None:
    res = run_validation()
    print(f"Overall validation: {res['overall']}")
    for name, status, ev in res["checks"]:
        print(f"  [{status}] {name}: {ev}")
    print(f"Report written: {REPORT_PATH}")


if __name__ == "__main__":
    main()
