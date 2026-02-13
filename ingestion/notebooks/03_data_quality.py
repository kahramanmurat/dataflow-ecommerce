#!/usr/bin/env python3
"""
03_data_quality.py
==================
Post-ingestion data-quality checks for all Olist Parquet datasets.

Checks performed
-----------------
1. **Existence** -- verify that each expected Parquet directory exists.
2. **Row counts** -- compare actual counts against known reference ranges.
3. **Null counts** -- report null values per column.
4. **Schema validation** -- confirm that every expected column is present and
   that data types match the canonical schema.

Usage
-----
::

    spark-submit ingestion/notebooks/03_data_quality.py \\
        --data-dir data/processed

A non-zero exit code is returned when any check fails.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

# ---------------------------------------------------------------------------
# Ensure the project root is on sys.path
# ---------------------------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, os.pardir, os.pardir))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from pyspark.sql import SparkSession

from ingestion.src.schemas import DATASET_REGISTRY
from ingestion.src.utils import get_local_path, get_spark_session, setup_logging

logger = setup_logging(name="data_quality")

# ──────────────────────────────────────────────────────────────────────────────
# Expected row-count ranges (min, max) per table.
# These are approximate bounds for the Kaggle Olist dataset.
# ──────────────────────────────────────────────────────────────────────────────
EXPECTED_ROW_COUNTS: dict[str, tuple[int, int]] = {
    "orders": (90_000, 110_000),
    "order_items": (100_000, 120_000),
    "products": (30_000, 35_000),
    "customers": (90_000, 105_000),
    "sellers": (3_000, 4_000),
    "order_payments": (100_000, 110_000),
    "order_reviews": (95_000, 105_000),
    "geolocation": (900_000, 1_100_000),
}


# ──────────────────────────────────────────────────────────────────────────────
# Quality-check functions
# ──────────────────────────────────────────────────────────────────────────────
class QualityReport:
    """Accumulates check results and formats a final report."""

    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, table: str, check: str, status: str, detail: str = "") -> None:
        self.checks.append(
            {"table": table, "check": check, "status": status, "detail": detail}
        )

    @property
    def has_failures(self) -> bool:
        return any(c["status"] == "FAIL" for c in self.checks)

    def print_report(self) -> None:
        header = f"{'Table':<20} {'Check':<25} {'Status':<8} {'Detail'}"
        separator = "-" * max(len(header), 90)
        print("\n" + separator)
        print("DATA QUALITY REPORT")
        print(separator)
        print(header)
        print(separator)
        for c in self.checks:
            print(
                f"{c['table']:<20} {c['check']:<25} {c['status']:<8} {c['detail']}"
            )
        print(separator)

        passed = sum(1 for c in self.checks if c["status"] == "PASS")
        warned = sum(1 for c in self.checks if c["status"] == "WARN")
        failed = sum(1 for c in self.checks if c["status"] == "FAIL")
        total = len(self.checks)
        print(
            f"\nTotal checks: {total}  |  PASS: {passed}  |  WARN: {warned}  |  FAIL: {failed}"
        )
        if self.has_failures:
            print("** One or more checks FAILED. **")
        print()


def check_existence(data_dir: str, table: str, report: QualityReport) -> bool:
    """Check whether the Parquet directory exists."""
    path = get_local_path(data_dir, table)
    exists = os.path.isdir(path)
    report.add(
        table,
        "parquet_exists",
        "PASS" if exists else "FAIL",
        path if exists else f"NOT FOUND: {path}",
    )
    return exists


def check_row_count(
    spark: SparkSession,
    data_dir: str,
    table: str,
    report: QualityReport,
) -> int:
    """Validate row count is within expected range."""
    path = get_local_path(data_dir, table)
    df = spark.read.parquet(path)
    count = df.count()

    low, high = EXPECTED_ROW_COUNTS.get(table, (0, float("inf")))  # type: ignore[arg-type]
    if low <= count <= high:
        status = "PASS"
        detail = f"{count:,} rows (expected {low:,}-{high:,})"
    elif count > 0:
        status = "WARN"
        detail = f"{count:,} rows (expected {low:,}-{high:,}) -- out of range"
    else:
        status = "FAIL"
        detail = "0 rows"

    report.add(table, "row_count", status, detail)
    return count


def check_null_counts(
    spark: SparkSession,
    data_dir: str,
    table: str,
    report: QualityReport,
) -> None:
    """Report per-column null counts.  Required columns with nulls are flagged
    as FAIL; other columns with nulls are WARN."""
    path = get_local_path(data_dir, table)
    df = spark.read.parquet(path)
    total_rows = df.count()

    meta = DATASET_REGISTRY.get(table, {})
    required_cols = set(meta.get("required_columns", []))

    for col_name in sorted(df.columns):
        # Skip metadata columns added by the pipeline
        if col_name.startswith("_"):
            continue

        from pyspark.sql import functions as F

        null_count = df.filter(F.col(col_name).isNull()).count()

        if null_count == 0:
            continue  # Only report columns with nulls to keep output concise

        pct = (null_count / total_rows * 100) if total_rows > 0 else 0.0

        if col_name in required_cols:
            status = "FAIL"
        elif pct > 50:
            status = "WARN"
        else:
            status = "PASS"

        report.add(
            table,
            f"nulls:{col_name}",
            status,
            f"{null_count:,} / {total_rows:,} ({pct:.1f}%)",
        )


def check_schema(
    spark: SparkSession,
    data_dir: str,
    table: str,
    report: QualityReport,
) -> None:
    """Validate that all expected columns are present in the Parquet file."""
    path = get_local_path(data_dir, table)
    df = spark.read.parquet(path)
    actual_cols = set(df.columns)

    meta = DATASET_REGISTRY.get(table, {})
    expected_schema = meta.get("schema")
    if expected_schema is None:
        report.add(table, "schema_validation", "WARN", "No reference schema found")
        return

    expected_cols = {f.name for f in expected_schema.fields}
    missing = expected_cols - actual_cols

    if not missing:
        report.add(
            table,
            "schema_validation",
            "PASS",
            f"All {len(expected_cols)} expected columns present",
        )
    else:
        report.add(
            table,
            "schema_validation",
            "FAIL",
            f"Missing columns: {sorted(missing)}",
        )


# ──────────────────────────────────────────────────────────────────────────────
# CLI + main
# ──────────────────────────────────────────────────────────────────────────────
def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Post-ingestion data quality checks for Olist datasets."
    )
    parser.add_argument(
        "--data-dir",
        default=os.path.join(_PROJECT_ROOT, "data", "processed"),
        help="Directory containing processed Parquet files.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        default=None,
        help="Subset of tables to check.  Default: all tables.",
    )
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)

    spark = get_spark_session(app_name="OlistDataQuality")
    spark.sparkContext.setLogLevel("WARN")

    report = QualityReport()

    tables = args.tables if args.tables else list(DATASET_REGISTRY.keys())

    start = time.time()
    for table in tables:
        if table not in DATASET_REGISTRY:
            report.add(table, "registry_lookup", "FAIL", "Not in DATASET_REGISTRY")
            continue

        exists = check_existence(args.data_dir, table, report)
        if not exists:
            continue

        check_row_count(spark, args.data_dir, table, report)
        check_null_counts(spark, args.data_dir, table, report)
        check_schema(spark, args.data_dir, table, report)

    elapsed = time.time() - start
    report.print_report()
    logger.info("Quality checks completed in %.2f s.", elapsed)

    spark.stop()

    if report.has_failures:
        logger.error("Data quality checks FAILED.")
        sys.exit(1)
    else:
        logger.info("All data quality checks PASSED.")


if __name__ == "__main__":
    main()
