"""Read-only data ingestion helpers for raw Zippto Night Owl datasets.

These functions never modify, rename, or overwrite files inside data/raw/.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import RAW_FILES, load_cost_sheet


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 checksum of a file to verify raw data immutability."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_raw_files_exist() -> None:
    """Ensure all seven expected raw dataset files exist before loading."""
    missing = [name for name, path in RAW_FILES.items() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing expected raw dataset file(s): {missing}")


def get_raw_file_manifest() -> dict[str, dict[str, Any]]:
    """Return file sizes and SHA-256 hashes for all raw input files."""
    verify_raw_files_exist()
    manifest: dict[str, dict[str, Any]] = {}
    for name, path in RAW_FILES.items():
        manifest[name] = {
            "filename": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": compute_sha256(path),
        }
    return manifest


def load_raw_datasets() -> dict[str, Any]:
    """Load all raw CSV and JSON files in read-only mode.

    We read string columns with default pandas parsing except keeping raw
    timestamps and city strings intact (no auto-stripping whitespace) so the
    cleaning pipeline sees and audits exact raw values.
    """
    verify_raw_files_exist()
    return {
        "orders": pd.read_csv(RAW_FILES["orders"]),
        "customers": pd.read_csv(RAW_FILES["customers"]),
        "experiment_assignment": pd.read_csv(RAW_FILES["experiment_assignment"]),
        "riders": pd.read_csv(RAW_FILES["riders"]),
        "stores": pd.read_csv(RAW_FILES["stores"]),
        "cost_rider_by_hour": pd.read_csv(RAW_FILES["cost_rider_by_hour"]),
        "cost_sheet": load_cost_sheet(RAW_FILES["cost_sheet"]),
    }
