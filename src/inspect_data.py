"""Read-only inventory and schema profiler for files inside data/raw/.

This script intentionally makes NO assumptions about column names, table
relationships, or business rules. It never modifies files in data/raw/.

Usage (from project root):
    python -m src.inspect_data
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

import pandas as pd

# Project root is one level above src/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Files we ignore when listing raw assets
IGNORED_FILENAMES = {".gitkeep", ".DS_Store", "Thumbs.db"}


def format_file_size(num_bytes: int) -> str:
    """Convert raw byte size into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def discover_raw_files(raw_dir: Path) -> list[Path]:
    """Return sorted list of all non-ignored files recursively inside raw_dir."""
    if not raw_dir.exists():
        return []
    return sorted(
        p for p in raw_dir.rglob("*")
        if p.is_file() and p.name not in IGNORED_FILENAMES
    )


def profile_dataframe(name: str, df: pd.DataFrame, column_map: dict[str, list[str]]) -> None:
    """Print schema, missingness, duplicate rows, and candidate primary keys."""
    row_count, col_count = df.shape
    # Duplicate detection uses stringified values only if unhashable objects exist
    try:
        duplicate_rows = int(df.duplicated().sum())
    except TypeError:
        duplicate_rows = int(df.astype(str).duplicated().sum())

    print(f"  Shape          : {row_count:,} rows x {col_count} columns")
    print(f"  Duplicate rows : {duplicate_rows:,}")
    print("  Columns:")

    candidate_pks: list[str] = []
    for col in df.columns:
        col_str = str(col)
        column_map[col_str].append(name)

        series = df[col]
        null_count = int(series.isna().sum())
        null_pct = (null_count / row_count * 100.0) if row_count > 0 else 0.0

        try:
            nunique = int(series.nunique(dropna=True))
        except TypeError:
            nunique = int(series.dropna().astype(str).nunique())

        # A column is a candidate primary key if every row has a unique non-null value
        if row_count > 0 and null_count == 0 and nunique == row_count:
            candidate_pks.append(col_str)

        samples = series.dropna().head(3).tolist()
        print(
            f"    - {col_str!r}: dtype={series.dtype}, "
            f"nulls={null_count:,} ({null_pct:.1f}%), "
            f"unique={nunique:,}, sample={samples}"
        )

    if candidate_pks:
        print(f"  Candidate PKs  : {candidate_pks}")
    else:
        print("  Candidate PKs  : None (single-column unique non-null not found)")


def inspect_json(file_path: Path, display_name: str, column_map: dict[str, list[str]]) -> None:
    """Inspect a JSON or JSON Lines file without modifying it."""
    suffix = file_path.suffix.lower()
    if suffix == ".jsonl":
        df = pd.read_json(file_path, lines=True)
        profile_dataframe(display_name, df, column_map)
        return

    with file_path.open("r", encoding="utf-8", errors="replace") as f:
        data = json.load(f)

    if isinstance(data, list):
        print(f"  JSON structure : list with {len(data):,} items")
        if data and all(isinstance(item, dict) for item in data[:20]):
            df = pd.json_normalize(data)
            profile_dataframe(display_name, df, column_map)
    elif isinstance(data, dict):
        print(f"  JSON structure : dict with top-level keys={list(data.keys())}")
        for key, value in data.items():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                print(f"  Sub-table '{key}':")
                df = pd.json_normalize(value)
                profile_dataframe(f"{display_name}:{key}", df, column_map)
            else:
                preview = repr(value)[:120]
                print(f"    - {key!r}: type={type(value).__name__}, preview={preview}")
    else:
        print(f"  JSON structure : {type(data).__name__}")


def inspect_text(file_path: Path, max_preview_lines: int = 10) -> None:
    """Inspect a plain text or markdown file."""
    content = file_path.read_text(encoding="utf-8", errors="replace")
    lines = content.splitlines()
    print(f"  Lines          : {len(lines):,}")
    print(f"  Characters     : {len(content):,}")
    print(f"  Preview (first {min(max_preview_lines, len(lines))} lines):")
    for line in lines[:max_preview_lines]:
        print(f"    | {line[:120]}")


def inspect_sqlite(file_path: Path, display_name: str, column_map: dict[str, list[str]]) -> None:
    """Inspect tables inside a SQLite database in read-only mode."""
    uri = f"file:{file_path.as_posix()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as conn:
        tables = pd.read_sql_query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';",
            conn,
        )["name"].tolist()
        print(f"  SQLite tables  : {tables}")
        for table in tables:
            df = pd.read_sql_query(f'SELECT * FROM "{table}"', conn)
            print(f"  Table '{table}':")
            profile_dataframe(f"{display_name}:{table}", df, column_map)


def inspect_file(file_path: Path, column_map: dict[str, list[str]]) -> None:
    """Dispatch inspection based on file extension."""
    rel_name = file_path.relative_to(RAW_DATA_DIR).as_posix()
    suffix = file_path.suffix.lower() or "(no extension)"
    size = format_file_size(file_path.stat().st_size)

    print(f"\n[{rel_name}]  type={suffix}  size={size}")
    try:
        if suffix in {".csv"}:
            df = pd.read_csv(file_path)
            profile_dataframe(rel_name, df, column_map)
        elif suffix in {".tsv"}:
            df = pd.read_csv(file_path, sep="\t")
            profile_dataframe(rel_name, df, column_map)
        elif suffix in {".json", ".jsonl"}:
            inspect_json(file_path, rel_name, column_map)
        elif suffix in {".txt", ".md"}:
            inspect_text(file_path)
        elif suffix in {".xlsx", ".xls"}:
            sheets = pd.ExcelFile(file_path).sheet_names
            print(f"  Excel sheets   : {sheets}")
            for sheet in sheets:
                df = pd.read_excel(file_path, sheet_name=sheet)
                print(f"  Sheet '{sheet}':")
                profile_dataframe(f"{rel_name}:{sheet}", df, column_map)
        elif suffix == ".parquet":
            df = pd.read_parquet(file_path)
            profile_dataframe(rel_name, df, column_map)
        elif suffix in {".db", ".sqlite", ".sqlite3"}:
            inspect_sqlite(file_path, rel_name, column_map)
        else:
            print("  Preview        : Unsupported extension for automatic profiling.")
    except Exception as exc:  # noqa: BLE001 - report error cleanly per file
        print(f"  ERROR          : Could not inspect file ({type(exc).__name__}: {exc})")


def main() -> None:
    """Run read-only discovery across data/raw/ and check for questions.md."""
    print(f"Project root : {PROJECT_ROOT}")
    print(f"Raw data dir : {RAW_DATA_DIR}")

    questions_matches = sorted(PROJECT_ROOT.rglob("questions.md"))
    if questions_matches:
        print("questions.md : FOUND -> " + ", ".join(str(p.relative_to(PROJECT_ROOT)) for p in questions_matches))
    else:
        print("questions.md : NOT FOUND in project directory.")

    files = discover_raw_files(RAW_DATA_DIR)
    if not files:
        print("\nNo dataset files found inside data/raw/.")
        print("Copy your original CSV/JSON/TXT/Excel/Parquet files into data/raw/ and re-run:")
        print("    python -m src.inspect_data")
        return

    print(f"\nFound {len(files)} file(s) in data/raw/:")
    column_map: dict[str, list[str]] = defaultdict(list)
    for file_path in files:
        inspect_file(file_path, column_map)

    shared_columns = {
        col: tables for col, tables in sorted(column_map.items())
        if len(tables) > 1
    }
    print("\n--- Candidate Shared Columns (Potential Foreign Keys) ---")
    if shared_columns:
        for col, tables in shared_columns.items():
            print(f"  {col!r}: {tables}")
    else:
        print("  None detected automatically.")


if __name__ == "__main__":
    main()
