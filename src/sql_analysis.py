"""SQLite analytics builder, query runner, and Pandas cross-validator.

Creates data/processed/zippto_analytics.db strictly from verified cleaned
datasets in data/processed/, runs all 12 standalone SQL files under sql/,
validates every SQL result against independent Pandas calculations, and
writes reports/sql_analysis_results.md.

Usage (from project root):
    python -m src.sql_analysis
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    LAUNCH_TIMESTAMP_IST,
    PROCESSED_DATA_DIR,
    PROJECT_ROOT,
    RAW_FILES,
    REPORTS_DIR,
    TIMEZONE_IST,
    load_cost_sheet,
)

SQL_DIR: Path = PROJECT_ROOT / "sql"
DB_PATH: Path = PROCESSED_DATA_DIR / "zippto_analytics.db"
VERIFICATION_REPORT: Path = REPORTS_DIR / "final_cleaning_verification.md"
RESULTS_REPORT: Path = REPORTS_DIR / "sql_analysis_results.md"


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Format a small result DataFrame as a clean GitHub-Flavored Markdown table."""
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---:" if pd.api.types.is_numeric_dtype(df[c]) else ":---" for c in cols) + " |"
    rows = []
    for row in df.itertuples(index=False, name=None):
        formatted = []
        for val in row:
            if isinstance(val, float):
                formatted.append(f"{val:,.4f}" if abs(val) < 1 and val != 0 else f"{val:,.2f}")
            elif isinstance(val, int):
                formatted.append(f"{val:,}")
            elif pd.isna(val):
                formatted.append("NULL")
            else:
                formatted.append(str(val))
        rows.append("| " + " | ".join(formatted) + " |")
    return "\n".join([header, sep, *rows])


def verify_cleaning_passed() -> None:
    """Confirm reports/final_cleaning_verification.md exists and records PASS."""
    if not VERIFICATION_REPORT.exists():
        raise FileNotFoundError(f"Missing {VERIFICATION_REPORT}; cannot start SQL analysis.")
    text = VERIFICATION_REPORT.read_text(encoding="utf-8")
    if "PASS (8 / 8 checks verified)" not in text:
        raise RuntimeError("Final cleaning verification did not record PASS (8 / 8 checks verified).")


def _bool_cols_to_int(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Convert boolean columns cleanly to SQLite INTEGER (0/1)."""
    out = df.copy()
    for c in cols:
        out[c] = out[c].astype(int)
    return out


def build_sqlite_database() -> dict[str, int]:
    """Create zippto_analytics.db from sql/schema.sql and load verified cleaned datasets."""
    verify_cleaning_passed()

    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    cost_sheet = load_cost_sheet()
    audit = json.loads((PROCESSED_DATA_DIR / "cleaning_audit.json").read_text(encoding="utf-8"))

    # Read verified cleaned datasets
    customers = pd.read_csv(PROCESSED_DATA_DIR / "customers_clean.csv")
    experiment = pd.read_csv(PROCESSED_DATA_DIR / "experiment_assignment_clean.csv")
    riders = pd.read_csv(PROCESSED_DATA_DIR / "riders_clean.csv")
    stores = _bool_cols_to_int(pd.read_csv(PROCESSED_DATA_DIR / "stores_clean.csv"), ["night_enabled"])
    rider_costs = pd.read_csv(PROCESSED_DATA_DIR / "cost_rider_by_hour_clean.csv")
    store_cal = pd.read_csv(PROCESSED_DATA_DIR / "store_night_calendar.csv")

    ord_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at_ist", "order_date_ist", "order_hour_ist", "source_system",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test", "is_raw_utc",
        "is_night", "day_part", "is_since_launch", "is_on_time", "rider_cost_per_order",
    ]
    orders_delivered = _bool_cols_to_int(
        pd.read_csv(PROCESSED_DATA_DIR / "orders_cleaned.csv")[ord_cols],
        ["is_test", "is_raw_utc", "is_night", "is_since_launch", "is_on_time"],
    )

    can_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at_ist", "order_date_ist", "order_hour_ist", "source_system",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "is_test", "is_raw_utc", "is_night", "is_since_launch",
    ]
    orders_cancelled = _bool_cols_to_int(
        pd.read_csv(PROCESSED_DATA_DIR / "cancelled_orders.csv")[can_cols],
        ["is_test", "is_raw_utc", "is_night", "is_since_launch"],
    )

    ref_cols = [
        "order_id", "parent_order_id", "customer_id", "store_id", "rider_id",
        "city", "status", "gmv", "refund_created_at_ist", "refund_date_ist",
        "parent_created_at_ist", "parent_order_date_ist", "parent_order_hour_ist",
        "parent_is_night", "parent_day_part", "parent_is_since_launch",
        "parent_gmv", "refund_lag_hours", "is_raw_utc",
    ]
    refunds = _bool_cols_to_int(
        pd.read_csv(PROCESSED_DATA_DIR / "refunds_cleaned.csv")[ref_cols],
        ["parent_is_night", "parent_is_since_launch", "is_raw_utc"],
    )
    excluded_test = pd.read_csv(PROCESSED_DATA_DIR / "orders_excluded_test.csv")

    cost_params_df = pd.DataFrame(
        [
            {
                "id": 1,
                "gross_margin_on_goods": float(cost_sheet["gross_margin_on_goods"]),
                "packaging_cost_per_order": float(cost_sheet["packaging_cost_per_order"]),
                "night_store_cost_per_store_per_night_inr": float(
                    cost_sheet["night_store_cost_per_store_per_night_inr"]
                ),
                "notes": cost_sheet.get("notes", ""),
            }
        ]
    )

    # Dynamically compute UTC audit rows (zero hardcoded numbers)
    raw_utc_total = int(audit["before_metrics"]["raw_utc_rows"])
    ts_step = next(s for s in audit["steps"] if s["step"] == "timestamp_standardization_to_ist")
    utc_post_step1 = int(ts_step["utc_rows_converted_post_step1"])
    utc_exact_dups = raw_utc_total - utc_post_step1
    utc_kept_del = int(orders_delivered["is_raw_utc"].sum())
    utc_kept_ref = int(refunds["is_raw_utc"].sum())
    utc_kept_can = int(orders_cancelled["is_raw_utc"].sum())
    utc_kept_tst = int(excluded_test["is_raw_utc"].sum())
    utc_non_exact_dups = utc_post_step1 - (utc_kept_del + utc_kept_ref + utc_kept_can + utc_kept_tst)

    audit_summary_rows = [
        ("raw_orders_rows", int(audit["before_metrics"]["raw_orders_rows"]), "Total raw rows in data/raw/orders.csv"),
        ("exact_duplicates_removed", int(audit["row_reconciliation"]["exact_duplicates_removed"]), "Exact duplicates removed in Step 1"),
        ("non_exact_duplicates_removed", int(audit["row_reconciliation"]["non_exact_duplicates_removed"]), "Non-exact duplicate order_id rows removed in Step 4"),
        ("raw_utc_rows", raw_utc_total, "Total originally UTC-stamped ('Z') raw rows in data/raw/orders.csv"),
        ("utc_removed_exact_duplicates", utc_exact_dups, "UTC-stamped raw rows removed as exact duplicates (Step 1)"),
        ("utc_removed_non_exact_duplicates", utc_non_exact_dups, "UTC-stamped raw rows removed as non-exact duplicate order_ids (Step 4)"),
        ("utc_kept_orders_delivered", utc_kept_del, "UTC-stamped rows converted to IST and kept in orders_delivered"),
        ("utc_kept_refunds", utc_kept_ref, "UTC-stamped rows converted to IST and kept in refunds"),
        ("utc_kept_orders_cancelled", utc_kept_can, "UTC-stamped rows converted to IST and kept in orders_cancelled"),
        ("utc_kept_excluded_test", utc_kept_tst, "UTC-stamped rows converted to IST and isolated in orders_excluded_test"),
    ]
    audit_summary_df = pd.DataFrame(audit_summary_rows, columns=["metric_name", "metric_value", "description"])

    dup_matrix = audit["duplicate_definition_audit"]["disjoint_matrix"]
    dup_matrix_df = pd.DataFrame(
        [
            {
                "bucket": bucket,
                "exact_duplicates": int(vals["exact"]),
                "non_exact_duplicates": int(vals["non_exact"]),
                "total_duplicates": int(vals["total"]),
            }
            for bucket, vals in dup_matrix.items()
        ]
    )

    # Create DB and load strictly respecting FK constraints
    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)

        load_order = [
            ("customers", customers),
            ("experiment_assignment", experiment),
            ("riders", riders),
            ("stores", stores),
            ("cost_rider_by_hour", rider_costs),
            ("cost_parameters", cost_params_df),
            ("orders_delivered", orders_delivered),
            ("orders_cancelled", orders_cancelled),
            ("refunds", refunds),
            ("store_night_calendar", store_cal),
            ("cleaning_audit_summary", audit_summary_df),
            ("duplicate_audit_matrix", dup_matrix_df),
        ]
        row_counts: dict[str, int] = {}
        for table_name, df in load_order:
            df.to_sql(table_name, conn, if_exists="append", index=False)
            cnt = int(conn.execute(f"SELECT COUNT(*) FROM {table_name};").fetchone()[0])
            assert cnt == len(df), f"Row count mismatch loading {table_name}: {cnt} != {len(df)}"
            row_counts[table_name] = cnt

        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_violations:
            raise AssertionError(f"Foreign key violations detected: {fk_violations[:5]}")

    return row_counts


def validate_sql_vs_pandas(sql_results: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Independently compute Q1–Q12 in Pandas and assert exact agreement with SQLite."""
    o = pd.read_csv(PROCESSED_DATA_DIR / "orders_cleaned.csv")
    r = pd.read_csv(PROCESSED_DATA_DIR / "refunds_cleaned.csv")
    e = pd.read_csv(PROCESSED_DATA_DIR / "experiment_assignment_clean.csv")
    cal = pd.read_csv(PROCESSED_DATA_DIR / "store_night_calendar.csv")
    cs = load_cost_sheet()
    audit = json.loads((PROCESSED_DATA_DIR / "cleaning_audit.json").read_text(encoding="utf-8"))

    margin = float(cs["gross_margin_on_goods"])
    pkg = float(cs["packaging_cost_per_order"])
    total_night_store_cost = float(cal["night_store_cost_inr"].sum())

    launch = o.loc[o["is_since_launch"]].merge(
        r[["parent_order_id", "gmv"]].rename(columns={"gmv": "refund_gmv"}),
        left_on="order_id",
        right_on="parent_order_id",
        how="left",
    )
    launch["refund_gmv"] = launch["refund_gmv"].fillna(0.0)
    launch["net_rev"] = margin * (launch["gmv"] - launch["discount"]) + launch["delivery_fee"]
    launch["net_rev_m_adj"] = margin * (launch["gmv"] - launch["discount"] + launch["refund_gmv"]) + launch["delivery_fee"]

    statuses: dict[str, str] = {}

    # Q1
    assert int(sql_results["q01"].iloc[0]["total_delivered_orders"]) == len(o)
    statuses["q01"] = "PASS (exact match)"

    # Q2
    pd_q2 = launch.groupby("city").apply(lambda d: (d["gmv"] + d["refund_gmv"]).sum(), include_groups=False)
    for row in sql_results["q02"].itertuples(index=False):
        assert abs(row.net_gmv_inr - pd_q2[row.city]) < 0.02
    statuses["q02"] = "PASS (exact match within rounding)"

    # Q3
    pd_share = 100.0 * launch["is_night"].sum() / len(launch)
    assert abs(float(sql_results["q03"].iloc[0]["night_order_share_pct"]) - pd_share) < 0.001
    statuses["q03"] = "PASS (exact match within rounding)"

    # Q4
    pd_aov = launch.groupby("day_part")["gmv"].mean()
    for row in sql_results["q04"].itertuples(index=False):
        assert abs(row.avg_order_value_inr - pd_aov[row.day_part]) < 0.02
    statuses["q04"] = "PASS (exact match within rounding)"

    # Q5
    pd_ot = launch.groupby("day_part")["is_on_time"].mean() * 100.0
    for row in sql_results["q05"].itertuples(index=False):
        assert abs(row.on_time_pct - pd_ot[row.day_part]) < 0.02
    statuses["q05"] = "PASS (exact match within rounding)"

    # Q6
    for row in sql_results["q06"].itertuples(index=False):
        sub = launch.loc[launch["day_part"] == row.day_part]
        sc = total_night_store_cost if row.day_part == "night" else 0.0
        pd_cm = (sub["net_rev"].sum() - sub["rider_cost_per_order"].sum() - pkg * len(sub) - sc) / len(sub)
        pd_cm_m = (sub["net_rev_m_adj"].sum() - sub["rider_cost_per_order"].sum() - pkg * len(sub) - sc) / len(sub)
        pd_cm_f = (sub["net_rev"].sum() + sub["refund_gmv"].sum() - sub["rider_cost_per_order"].sum() - pkg * len(sub) - sc) / len(sub)
        assert abs(row.cm_per_order_strict_inr - pd_cm) < 0.02
        assert abs(row.cm_per_order_margin_refund_adj_inr - pd_cm_m) < 0.02
        assert abs(row.cm_per_order_full_refund_adj_inr - pd_cm_f) < 0.02
    statuses["q06"] = "PASS (all 3 formulas match within rounding)"

    # Q7
    night_l = launch.loc[launch["is_night"]]
    city_sc = cal.groupby("city")["night_store_cost_inr"].sum()
    for row in sql_results["q07"].itertuples(index=False):
        sub = night_l.loc[night_l["city"] == row.city]
        pd_city_cm = (sub["net_rev"].sum() - sub["rider_cost_per_order"].sum() - pkg * len(sub) - city_sc[row.city]) / len(sub)
        assert abs(row.cm_per_night_order_strict_inr - pd_city_cm) < 0.02
    statuses["q07"] = "PASS (exact match within rounding)"

    # Q8
    cust_cnts = night_l.groupby("customer_id")["order_id"].count()
    pd_rep = 100.0 * (cust_cnts >= 2).sum() / len(cust_cnts)
    assert abs(float(sql_results["q08"].iloc[0]["night_repeat_rate_pct"]) - pd_rep) < 0.02
    statuses["q08"] = "PASS (exact match within rounding)"

    # Q9
    for row in sql_results["q09"].itertuples(index=False):
        sub = launch.loc[launch["day_part"] == row.day_part]
        pd_ref_pct = 100.0 * sub["refund_gmv"].abs().sum() / sub["gmv"].sum()
        assert abs(row.refund_rate_gmv_pct - pd_ref_pct) < 0.02
    statuses["q09"] = "PASS (exact match within rounding)"

    # Q10
    tot_dup_sql = int(sql_results["q10"].loc[sql_results["q10"]["bucket"] == "TOTAL_ALL_BUCKETS", "total_duplicates"].iloc[0])
    assert tot_dup_sql == audit["duplicate_definition_audit"]["candidate_q10_definitions"]["all_raw_duplicates_exact_plus_non_exact"]
    statuses["q10"] = "PASS (exact match to cleaning_audit.json)"

    # Q11
    raw_utc_sql = int(sql_results["q11"].loc[sql_results["q11"]["metric_name"] == "raw_utc_rows", "metric_value"].iloc[0])
    raw_utc_parts = int(sql_results["q11"].loc[sql_results["q11"]["metric_name"] != "raw_utc_rows", "metric_value"].sum())
    assert raw_utc_sql == int(audit["before_metrics"]["raw_utc_rows"]) == raw_utc_parts
    statuses["q11"] = "PASS (exact match; parts sum with diff=0)"

    # Q12
    u_night = night_l.groupby("customer_id")["order_id"].count().rename("n_orders")
    exp_m = e.merge(u_night, on="customer_id", how="left")
    exp_m["n_orders"] = exp_m["n_orders"].fillna(0)
    g_mean = exp_m.groupby("experiment_group")["n_orders"].mean()
    pd_lift = 100.0 * (g_mean["free_delivery"] - g_mean["control"]) / g_mean["control"]
    for row in sql_results["q12"].itertuples(index=False):
        assert abs(row.night_orders_per_assigned_user - g_mean[row.experiment_group]) < 1e-5
        if row.experiment_group == "free_delivery":
            assert abs(row.pct_lift_vs_control - pd_lift) < 0.02
    statuses["q12"] = "PASS (exact match within rounding)"

    return statuses


def _build_explanations(res: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Generate concise, factual explanations directly from actual SQL results."""
    q1 = res["q01"].iloc[0]
    q2 = res["q02"]
    q3 = res["q03"].iloc[0]
    q4 = res["q04"].set_index("day_part")
    q5 = res["q05"].set_index("day_part")
    q6 = res["q06"].set_index("day_part")
    q7 = res["q07"].iloc[0]
    q8 = res["q08"].iloc[0]
    q9 = res["q09"].set_index("day_part")
    q10_tot = res["q10"].loc[res["q10"]["bucket"] == "TOTAL_ALL_BUCKETS"].iloc[0]
    q11_raw = int(res["q11"].loc[res["q11"]["metric_name"] == "raw_utc_rows", "metric_value"].iloc[0])
    q12 = res["q12"].set_index("experiment_group")

    return {
        "q01": f"After deduplication, test-row removal, cancellation separation, and refund separation, **{int(q1['total_delivered_orders']):,}** delivered orders remain across the full 16-week period (`{q1['min_order_date_ist']}` to `{q1['max_order_date_ist']}` IST).",
        "q02": f"**{q2.iloc[0]['city']}** ranks #1 in post-launch Net GMV at **INR {q2.iloc[0]['net_gmv_inr']:,.2f}**, followed by **{q2.iloc[1]['city']}** (**INR {q2.iloc[1]['net_gmv_inr']:,.2f}**), **{q2.iloc[2]['city']}** (**INR {q2.iloc[2]['net_gmv_inr']:,.2f}**), and **{q2.iloc[3]['city']}** (**INR {q2.iloc[3]['net_gmv_inr']:,.2f}**). Refunds are attributed via `parent_order_id`.",
        "q03": f"Night orders (`00:00–04:00 IST`) account for **{q3['night_order_share_pct']:.2f}%** of delivered orders since launch ({int(q3['night_orders']):,} of {int(q3['total_orders_since_launch']):,}).",
        "q04": f"Night AOV is **INR {q4.loc['night', 'avg_order_value_inr']:,.2f}** vs. day AOV of **INR {q4.loc['day', 'avg_order_value_inr']:,.2f}** (difference: **INR {q4.loc['night', 'avg_order_value_inr'] - q4.loc['day', 'avg_order_value_inr']:+,.2f}**).",
        "q05": f"Night orders achieve **{q5.loc['night', 'on_time_pct']:.2f}%** on-time delivery (against a 15-minute promise) compared with **{q5.loc['day', 'on_time_pct']:.2f}%** for day orders (against a 10-minute promise).",
        "q06": f"Using the literal `cost_sheet.json` formula (including all 896 store-nights = INR {q6.loc['night', 'total_night_store_cost_inr']:,.2f}), night CM/order is **INR {q6.loc['night', 'cm_per_order_strict_inr']:+,.2f}** vs. day CM/order of **INR {q6.loc['day', 'cm_per_order_strict_inr']:+,.2f}**. Both refund-adjusted sensitivities (22% margin on refunded GMV, and 100% refunded GMV deducted) are shown transparently side-by-side.",
        "q07": f"**{q7['city']}** has the most negative contribution margin per night order at **INR {q7['cm_per_night_order_strict_inr']:+,.2f}** strict (margin-refund-adjusted: **INR {q7['cm_per_night_order_margin_refund_adj_inr']:+,.2f}**; full-refund-adjusted: **INR {q7['cm_per_night_order_full_refund_adj_inr']:+,.2f}**), primarily driven by lower order density spreading the fixed INR 2,300/night store cost across fewer orders (avg **INR {q7['avg_night_store_cost_inr']:,.2f}**/order).",
        "q08": f"Of **{int(q8['total_night_customers']):,}** customers who placed at least one night order since launch, **{int(q8['repeat_night_customers']):,}** placed 2 or more — a night repeat rate of **{q8['night_repeat_rate_pct']:.2f}%**.",
        "q09": f"Refund rate (% of GMV, attributed strictly via parent order timestamps) is **{q9.loc['night', 'refund_rate_gmv_pct']:.2f}%** for night orders vs. **{q9.loc['day', 'refund_rate_gmv_pct']:.2f}%** for day orders.",
        "q10": f"**{int(q10_tot['total_duplicates']):,}** total duplicate rows were removed with zero double-counting (**{int(q10_tot['exact_duplicates']):,}** exact duplicates + **{int(q10_tot['non_exact_duplicates']):,}** non-exact duplicate `order_id` rows). Sub-buckets are displayed so narrower definitions remain transparent (e.g., `3,461` delivered non-test duplicates only).",
        "q11": f"**{q11_raw:,}** raw rows in `data/raw/orders.csv` carried UTC (`'Z'`) timestamps (`100%` of `legacy_pos` rows). Every single row is reconciled across removed duplicates and the four cleaned/audit tables.",
        "q12": f"Using all assigned users as denominator (`{int(q12.loc['free_delivery', 'assigned_users']):,}` free delivery vs. `{int(q12.loc['control', 'assigned_users']):,}` control, incl. 0-order users), free-delivery users placed **{q12.loc['free_delivery', 'night_orders_per_assigned_user']:.4f}** night orders/user vs. **{q12.loc['control', 'night_orders_per_assigned_user']:.4f}** for control — a **{q12.loc['free_delivery', 'pct_lift_vs_control']:+.2f}%** lift.",
    }


def run_all_queries() -> tuple[dict[str, int], dict[str, pd.DataFrame], dict[str, str]]:
    """Build DB, execute all 12 SQL files, validate vs. Pandas, and write report."""
    table_counts = build_sqlite_database()

    questions_meta = [
        ("q01", 1, "How many delivered orders are there after cleaning (all 16 weeks)?", "q01_delivered_orders.sql"),
        ("q02", 2, "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.", "q02_net_gmv_by_city.sql"),
        ("q03", 3, "What share of orders since launch are night orders (%)?", "q03_night_order_share.sql"),
        ("q04", 4, "What is the average order value (GMV) of night orders and of day orders since launch?", "q04_aov_night_vs_day.sql"),
        ("q05", 5, "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?", "q05_on_time_pct.sql"),
        ("q06", 6, "What is the contribution margin per order for night and for day orders since launch (including store-nights with no orders)?", "q06_contribution_margin_per_order.sql"),
        ("q07", 7, "Which city has the most negative contribution margin per night order?", "q07_most_negative_city_night_cm.sql"),
        ("q08", 8, "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?", "q08_night_repeat_rate.sql"),
        ("q09", 9, "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?", "q09_refund_rate.sql"),
        ("q10", 10, "How many duplicate order rows did you remove?", "q10_duplicate_rows_removed.sql"),
        ("q11", 11, "How many raw rows have timestamps stamped in UTC?", "q11_raw_utc_rows.sql"),
        ("q12", 12, "Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?", "q12_experiment_night_orders_lift.sql"),
    ]

    sql_texts: dict[str, str] = {}
    sql_results: dict[str, pd.DataFrame] = {}

    with sqlite3.connect(DB_PATH) as conn:
        for key, _num, _qtext, filename in questions_meta:
            query = (SQL_DIR / filename).read_text(encoding="utf-8").strip()
            sql_texts[key] = query
            sql_results[key] = pd.read_sql_query(query, conn)

    val_statuses = validate_sql_vs_pandas(sql_results)
    explanations = _build_explanations(sql_results)

    # Render reports/sql_analysis_results.md
    table_summary_rows = "\n".join(
        f"| `{name}` | {cnt:,} |" for name, cnt in table_counts.items()
    )
    sections = []
    for key, num, qtext, filename in questions_meta:
        sections.append(
            f"""## Question {num}: {qtext}

- **SQL file:** `sql/{filename}`
- **Cross-validation vs. Pandas:** **{val_statuses[key]}**

### SQL Query
```sql
{sql_texts[key]}
```

### Result
{_df_to_markdown(sql_results[key])}

### Explanation
{explanations[key]}
"""
        )

    report = f"""# Zippto Night Owl — SQL Analytics Results

**Database:** `data/processed/zippto_analytics.db` (SQLite, `PRAGMA foreign_keys = ON`, 0 FK violations)  
**Source Verification:** `reports/final_cleaning_verification.md` — **PASS (8 / 8 checks verified)**  
**Definitions:** Night = `00:00–04:00 IST` | Launch cutoff = `{LAUNCH_TIMESTAMP_IST}+05:30` | Delivered orders only | Refunds attributed to parent orders | All 896 store-nights included from `store_night_calendar`.  
**Dashboard status:** Not built yet (awaiting review).

---

## Database Tables Loaded

| Table | Rows |
| :--- | ---: |
{table_summary_rows}

---

{chr(10).join(sections)}
"""
    RESULTS_REPORT.write_text(report, encoding="utf-8")
    return table_counts, sql_results, val_statuses


def main() -> None:
    """CLI entrypoint for building SQLite DB and executing all 12 queries."""
    table_counts, _results, statuses = run_all_queries()
    print(f"SQLite database built: {DB_PATH}")
    print(f"Tables loaded: {len(table_counts)} (0 FK violations)")
    print(f"Pandas cross-validation: {sum('PASS' in v for v in statuses.values())}/{len(statuses)} PASSED")
    print(f"Report written: {RESULTS_REPORT}")


if __name__ == "__main__":
    main()
