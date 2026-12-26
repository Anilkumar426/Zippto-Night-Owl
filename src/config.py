"""Central configuration and verified constants for Zippto Night Owl.

All paths, canonical mappings, and business-definition constants derived from
questions.md and reports/dataset_inspection.md live here so every module uses
a single source of truth.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Directory layout
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
RAW_DATA_DIR: Path = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR: Path = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"

# Expected raw input files inside data/raw/
RAW_FILES: dict[str, Path] = {
    "orders": RAW_DATA_DIR / "orders.csv",
    "customers": RAW_DATA_DIR / "customers.csv",
    "experiment_assignment": RAW_DATA_DIR / "experiment_assignment.csv",
    "riders": RAW_DATA_DIR / "riders.csv",
    "stores": RAW_DATA_DIR / "stores.csv",
    "cost_rider_by_hour": RAW_DATA_DIR / "cost_rider_by_hour.csv",
    "cost_sheet": RAW_DATA_DIR / "cost_sheet.json",
}

# Verified city mapping from reports/dataset_inspection.md (13 raw values -> 4 canonical cities)
# Any city value not present in this dictionary will raise a ValueError during cleaning.
CITY_MAP: dict[str, str] = {
    "Bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "Gurugram": "Gurugram",
    "gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "Hyd": "Hyderabad",
}

CANONICAL_CITIES: tuple[str, ...] = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")

# Timezone and business-definition constants from questions.md
TIMEZONE_IST: str = "Asia/Kolkata"
LAUNCH_TIMESTAMP_IST: str = "2026-09-28 00:00:00"
NIGHT_HOURS_IST: tuple[int, ...] = (0, 1, 2, 3)  # 00:00 to 03:59:59 IST

# Deterministic tie-breaker for identical cross-system duplicate order_id pairs
PREFERRED_SOURCE_ORDER: dict[str, int] = {
    "app": 0,         # Native IST timestamp format
    "legacy_pos": 1,  # Legacy UTC timestamp format
}


def load_cost_sheet(path: Path | None = None) -> dict[str, Any]:
    """Load unit-economics parameters directly from cost_sheet.json."""
    target = path or RAW_FILES["cost_sheet"]
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)
