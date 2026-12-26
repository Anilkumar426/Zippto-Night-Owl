"""Automated validation tests for src/data_cleaning.py.

Run from project root:
    python -m pytest -v
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from src.config import CANONICAL_CITIES, PROCESSED_DATA_DIR, REPORTS_DIR
from src.load_data import get_raw_file_manifest


@pytest.fixture(scope="module")
def audit() -> dict:
    path = PROCESSED_DATA_DIR / "cleaning_audit.json"
    assert path.exists(), "cleaning_audit.json missing — run `python -m src.data_cleaning` first."
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def orders_cleaned() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "orders_cleaned.csv")


@pytest.fixture(scope="module")
def refunds_cleaned() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "refunds_cleaned.csv")


@pytest.fixture(scope="module")
def cancelled_orders() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "cancelled_orders.csv")


@pytest.fixture(scope="module")
def excluded_test() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "orders_excluded_test.csv")


@pytest.fixture(scope="module")
def customers() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "customers_clean.csv")


@pytest.fixture(scope="module")
def experiment() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "experiment_assignment_clean.csv")


@pytest.fixture(scope="module")
def riders() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "riders_clean.csv")


@pytest.fixture(scope="module")
def stores() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "stores_clean.csv")


@pytest.fixture(scope="module")
def store_night_calendar() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / "store_night_calendar.csv")


def test_required_output_files_exist() -> None:
    """All requested pipeline outputs must exist."""
    assert (PROCESSED_DATA_DIR / "orders_cleaned.csv").exists()
    assert (PROCESSED_DATA_DIR / "refunds_cleaned.csv").exists()
    assert (PROCESSED_DATA_DIR / "cancelled_orders.csv").exists()
    assert (PROCESSED_DATA_DIR / "orders_excluded_test.csv").exists()
    assert (REPORTS_DIR / "data_quality_report.md").exists()


def test_raw_files_remain_unchanged(audit: dict) -> None:
    """Raw files inside data/raw/ must be byte-for-byte unchanged."""
    assert get_raw_file_manifest() == audit["raw_manifest_before"]
    assert audit["raw_hashes_verified_unchanged"] is True


def test_row_reconciliation_no_silent_drops(
    audit: dict,
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
    cancelled_orders: pd.DataFrame,
    excluded_test: pd.DataFrame,
) -> None:
    """Every raw row must reconcile exactly to zero difference."""
    rec = audit["row_reconciliation"]
    assert rec["difference"] == 0
    accounted = (
        rec["exact_duplicates_removed"]
        + rec["non_exact_duplicates_removed"]
        + len(excluded_test)
        + len(cancelled_orders)
        + len(refunds_cleaned)
        + len(orders_cleaned)
    )
    assert accounted == rec["raw_orders_rows"]


def test_duplicate_definition_audit_no_double_counting(audit: dict) -> None:
    """Exact and non-exact duplicate counts must be strictly disjoint."""
    q10 = audit["duplicate_definition_audit"]
    assert q10["double_counting_check"] == 0
    matrix_exact = sum(v["exact"] for v in q10["disjoint_matrix"].values())
    matrix_non_exact = sum(v["non_exact"] for v in q10["disjoint_matrix"].values())
    assert matrix_exact == q10["exact_duplicate_rows_only"]
    assert matrix_non_exact == q10["non_exact_duplicate_order_id_rows_only"]
    assert (
        matrix_exact + matrix_non_exact
        == q10["candidate_q10_definitions"]["all_raw_duplicates_exact_plus_non_exact"]
    )
    causes = q10["non_exact_breakdown_by_cause"]
    assert (
        causes["cross_system_app_vs_legacy_pos"] + causes["same_system_city_spelling_only"]
        == q10["non_exact_duplicate_order_id_rows_only"]
    )


def test_no_duplicate_delivered_order_ids(
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
    cancelled_orders: pd.DataFrame,
    excluded_test: pd.DataFrame,
) -> None:
    """All cleaned output tables must have unique order_id primary keys."""
    assert orders_cleaned["order_id"].is_unique
    assert refunds_cleaned["order_id"].is_unique
    assert cancelled_orders["order_id"].is_unique
    assert excluded_test["order_id"].is_unique


def test_no_test_orders_in_analysis_data(
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
    cancelled_orders: pd.DataFrame,
    excluded_test: pd.DataFrame,
) -> None:
    """is_test == True and C_TEST_QA records must never leak into analysis tables."""
    for df in (orders_cleaned, refunds_cleaned, cancelled_orders):
        assert (~df["is_test"]).all()
        assert (~df["customer_id"].astype(str).str.contains("TEST", case=False, na=False)).all()
    assert len(excluded_test) > 0
    assert excluded_test["is_test"].all()


def test_all_city_names_standardized(
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
    cancelled_orders: pd.DataFrame,
    customers: pd.DataFrame,
    riders: pd.DataFrame,
    stores: pd.DataFrame,
) -> None:
    """Only the 4 canonical city spellings may appear in any cleaned table."""
    expected = set(CANONICAL_CITIES)
    for df in (orders_cleaned, refunds_cleaned, cancelled_orders, customers, riders, stores):
        assert set(df["city"].unique()) == expected


def test_all_timestamps_are_ist(
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
    cancelled_orders: pd.DataFrame,
) -> None:
    """Every cleaned timestamp column must carry an explicit IST (+05:30) offset."""
    assert orders_cleaned["created_at_ist"].astype(str).str.endswith("+05:30").all()
    assert cancelled_orders["created_at_ist"].astype(str).str.endswith("+05:30").all()
    assert refunds_cleaned["refund_created_at_ist"].astype(str).str.endswith("+05:30").all()
    assert refunds_cleaned["parent_created_at_ist"].astype(str).str.endswith("+05:30").all()
    assert orders_cleaned["order_date_ist"].min() == "2026-08-03"
    assert orders_cleaned["order_date_ist"].max() == "2026-11-22"


def test_all_refunds_linked_to_valid_parent_orders(
    orders_cleaned: pd.DataFrame,
    refunds_cleaned: pd.DataFrame,
) -> None:
    """Refunds must stay negative, strip '-R' cleanly, match valid parents, and preserve parent timestamps."""
    assert refunds_cleaned["order_id"].astype(str).str.endswith("-R").all()
    assert (refunds_cleaned["parent_order_id"] == refunds_cleaned["order_id"].str.slice(0, -2)).all()
    assert set(refunds_cleaned["parent_order_id"]).issubset(set(orders_cleaned["order_id"]))
    assert refunds_cleaned["parent_order_id"].is_unique
    assert (refunds_cleaned["gmv"] < 0).all()
    assert ((-refunds_cleaned["gmv"]) <= refunds_cleaned["parent_gmv"] + 0.01).all()
    assert refunds_cleaned["parent_is_night"].notna().all()
    assert refunds_cleaned["parent_is_since_launch"].notna().all()
    assert (refunds_cleaned["refund_lag_hours"] == 6.0).all()


def test_foreign_key_integrity(
    orders_cleaned: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
    riders: pd.DataFrame,
    stores: pd.DataFrame,
) -> None:
    """All foreign keys in orders_cleaned must resolve cleanly."""
    assert set(customers["customer_id"]) == set(experiment["customer_id"])
    assert set(orders_cleaned["customer_id"]).issubset(set(customers["customer_id"]))
    assert set(orders_cleaned["store_id"]).issubset(set(stores["store_id"]))
    assert set(orders_cleaned["rider_id"]).issubset(set(riders["rider_id"]))


def test_no_invented_imputation(orders_cleaned: pd.DataFrame) -> None:
    """Delivered fields must be non-null; promo_code nulls must remain untouched."""
    assert orders_cleaned["delivered_minutes"].isna().sum() == 0
    assert orders_cleaned["rider_cost_per_order"].isna().sum() == 0
    assert (orders_cleaned["promo_code"].isna() == (orders_cleaned["discount"] == 0.0)).all()


def test_store_night_calendar_bounds(store_night_calendar: pd.DataFrame) -> None:
    """Store-night spine covers exact 56 nights x 16 night-enabled stores = 896 rows."""
    assert len(store_night_calendar) == 896
    assert store_night_calendar["night_date_ist"].min() == "2026-09-28"
    assert store_night_calendar["night_date_ist"].max() == "2026-11-22"
    assert not store_night_calendar.duplicated(subset=["store_id", "night_date_ist"]).any()
