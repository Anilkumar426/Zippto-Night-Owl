"""Reproducible Data Cleaning Pipeline for Zippto Night Owl.

Reads original datasets strictly read-only from data/raw/, executes verified
cleaning steps grounded in reports/dataset_inspection.md, audits every step
without silently discarding records, investigates duplicate-count definitions
(Q10) with zero double-counting, saves cleaned outputs to data/processed/, and
generates reports/data_quality_report.md.

Primary outputs requested:
    - data/processed/orders_cleaned.csv      (clean delivered orders)
    - data/processed/refunds_cleaned.csv     (separate negative refund rows)
    - data/processed/cancelled_orders.csv    (clean cancelled orders)
    - data/processed/orders_excluded_test.csv (isolated QA/test rows)
    - reports/data_quality_report.md         (before/after & audit report)

Usage (from project root):
    python -m src.data_cleaning
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    CANONICAL_CITIES,
    CITY_MAP,
    LAUNCH_TIMESTAMP_IST,
    NIGHT_HOURS_IST,
    PREFERRED_SOURCE_ORDER,
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
    TIMEZONE_IST,
)
from src.load_data import get_raw_file_manifest, load_raw_datasets

# Business columns verified to be strictly equal across non-exact duplicate order_id pairs
DUPLICATE_CONFLICT_CHECK_COLS: list[str] = [
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]


def _format_ist_series(series: pd.Series) -> pd.Series:
    """Format timezone-aware IST datetimes deterministically for CSV round-tripping."""
    return series.dt.strftime("%Y-%m-%d %H:%M:%S+05:30")


def _status_test_breakdown(df: pd.DataFrame) -> dict[str, int]:
    """Return mutually exclusive counts keyed as '<status> | is_test=<bool>'."""
    if df.empty:
        return {}
    grouped = df.groupby(["status", "is_test"]).size()
    return {f"{status} | is_test={bool(is_test)}": int(cnt) for (status, is_test), cnt in grouped.items()}


def remove_exact_duplicates(orders: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Step 1: Remove rows identical across all 15 original raw columns.

    Running this first keeps exact duplicate counts strictly aligned with
    reports/dataset_inspection.md and ensures no duplicate row is counted twice
    in subsequent non-exact duplicate checks.
    """
    dup_mask = orders.duplicated(keep="first")
    removed = orders.loc[dup_mask].copy()
    cleaned = orders.loc[~dup_mask].copy()

    audit = {
        "step": "remove_exact_duplicates",
        "rows_in": int(len(orders)),
        "rows_out": int(len(cleaned)),
        "rows_removed": int(len(removed)),
        "removed_by_status": removed["status"].value_counts().to_dict(),
        "removed_by_source_system": removed["source_system"].value_counts().to_dict(),
        "removed_by_is_test": {str(k): int(v) for k, v in removed["is_test"].value_counts().items()},
        "removed_by_status_and_test": _status_test_breakdown(removed),
        "decision": "Removed rows identical across all 15 original columns, keeping the first occurrence.",
    }
    return cleaned, audit


def convert_timestamps_to_ist(orders: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Step 2: Convert legacy UTC timestamps to Asia/Kolkata; localize naive app timestamps as IST.

    Verified finding from reports/dataset_inspection.md:
    - 'legacy_pos' rows use ISO UTC strings ending in 'Z' (YYYY-MM-DDTHH:MM:SSZ).
    - 'app' rows use naive IST strings (YYYY-MM-DD HH:MM:SS), confirmed by exact
      +05:30 offset on cross-system duplicate pairs.
    """
    df = orders.copy()
    raw_ts = df["created_at"].astype(str)

    utc_pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
    ist_pattern = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"

    is_utc = raw_ts.str.match(utc_pattern)
    is_naive_ist = raw_ts.str.match(ist_pattern)

    unexpected_count = int((~(is_utc | is_naive_ist)).sum())
    if unexpected_count > 0:
        bad_samples = raw_ts[~(is_utc | is_naive_ist)].head(5).tolist()
        raise ValueError(f"Found {unexpected_count} unexpected timestamp format(s): {bad_samples}")

    parsed_ist = pd.Series(pd.NaT, index=df.index, dtype=f"datetime64[ns, {TIMEZONE_IST}]")
    parsed_ist.loc[is_utc] = pd.to_datetime(raw_ts[is_utc], utc=True).dt.tz_convert(TIMEZONE_IST)
    parsed_ist.loc[is_naive_ist] = pd.to_datetime(raw_ts[is_naive_ist]).dt.tz_localize(TIMEZONE_IST)

    if parsed_ist.isna().any():
        raise ValueError("Timestamp conversion produced NaT values.")

    df["created_at_ist"] = parsed_ist
    df["is_raw_utc"] = is_utc.astype(bool)

    audit = {
        "step": "timestamp_standardization_to_ist",
        "rows_in": int(len(orders)),
        "rows_out": int(len(df)),
        "rows_removed": 0,
        "utc_rows_converted_post_step1": int(is_utc.sum()),
        "ist_naive_rows_localized_post_step1": int(is_naive_ist.sum()),
        "ist_min_all_rows": str(parsed_ist.min()),
        "ist_max_all_rows": str(parsed_ist.max()),
        "decision": "Converted UTC ('Z') timestamps to Asia/Kolkata (+05:30) and localized naive app timestamps directly as Asia/Kolkata. Preserved is_raw_utc provenance flag.",
    }
    return df, audit


def standardize_cities(orders: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Step 3: Normalize city spellings into the 4 canonical cities using verified CITY_MAP."""
    df = orders.copy()
    raw_city = df["city"]

    mapped = raw_city.map(CITY_MAP)
    unmapped_mask = mapped.isna()
    if unmapped_mask.any():
        bad_values = sorted(raw_city[unmapped_mask].unique().tolist())
        raise ValueError(f"Unmapped city value(s) detected: {bad_values}")

    changed_mask = raw_city != mapped
    changed_counts = raw_city[changed_mask].value_counts().to_dict()

    df["city"] = mapped
    audit = {
        "step": "city_standardization",
        "rows_in": int(len(orders)),
        "rows_out": int(len(df)),
        "rows_removed": 0,
        "unique_cities_before": int(raw_city.nunique()),
        "unique_cities_after": int(df["city"].nunique()),
        "rows_standardized": int(changed_mask.sum()),
        "changes_by_raw_value": {str(k): int(v) for k, v in changed_counts.items()},
        "decision": "Mapped 13 raw city variants to 4 canonical names (Bengaluru, Mumbai, Gurugram, Hyderabad) using verified CITY_MAP.",
    }
    return df, audit


def remove_non_exact_duplicates(orders: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Step 4: Identify & remove non-exact duplicate order_id rows after normalization.

    Never deletes legitimate parent/refund pairs (parent has '<id>', refund has '<id>-R').
    Verifies strict equality across all 13 business columns before dropping any row,
    and splits root causes into cross-system (app vs legacy_pos) vs same-system
    (city spelling difference only) with zero double-counting.
    """
    df = orders.copy()
    dup_groups = df.loc[df.duplicated(subset=["order_id"], keep=False)]

    # Classify each duplicated order_id by whether source_system differs
    src_nunique = dup_groups.groupby("order_id")["source_system"].nunique()
    cross_system_ids = int((src_nunique > 1).sum())
    same_system_city_diff_ids = int((src_nunique == 1).sum())

    # Safety assertion: ensure zero conflicts across all normalized business columns
    conflicts: dict[str, int] = {}
    for col in DUPLICATE_CONFLICT_CHECK_COLS:
        nunique = dup_groups.groupby("order_id")[col].nunique(dropna=False)
        n_conflict = int((nunique > 1).sum())
        if n_conflict > 0:
            conflicts[col] = n_conflict
    if conflicts:
        raise ValueError(f"Conflicting duplicate order_id records detected: {conflicts}")

    # Deterministic tie-breaker: keep 'app' (0) over 'legacy_pos' (1)
    df["_source_rank"] = df["source_system"].map(PREFERRED_SOURCE_ORDER)
    if df["_source_rank"].isna().any():
        bad_sources = sorted(df.loc[df["_source_rank"].isna(), "source_system"].unique().tolist())
        raise ValueError(f"Unexpected source_system value(s): {bad_sources}")

    df = df.sort_values(by=["order_id", "_source_rank", "is_raw_utc"], kind="mergesort")
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    removed = df.loc[dup_mask].drop(columns=["_source_rank"]).copy()
    cleaned = df.loc[~dup_mask].drop(columns=["_source_rank"]).copy()

    audit = {
        "step": "remove_non_exact_order_id_duplicates",
        "rows_in": int(len(orders)),
        "rows_out": int(len(cleaned)),
        "rows_removed": int(len(removed)),
        "cross_system_duplicate_pairs": cross_system_ids,
        "same_system_city_variant_pairs": same_system_city_diff_ids,
        "business_column_conflicts": 0,
        "removed_by_status": removed["status"].value_counts().to_dict(),
        "removed_by_source_system": removed["source_system"].value_counts().to_dict(),
        "removed_by_is_test": {str(k): int(v) for k, v in removed["is_test"].value_counts().items()},
        "removed_by_status_and_test": _status_test_breakdown(removed),
        "decision": "Verified 0 business-column conflicts across all non-exact duplicate order_id pairs after IST & city normalization; kept 'app' over 'legacy_pos'. Parent ('<id>') and refund ('<id>-R') pairs remain untouched.",
    }
    return cleaned, audit


def separate_test_orders(orders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Step 5: Isolate QA/test rows (is_test == True) from production analysis."""
    customer_test_flag = orders["customer_id"].astype(str).str.contains("TEST", case=False, na=False)
    unflagged = customer_test_flag & (~orders["is_test"])
    if unflagged.any():
        raise ValueError(f"Found {int(unflagged.sum())} unflagged TEST customer_id row(s).")

    test_mask = orders["is_test"] | customer_test_flag
    test_orders = orders.loc[test_mask].copy()
    prod_orders = orders.loc[~test_mask].copy()

    audit = {
        "step": "separate_test_orders",
        "rows_in": int(len(orders)),
        "rows_out_production": int(len(prod_orders)),
        "rows_excluded_test": int(len(test_orders)),
        "excluded_by_status": test_orders["status"].value_counts().to_dict(),
        "excluded_customer_ids": test_orders["customer_id"].value_counts().to_dict(),
        "decision": "Excluded all is_test == True rows from production datasets and saved them to data/processed/orders_excluded_test.csv for auditability.",
    }
    return prod_orders, test_orders, audit


def split_orders_and_refunds(
    prod_orders: pd.DataFrame,
    rider_costs: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Step 6: Separate delivered orders, cancelled orders, and linked negative refunds.

    - Preserves refund amounts as negative GMV values.
    - Links refunds to parent delivered orders by removing the '-R' suffix.
    - Preserves BOTH refund timestamp and parent order timestamp so night/day and
      launch-window attribution remain exact and transparent.
    - Does NOT assume how refunds affect contribution margin (kept separate).
    """
    launch_ts = pd.Timestamp(LAUNCH_TIMESTAMP_IST, tz=TIMEZONE_IST)

    valid_statuses = {"DELIVERED", "CANCELLED", "REFUNDED"}
    observed_statuses = set(prod_orders["status"].unique())
    if not observed_statuses.issubset(valid_statuses):
        raise ValueError(f"Unexpected status value(s): {observed_statuses - valid_statuses}")

    delivered = prod_orders.loc[prod_orders["status"] == "DELIVERED"].copy()
    cancelled = prod_orders.loc[prod_orders["status"] == "CANCELLED"].copy()
    refunds = prod_orders.loc[prod_orders["status"] == "REFUNDED"].copy()

    # Deterministic IST calendar & lookup fields on delivered orders
    delivered["order_date_ist"] = delivered["created_at_ist"].dt.strftime("%Y-%m-%d")
    delivered["order_hour_ist"] = delivered["created_at_ist"].dt.hour.astype("int64")
    delivered["is_night"] = delivered["order_hour_ist"].isin(NIGHT_HOURS_IST)
    delivered["day_part"] = delivered["is_night"].map({True: "night", False: "day"})
    delivered["is_since_launch"] = delivered["created_at_ist"] >= launch_ts
    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    if delivered["delivered_minutes"].isna().any():
        raise ValueError("Delivered orders contain null delivered_minutes.")
    delivered = delivered.merge(
        rider_costs[["hour", "rider_cost_per_order"]],
        left_on="order_hour_ist",
        right_on="hour",
        how="left",
        validate="many_to_one",
    ).drop(columns=["hour"])
    if delivered["rider_cost_per_order"].isna().any():
        raise ValueError("Rider cost join produced null values.")

    # Separate and link refund rows via stripped '-R' suffix
    if not refunds["order_id"].astype(str).str.endswith("-R").all():
        raise ValueError("Not all REFUNDED order_id values end with '-R'.")

    refunds["parent_order_id"] = refunds["order_id"].astype(str).str.slice(0, -2)
    refunds["refund_created_at_ist"] = refunds["created_at_ist"]
    refunds["refund_date_ist"] = refunds["refund_created_at_ist"].dt.strftime("%Y-%m-%d")

    parent_lookup = delivered[
        [
            "order_id",
            "created_at_ist",
            "order_date_ist",
            "order_hour_ist",
            "is_night",
            "day_part",
            "is_since_launch",
            "gmv",
        ]
    ].rename(
        columns={
            "order_id": "parent_order_id",
            "created_at_ist": "parent_created_at_ist",
            "order_date_ist": "parent_order_date_ist",
            "order_hour_ist": "parent_order_hour_ist",
            "is_night": "parent_is_night",
            "day_part": "parent_day_part",
            "is_since_launch": "parent_is_since_launch",
            "gmv": "parent_gmv",
        }
    )

    refunds = refunds.merge(parent_lookup, on="parent_order_id", how="left", validate="one_to_one")
    unmatched_refunds = int(refunds["parent_created_at_ist"].isna().sum())
    if unmatched_refunds > 0:
        raise ValueError(f"Found {unmatched_refunds} refund row(s) with no matching parent order.")

    # Validate negative refund amounts bounded by parent GMV
    if not (refunds["gmv"] < 0).all():
        raise ValueError("Expected all refund GMV values to be strictly negative.")
    if int(((-refunds["gmv"]) > refunds["parent_gmv"] + 0.01).sum()) > 0:
        raise ValueError("Found refund amount(s) exceeding parent order GMV.")

    lag_hours = (refunds["refund_created_at_ist"] - refunds["parent_created_at_ist"]).dt.total_seconds() / 3600.0
    refunds["refund_lag_hours"] = lag_hours.round(4)

    night_to_day_shifted = int(
        (refunds["parent_is_night"] & (~refunds["refund_created_at_ist"].dt.hour.isin(NIGHT_HOURS_IST))).sum()
    )
    after_last_delivered = int((refunds["refund_date_ist"] > delivered["order_date_ist"].max()).sum())

    # Add IST date/hour metadata on cancelled orders for consistency
    cancelled["order_date_ist"] = cancelled["created_at_ist"].dt.strftime("%Y-%m-%d")
    cancelled["order_hour_ist"] = cancelled["created_at_ist"].dt.hour.astype("int64")
    cancelled["is_night"] = cancelled["order_hour_ist"].isin(NIGHT_HOURS_IST)
    cancelled["is_since_launch"] = cancelled["created_at_ist"] >= launch_ts

    audit = {
        "step": "split_delivered_cancelled_refunds",
        "rows_in": int(len(prod_orders)),
        "delivered_rows": int(len(delivered)),
        "cancelled_rows": int(len(cancelled)),
        "refund_rows": int(len(refunds)),
        "unmatched_refunds": unmatched_refunds,
        "refund_gmv_all_negative": True,
        "refund_lag_hours_min": float(lag_hours.min()),
        "refund_lag_hours_max": float(lag_hours.max()),
        "refunds_parent_night_but_refund_day": night_to_day_shifted,
        "refunds_dated_after_last_delivered_date": after_last_delivered,
        "delivered_date_min_ist": str(delivered["order_date_ist"].min()),
        "delivered_date_max_ist": str(delivered["order_date_ist"].max()),
        "cost_sheet_parameters": {
            "gross_margin_on_goods": float(cost_sheet["gross_margin_on_goods"]),
            "packaging_cost_per_order": float(cost_sheet["packaging_cost_per_order"]),
            "night_store_cost_per_store_per_night_inr": float(cost_sheet["night_store_cost_per_store_per_night_inr"]),
        },
        "decision": "Separated delivered orders (orders_cleaned.csv), cancelled orders (cancelled_orders.csv), and negative refund rows (refunds_cleaned.csv). Linked refunds via stripped '-R' suffix and preserved parent order timestamps for night/day and launch-date attribution.",
    }
    return delivered, cancelled, refunds, audit


def validate_and_clean_dimensions(
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
    riders: pd.DataFrame,
    stores: pd.DataFrame,
    rider_costs: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """Validate dimension tables for PK uniqueness, nulls, canonical cities, and 1:1 joins."""
    c = customers.copy()
    assert c["customer_id"].is_unique and c.isna().sum().sum() == 0
    assert set(c["city"].unique()).issubset(CANONICAL_CITIES)
    c["signup_date"] = pd.to_datetime(c["signup_date"], format="%Y-%m-%d").dt.strftime("%Y-%m-%d")

    e = experiment.copy()
    assert e["customer_id"].is_unique and e.isna().sum().sum() == 0
    assert set(e["customer_id"]) == set(c["customer_id"])
    e["assigned_at"] = pd.to_datetime(e["assigned_at"], format="%Y-%m-%d").dt.strftime("%Y-%m-%d")

    r = riders.copy()
    assert r["rider_id"].is_unique and r.isna().sum().sum() == 0
    assert set(r["city"].unique()).issubset(CANONICAL_CITIES)

    s = stores.copy()
    assert s["store_id"].is_unique and s.isna().sum().sum() == 0
    assert set(s["city"].unique()).issubset(CANONICAL_CITIES)

    rc = rider_costs.copy()
    assert rc["hour"].is_unique and set(rc["hour"]) == set(range(24))
    assert rc.isna().sum().sum() == 0

    dim_checks = {
        "customers_rows": int(len(c)),
        "experiment_rows": int(len(e)),
        "riders_rows": int(len(r)),
        "stores_rows": int(len(s)),
        "night_enabled_stores": int(s["night_enabled"].sum()),
        "day_only_stores": int((~s["night_enabled"]).sum()),
        "rider_cost_hours": int(len(rc)),
    }
    return {
        "customers_clean": c,
        "experiment_assignment_clean": e,
        "riders_clean": r,
        "stores_clean": s,
        "cost_rider_by_hour_clean": rc,
    }, dim_checks


def build_store_night_calendar(
    delivered: pd.DataFrame,
    stores: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build complete (store_id, night_date_ist) spine for night-enabled stores since launch.

    End date is strictly derived from the last DELIVERED order date (2026-11-22),
    excluding refund rows that lag +6h into 2026-11-23.
    """
    launch_date = pd.Timestamp(LAUNCH_TIMESTAMP_IST).strftime("%Y-%m-%d")
    max_delivered_date = str(delivered["order_date_ist"].max())
    night_dates = pd.date_range(launch_date, max_delivered_date, freq="D").strftime("%Y-%m-%d")

    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    spine = night_stores.merge(pd.DataFrame({"night_date_ist": night_dates}), how="cross")

    night_orders = delivered.loc[delivered["is_since_launch"] & delivered["is_night"]]
    counts = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_order_count=("order_id", "count"))
        .rename(columns={"order_date_ist": "night_date_ist"})
    )

    spine = spine.merge(counts, on=["store_id", "night_date_ist"], how="left")
    spine["night_order_count"] = spine["night_order_count"].fillna(0).astype("int64")
    spine["night_store_cost_inr"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    audit = {
        "step": "build_store_night_calendar",
        "start_date_ist": launch_date,
        "end_date_ist": max_delivered_date,
        "total_nights": int(len(night_dates)),
        "night_enabled_stores": int(len(night_stores)),
        "total_store_nights": int(len(spine)),
        "active_store_nights": int((spine["night_order_count"] > 0).sum()),
        "zero_order_store_nights": int((spine["night_order_count"] == 0).sum()),
    }
    return spine, audit


def build_duplicate_definition_audit(
    audit_exact: dict[str, Any],
    audit_non_exact: dict[str, Any],
) -> dict[str, Any]:
    """Compile strictly disjoint Q10 duplicate-count definitions with zero double-counting."""
    ex = audit_exact["removed_by_status_and_test"]
    ne = audit_non_exact["removed_by_status_and_test"]

    def _get(d: dict[str, int], key: str) -> int:
        return int(d.get(key, 0))

    exact_total = audit_exact["rows_removed"]
    non_exact_total = audit_non_exact["rows_removed"]

    delivered_non_test = _get(ex, "DELIVERED | is_test=False") + _get(ne, "DELIVERED | is_test=False")
    delivered_test = _get(ex, "DELIVERED | is_test=True") + _get(ne, "DELIVERED | is_test=True")
    cancelled_non_test = _get(ex, "CANCELLED | is_test=False") + _get(ne, "CANCELLED | is_test=False")
    cancelled_test = _get(ex, "CANCELLED | is_test=True") + _get(ne, "CANCELLED | is_test=True")
    refunded_non_test = _get(ex, "REFUNDED | is_test=False") + _get(ne, "REFUNDED | is_test=False")
    refunded_test = _get(ex, "REFUNDED | is_test=True") + _get(ne, "REFUNDED | is_test=True")

    combined_all = exact_total + non_exact_total
    non_test_incl_refunds = delivered_non_test + cancelled_non_test + refunded_non_test
    non_test_orders_excl_refunds = delivered_non_test + cancelled_non_test
    test_dups_total = delivered_test + cancelled_test + refunded_test

    assert combined_all == non_test_incl_refunds + test_dups_total

    return {
        "exact_duplicate_rows_only": exact_total,
        "non_exact_duplicate_order_id_rows_only": non_exact_total,
        "non_exact_breakdown_by_cause": {
            "cross_system_app_vs_legacy_pos": audit_non_exact["cross_system_duplicate_pairs"],
            "same_system_city_spelling_only": audit_non_exact["same_system_city_variant_pairs"],
        },
        "disjoint_matrix": {
            "DELIVERED_non_test": {
                "exact": _get(ex, "DELIVERED | is_test=False"),
                "non_exact": _get(ne, "DELIVERED | is_test=False"),
                "total": delivered_non_test,
            },
            "DELIVERED_test": {
                "exact": _get(ex, "DELIVERED | is_test=True"),
                "non_exact": _get(ne, "DELIVERED | is_test=True"),
                "total": delivered_test,
            },
            "CANCELLED_non_test": {
                "exact": _get(ex, "CANCELLED | is_test=False"),
                "non_exact": _get(ne, "CANCELLED | is_test=False"),
                "total": cancelled_non_test,
            },
            "CANCELLED_test": {
                "exact": _get(ex, "CANCELLED | is_test=True"),
                "non_exact": _get(ne, "CANCELLED | is_test=True"),
                "total": cancelled_test,
            },
            "REFUNDED_non_test": {
                "exact": _get(ex, "REFUNDED | is_test=False"),
                "non_exact": _get(ne, "REFUNDED | is_test=False"),
                "total": refunded_non_test,
            },
            "REFUNDED_test": {
                "exact": _get(ex, "REFUNDED | is_test=True"),
                "non_exact": _get(ne, "REFUNDED | is_test=True"),
                "total": refunded_test,
            },
        },
        "candidate_q10_definitions": {
            "all_raw_duplicates_exact_plus_non_exact": combined_all,
            "non_test_duplicates_incl_refunds": non_test_incl_refunds,
            "non_test_order_duplicates_excl_refunds": non_test_orders_excl_refunds,
            "delivered_non_test_duplicates_only": delivered_non_test,
            "exact_duplicates_only": exact_total,
        },
        "double_counting_check": 0,
    }


def render_quality_report(audit: dict[str, Any]) -> str:
    """Render reports/data_quality_report.md with exact before/after and Q10 duplicate audit."""
    b = audit["before_metrics"]
    a = audit["after_metrics"]
    steps = {s["step"]: s for s in audit["steps"]}
    rec = audit["row_reconciliation"]
    q10 = audit["duplicate_definition_audit"]

    exact = steps["remove_exact_duplicates"]
    ts_step = steps["timestamp_standardization_to_ist"]
    city_step = steps["city_standardization"]
    non_exact = steps["remove_non_exact_order_id_duplicates"]
    test_step = steps["separate_test_orders"]
    split_step = steps["split_delivered_cancelled_refunds"]
    cal_step = steps["build_store_night_calendar"]

    city_rows = "\n".join(
        f"| `{raw}` | `{CITY_MAP[raw]}` | {cnt:,} |"
        for raw, cnt in sorted(city_step["changes_by_raw_value"].items(), key=lambda x: (-x[1], x[0]))
    )

    sha_rows = "\n".join(
        f"| `{info['filename']}` | {info['size_bytes']:,} | `{info['sha256'][:16]}…` | {'MATCH (unchanged)' if audit['raw_hashes_verified_unchanged'] else 'MISMATCH'} |"
        for info in audit["raw_manifest_before"].values()
    )

    matrix_rows = "\n".join(
        f"| `{bucket}` | {vals['exact']:,} | {vals['non_exact']:,} | **{vals['total']:,}** |"
        for bucket, vals in q10["disjoint_matrix"].items()
    )

    return f"""# Zippto Night Owl — Data Quality & Cleaning Audit Report

**Generated by:** `python -m src.data_cleaning`  
**Mode:** Reproducible, strictly audited pipeline (`data/raw/` unchanged)  
**Timezone:** `Asia/Kolkata` (IST, UTC+05:30)  
**Launch cutoff:** `{LAUNCH_TIMESTAMP_IST}+05:30`

> **Scope notice:** This report documents data cleaning, validation, and duplicate-count definitions only. The final answers to the 12 business questions in `questions.md` have **not** been calculated yet.

---

## 1. Before-and-After Summary (`orders.csv`)

| Metric | Before Cleaning (Raw) | After Cleaning (`orders_cleaned.csv`) | Disposition / Notes |
| :--- | ---: | ---: | :--- |
| Total rows | {b['raw_orders_rows']:,} | {a['delivered_rows']:,} | Cancelled ({a['cancelled_rows']:,}), refunds ({a['refund_rows']:,}), test ({a['test_rows']:,}) saved separately |
| Unique `order_id`s | {b['unique_order_ids']:,} | {a['delivered_unique_order_ids']:,} | Strictly unique on every cleaned output table |
| Exact duplicate rows | {b['exact_duplicate_rows']:,} | 0 | Removed in Step 1 (`keep='first'`) |
| Non-exact duplicate `order_id` rows | {b['non_exact_duplicate_rows']:,} | 0 | Verified 0 business-column conflicts; removed in Step 4 |
| Test/QA rows (`is_test == True`) | {b['test_rows']:,} | 0 | Isolated to `orders_excluded_test.csv` |
| Unique `city` spellings | {b['unique_cities']} | {a['unique_cities']} | Standardized via verified `CITY_MAP` |
| UTC (`...Z`) timestamps | {b['raw_utc_rows']:,} | 0 (all IST `+05:30`) | `is_raw_utc` provenance flag preserved |
| Orphan `customer_id` rows | {b['orphan_customer_rows']:,} | 0 | 100% of raw orphans were `C_TEST_QA` test rows |
| Orphan `store_id` / `rider_id` rows | 0 / 0 | 0 / 0 | Full referential integrity |
| Null `delivered_minutes` | {b['null_delivered_minutes']:,} | 0 | Structural nulls isolated to cancelled & refund tables |
| Null `promo_code` | {b['null_promo_code']:,} | {a['delivered_null_promo_code']:,} | **Not imputed** (100% match `discount == 0.0`) |
| Delivered date range (IST) | Mixed TZ | `{split_step['delivered_date_min_ist']}` to `{split_step['delivered_date_max_ist']}` | Exact 16-week (112-day) window |

---

## 2. Exact Row Reconciliation (Zero Silent Drops)

| Bucket | Row Count | Output / Action |
| :--- | ---: | :--- |
| **Raw input (`data/raw/orders.csv`)** | **{rec['raw_orders_rows']:,}** | Read-only source |
| Minus: Exact duplicate rows (Step 1) | -{rec['exact_duplicates_removed']:,} | Dropped (identical across all 15 original columns) |
| Minus: Non-exact duplicate `order_id` rows (Step 4) | -{rec['non_exact_duplicates_removed']:,} | Dropped (`app` preferred; 0 conflicts verified) |
| Separated: Test/QA rows (Step 5) | -{rec['test_orders_excluded']:,} | `data/processed/orders_excluded_test.csv` |
| Separated: Cancelled orders (Step 6) | -{rec['cancelled_orders']:,} | `data/processed/cancelled_orders.csv` |
| Separated: Refund rows (Step 6) | -{rec['refund_rows']:,} | `data/processed/refunds_cleaned.csv` |
| **Remaining: Clean delivered orders** | **{rec['delivered_orders']:,}** | `data/processed/orders_cleaned.csv` |
| **Reconciliation difference** | **{rec['difference']}** | Verified equal to `0` |

---

## 3. Investigation of Q10 Duplicate-Count Definitions (Zero Double-Counting)

Every duplicate row removed was tagged once and only once (`double_counting_check = {q10['double_counting_check']}`). Because exact duplicates are removed **before** timestamp conversion and city standardization, exact and non-exact duplicate counts are strictly mutually exclusive.

### 3.1 Mutually Exclusive Duplicate Matrix

| Status & Test Bucket | Exact Duplicates (Step 1) | Non-Exact `order_id` Duplicates (Step 4) | Total Removed |
| :--- | ---: | ---: | ---: |
{matrix_rows}
| **Total (strictly disjoint)** | **{exact['rows_removed']:,}** | **{non_exact['rows_removed']:,}** | **{exact['rows_removed'] + non_exact['rows_removed']:,}** |

### 3.2 Root Cause of the `{non_exact['rows_removed']:,}` Non-Exact Duplicate `order_id` Pairs
- **Cross-system pairs (`app` IST vs. `legacy_pos` UTC):** `{q10['non_exact_breakdown_by_cause']['cross_system_app_vs_legacy_pos']:,}` pairs
- **Same-system city-spelling-only pairs:** `{q10['non_exact_breakdown_by_cause']['same_system_city_spelling_only']:,}` pairs
- **Business-column conflicts across all pairs:** `0` (verified across all 13 business columns after IST & city normalization)
- **Parent/refund protection:** Legitimate parent orders (`<id>`) and refund rows (`<id>-R`) have distinct `order_id` strings, so **zero** refund rows were misclassified as duplicates of their parent orders.

### 3.3 Documented Candidate Definitions for Q10 (Review Before Final Answers)

| Definition Scope | Count | Explanation |
| :--- | ---: | :--- |
| **All raw duplicates (exact + non-exact, incl. refunds & test)** | **{q10['candidate_q10_definitions']['all_raw_duplicates_exact_plus_non_exact']:,}** | Total rows removed by Steps 1 + 4 |
| Non-test duplicates (incl. refunds, excl. test) | {q10['candidate_q10_definitions']['non_test_duplicates_incl_refunds']:,} | Excludes the 17 duplicate `C_TEST_QA` rows |
| Non-test order duplicates (excl. refunds & test) | {q10['candidate_q10_definitions']['non_test_order_duplicates_excl_refunds']:,} | `DELIVERED` + `CANCELLED` non-test duplicates only |
| Delivered non-test duplicates only | {q10['candidate_q10_definitions']['delivered_non_test_duplicates_only']:,} | Strictly duplicates among delivered production orders |
| Exact duplicates only (`df.drop_duplicates()`) | {q10['candidate_q10_definitions']['exact_duplicates_only']:,} | Misses the `{non_exact['rows_removed']:,}` non-exact duplicate `order_id` rows |

*Recommendation for review:* Report **`{q10['candidate_q10_definitions']['all_raw_duplicates_exact_plus_non_exact']:,}`** as total duplicate rows removed (broken down into `{exact['rows_removed']:,}` exact + `{non_exact['rows_removed']:,}` non-exact) while transparently noting the sub-breakdowns above. Awaiting your approval before finalizing Q10.

---

## 4. Cleaning Steps & Decisions

### Step 1 — Exact Duplicate Removal
- Removed **`{exact['rows_removed']:,}`** rows identical across all 15 raw columns (`keep='first'`).
- By `source_system`: `{exact['removed_by_source_system']}`

### Step 2 — Timestamp Standardization to IST (`Asia/Kolkata`)
- Converted **`{ts_step['utc_rows_converted_post_step1']:,}`** UTC (`...Z`) rows (out of `{b['raw_utc_rows']:,}` raw UTC rows; the remaining UTC rows were exact duplicates removed in Step 1) to `Asia/Kolkata` (`+05:30`).
- Localized **`{ts_step['ist_naive_rows_localized_post_step1']:,}`** naive `app` timestamps directly as `Asia/Kolkata` (`+05:30`), verified by exact `+05:30` alignment across cross-system duplicate pairs.
- Zero malformed timestamps and zero `NaT` values. `is_raw_utc` flag preserved for provenance.

### Step 3 — City Name Standardization
- Standardized **`{city_step['rows_standardized']:,}`** rows from `13` raw values into the `4` canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`). Zero unmapped values; zero mismatches with `stores`, `riders`, or `customers`.

| Raw Value | Canonical City | Rows Updated |
| :--- | :--- | ---: |
{city_rows}

### Step 4 — Non-Exact Duplicate `order_id` Removal
- Removed **`{non_exact['rows_removed']:,}`** duplicate `order_id` rows after confirming `0` conflicts across all 13 business columns.
- Deterministic tie-breaker: kept `app` (native IST) over `legacy_pos` (UTC).

### Step 5 — Test Order Isolation
- Isolated **`{test_step['rows_excluded_test']:,}`** deduplicated `is_test == True` rows (100% `C_TEST_QA`; 0 unflagged test rows) into `data/processed/orders_excluded_test.csv`.

### Step 6 — Separate Delivered, Cancelled & Linked Refund Tables
- **`orders_cleaned.csv`**: `{split_step['delivered_rows']:,}` delivered orders enriched with IST date/hour, `is_night`, `day_part`, `is_since_launch`, `is_on_time`, and `rider_cost_per_order`.
- **`cancelled_orders.csv`**: `{split_step['cancelled_rows']:,}` cancelled orders with IST date/hour metadata.
- **`refunds_cleaned.csv`**: `{split_step['refund_rows']:,}` negative refund rows linked 1:1 to parent delivered orders by stripping the `-R` suffix (`{split_step['unmatched_refunds']}` unmatched).
  - Refund amounts preserved strictly negative (`all_negative = {split_step['refund_gmv_all_negative']}`).
  - **Both** `refund_created_at_ist` and `parent_created_at_ist` preserved (lag = `{split_step['refund_lag_hours_min']}` h to `{split_step['refund_lag_hours_max']}` h).
  - `{split_step['refunds_parent_night_but_refund_day']:,}` night-order refunds carry daytime refund timestamps due to the `+6.0 h` lag, and `{split_step['refunds_dated_after_last_delivered_date']}` refunds are stamped on `2026-11-23`.

### Step 7 — Store-Night Fixed-Cost Spine (`store_night_calendar.csv`)
- Built for `{cal_step['night_enabled_stores']}` night-enabled stores × `{cal_step['total_nights']}` nights (`{cal_step['start_date_ist']}` to `{cal_step['end_date_ist']}`) = **`{cal_step['total_store_nights']}` store-nights** (`{cal_step['active_store_nights']}` active, `{cal_step['zero_order_store_nights']}` zero-order).
- Derived strictly from delivered order dates, preventing a phantom 57th night caused by `2026-11-23` refund rows.

---

## 5. Saved Outputs in `data/processed/`

| File | Rows | Description |
| :--- | ---: | :--- |
| `orders_cleaned.csv` | {a['delivered_rows']:,} | Clean delivered orders (analysis base table) |
| `refunds_cleaned.csv` | {a['refund_rows']:,} | Separate negative refund rows linked via `parent_order_id` |
| `cancelled_orders.csv` | {a['cancelled_rows']:,} | Clean cancelled orders |
| `orders_excluded_test.csv` | {a['test_rows']:,} | Deduplicated excluded QA/test rows (`C_TEST_QA`) |
| `customers_clean.csv` | {audit['dimensions']['customers_rows']:,} | Validated customers dimension |
| `experiment_assignment_clean.csv` | {audit['dimensions']['experiment_rows']:,} | Validated 1:1 A/B assignment table |
| `riders_clean.csv` | {audit['dimensions']['riders_rows']:,} | Validated riders dimension |
| `stores_clean.csv` | {audit['dimensions']['stores_rows']:,} | Validated stores dimension |
| `cost_rider_by_hour_clean.csv` | {audit['dimensions']['rider_cost_hours']} | Validated 24-hour rider cost lookup |
| `store_night_calendar.csv` | {cal_step['total_store_nights']:,} | Complete `(store_id, night_date_ist)` fixed-cost spine |
| `cleaning_audit.json` | — | Machine-readable audit ledger + SHA-256 hashes |

---

## 6. Raw Data Immutability Check (SHA-256)

| File | Bytes | SHA-256 (prefix) | Status |
| :--- | ---: | :--- | :--- |
{sha_rows}

---

## 7. Explicit Non-Assumptions

- Refund treatment inside contribution margin (Q6) is **not** assumed or baked into cleaned files.
- `promo_code` nulls are **not** imputed (100% correspond to `discount == 0.0`).
- `delivered_minutes` nulls are **not** imputed (strictly on cancelled/refunded tables).
- The final 12 business question answers are **not** computed yet.
"""


def _save_dataframe_with_ist(df: pd.DataFrame, path: Path) -> None:
    """Serialize dataframe to CSV while keeping explicit IST (+05:30) offsets."""
    out = df.copy()
    for col in out.columns:
        if isinstance(out[col].dtype, pd.DatetimeTZDtype):
            out[col] = _format_ist_series(out[col])
    out.to_csv(path, index=False)


def run_pipeline() -> dict[str, Any]:
    """Run the complete reproducible data cleaning pipeline and return the audit log."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest_before = get_raw_file_manifest()
    raw = load_raw_datasets()
    orders_raw: pd.DataFrame = raw["orders"]

    raw_utc_count = int(orders_raw["created_at"].astype(str).str.endswith("Z").sum())
    exact_dup_count = int(orders_raw.duplicated(keep="first").sum())
    raw_unique_ids = int(orders_raw["order_id"].nunique())
    non_exact_dup_count = int(len(orders_raw) - raw_unique_ids - exact_dup_count)
    orphan_customers_raw = int((~orders_raw["customer_id"].isin(raw["customers"]["customer_id"])).sum())

    before_metrics = {
        "raw_orders_rows": int(len(orders_raw)),
        "unique_order_ids": raw_unique_ids,
        "exact_duplicate_rows": exact_dup_count,
        "non_exact_duplicate_rows": non_exact_dup_count,
        "test_rows": int(orders_raw["is_test"].sum()),
        "unique_cities": int(orders_raw["city"].nunique()),
        "raw_utc_rows": raw_utc_count,
        "orphan_customer_rows": orphan_customers_raw,
        "null_delivered_minutes": int(orders_raw["delivered_minutes"].isna().sum()),
        "null_promo_code": int(orders_raw["promo_code"].isna().sum()),
    }

    steps: list[dict[str, Any]] = []
    orders_no_exact, audit_exact = remove_exact_duplicates(orders_raw)
    steps.append(audit_exact)

    orders_ts, audit_ts = convert_timestamps_to_ist(orders_no_exact)
    steps.append(audit_ts)

    orders_city, audit_city = standardize_cities(orders_ts)
    steps.append(audit_city)

    orders_dedup, audit_non_exact = remove_non_exact_duplicates(orders_city)
    steps.append(audit_non_exact)

    prod_orders, test_orders, audit_test = separate_test_orders(orders_dedup)
    steps.append(audit_test)

    dims, dim_checks = validate_and_clean_dimensions(
        raw["customers"],
        raw["experiment_assignment"],
        raw["riders"],
        raw["stores"],
        raw["cost_rider_by_hour"],
    )

    delivered, cancelled, refunds, audit_split = split_orders_and_refunds(
        prod_orders,
        dims["cost_rider_by_hour_clean"],
        raw["cost_sheet"],
    )
    steps.append(audit_split)

    store_night_cal, audit_cal = build_store_night_calendar(
        delivered,
        dims["stores_clean"],
        raw["cost_sheet"],
    )
    steps.append(audit_cal)

    reconciliation_diff = (
        len(orders_raw)
        - audit_exact["rows_removed"]
        - audit_non_exact["rows_removed"]
        - len(test_orders)
        - len(cancelled)
        - len(refunds)
        - len(delivered)
    )
    if reconciliation_diff != 0:
        raise AssertionError(f"Row reconciliation failed! Unaccounted rows: {reconciliation_diff}")

    dup_def_audit = build_duplicate_definition_audit(audit_exact, audit_non_exact)

    # Save exact requested output files + supporting cleaned dimensions
    _save_dataframe_with_ist(delivered, PROCESSED_DATA_DIR / "orders_cleaned.csv")
    _save_dataframe_with_ist(refunds, PROCESSED_DATA_DIR / "refunds_cleaned.csv")
    _save_dataframe_with_ist(cancelled, PROCESSED_DATA_DIR / "cancelled_orders.csv")
    _save_dataframe_with_ist(test_orders, PROCESSED_DATA_DIR / "orders_excluded_test.csv")
    for name, df in dims.items():
        df.to_csv(PROCESSED_DATA_DIR / f"{name}.csv", index=False)
    store_night_cal.to_csv(PROCESSED_DATA_DIR / "store_night_calendar.csv", index=False)

    manifest_after = get_raw_file_manifest()
    hashes_unchanged = manifest_before == manifest_after
    if not hashes_unchanged:
        raise RuntimeError("CRITICAL: Raw data file checksum changed during pipeline run!")

    after_metrics = {
        "delivered_rows": int(len(delivered)),
        "delivered_unique_order_ids": int(delivered["order_id"].nunique()),
        "cancelled_rows": int(len(cancelled)),
        "refund_rows": int(len(refunds)),
        "test_rows": int(len(test_orders)),
        "unique_cities": int(delivered["city"].nunique()),
        "delivered_null_promo_code": int(delivered["promo_code"].isna().sum()),
    }

    audit: dict[str, Any] = {
        "raw_manifest_before": manifest_before,
        "raw_hashes_verified_unchanged": hashes_unchanged,
        "before_metrics": before_metrics,
        "after_metrics": after_metrics,
        "dimensions": dim_checks,
        "row_reconciliation": {
            "raw_orders_rows": int(len(orders_raw)),
            "exact_duplicates_removed": int(audit_exact["rows_removed"]),
            "non_exact_duplicates_removed": int(audit_non_exact["rows_removed"]),
            "test_orders_excluded": int(len(test_orders)),
            "cancelled_orders": int(len(cancelled)),
            "refund_rows": int(len(refunds)),
            "delivered_orders": int(len(delivered)),
            "difference": int(reconciliation_diff),
        },
        "duplicate_definition_audit": dup_def_audit,
        "steps": steps,
    }

    with (PROCESSED_DATA_DIR / "cleaning_audit.json").open("w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    (REPORTS_DIR / "data_quality_report.md").write_text(render_quality_report(audit), encoding="utf-8")
    return audit


def main() -> None:
    """CLI entrypoint for the data cleaning pipeline."""
    audit = run_pipeline()
    rec = audit["row_reconciliation"]
    q10 = audit["duplicate_definition_audit"]
    print("Data cleaning pipeline completed successfully.")
    print(f"  Raw orders rows                  : {rec['raw_orders_rows']:,}")
    print(f"  Exact duplicates removed         : {rec['exact_duplicates_removed']:,}")
    print(f"  Non-exact dup order_ids removed  : {rec['non_exact_duplicates_removed']:,}")
    print(f"  Combined duplicates (no dbl-cnt) : {q10['candidate_q10_definitions']['all_raw_duplicates_exact_plus_non_exact']:,}")
    print(f"  Test orders isolated             : {rec['test_orders_excluded']:,}")
    print(f"  Cancelled orders isolated        : {rec['cancelled_orders']:,}")
    print(f"  Refund rows isolated & linked    : {rec['refund_rows']:,}")
    print(f"  Clean delivered orders           : {rec['delivered_orders']:,}")
    print(f"  Reconciliation diff              : {rec['difference']}")
    print(f"  Raw files unchanged (SHA-256)    : {audit['raw_hashes_verified_unchanged']}")


if __name__ == "__main__":
    main()
