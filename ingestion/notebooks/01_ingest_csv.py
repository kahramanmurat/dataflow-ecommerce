#!/usr/bin/env python3
"""
01_ingest_csv.py
================
Batch-ingest all eight Olist CSV datasets, apply standard transformations,
and write the results as Parquet files to ``data/processed/<table_name>/``.

Usage
-----
Run via ``spark-submit`` or directly with Python (requires PySpark on the
path)::

    spark-submit ingestion/notebooks/01_ingest_csv.py \\
        --input-dir data/raw \\
        --output-dir data/processed

Alternatively, use the defaults which assume the working directory is the
project root.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

# ---------------------------------------------------------------------------
# Make the ingestion package importable regardless of how the script is run.
# ---------------------------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, os.pardir, os.pardir))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from ingestion.src.schemas import DATASET_REGISTRY
from ingestion.src.transformations import (
    add_ingestion_metadata,
    cast_timestamp_columns,
    clean_column_names,
    remove_duplicates,
    standardize_strings,
    validate_not_null,
)
from ingestion.src.utils import (
    get_local_path,
    get_spark_session,
    setup_logging,
    write_to_parquet,
)

logger = setup_logging(name="ingest_csv")


# ──────────────────────────────────────────────────────────────────────────────
# Core ingestion routine
# ──────────────────────────────────────────────────────────────────────────────
def ingest_dataset(
    spark,
    table_name: str,
    meta: dict,
    input_dir: str,
    output_dir: str,
) -> dict:
    """Read a single CSV, transform, and write as Parquet.

    Returns a summary dict with table name, input/output row counts, and
    elapsed time.
    """
    csv_path = get_local_path(input_dir, meta["filename"])
    parquet_path = get_local_path(output_dir, table_name)

    logger.info("Processing %s  -->  %s", table_name, csv_path)

    if not os.path.isfile(csv_path):
        logger.warning("  File not found: %s -- skipping.", csv_path)
        return {
            "table": table_name,
            "status": "SKIPPED",
            "input_rows": 0,
            "output_rows": 0,
            "elapsed_s": 0.0,
        }

    start = time.time()

    # 1. Read CSV with predefined schema
    df = (
        spark.read.format("csv")
        .option("header", "true")
        .option("multiLine", "true")
        .option("escape", '"')
        .schema(meta["schema"])
        .load(csv_path)
    )
    input_count = df.count()
    logger.info("  Loaded %s rows.", f"{input_count:,}")

    # 2. Apply transformations
    df = clean_column_names(df)
    df = remove_duplicates(df)
    df = cast_timestamp_columns(df, meta.get("timestamp_columns", []))
    df = standardize_strings(df)
    df = validate_not_null(df, meta.get("required_columns", []), action="filter")
    df = add_ingestion_metadata(df, source_file=meta["filename"])

    output_count = df.count()
    logger.info("  After transforms: %s rows.", f"{output_count:,}")

    # 3. Write Parquet
    write_to_parquet(df, parquet_path, mode="overwrite", coalesce=4)
    logger.info("  Written to %s", parquet_path)

    elapsed = time.time() - start
    return {
        "table": table_name,
        "status": "OK",
        "input_rows": input_count,
        "output_rows": output_count,
        "elapsed_s": round(elapsed, 2),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Summary printer
# ──────────────────────────────────────────────────────────────────────────────
def print_summary(results: list[dict]) -> None:
    """Print a formatted ingestion summary table."""
    header = f"{'Table':<20} {'Status':<10} {'Input Rows':>12} {'Output Rows':>12} {'Time (s)':>10}"
    separator = "-" * len(header)
    print("\n" + separator)
    print("INGESTION SUMMARY")
    print(separator)
    print(header)
    print(separator)
    for r in results:
        print(
            f"{r['table']:<20} {r['status']:<10} "
            f"{r['input_rows']:>12,} {r['output_rows']:>12,} "
            f"{r['elapsed_s']:>10.2f}"
        )
    print(separator + "\n")


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────
def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Olist CSV ingestion pipeline.")
    parser.add_argument(
        "--input-dir",
        default=os.path.join(_PROJECT_ROOT, "data", "raw"),
        help="Directory containing the raw CSV files.",
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(_PROJECT_ROOT, "data", "processed"),
        help="Directory to write processed Parquet files.",
    )
    parser.add_argument(
        "--tables",
        nargs="*",
        default=None,
        help="Subset of table names to ingest.  Default: all tables.",
    )
    return parser.parse_args(argv)


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────
def main(argv=None) -> None:
    args = parse_args(argv)

    spark = get_spark_session(app_name="OlistCSVIngestion")
    spark.sparkContext.setLogLevel("WARN")

    tables = args.tables if args.tables else list(DATASET_REGISTRY.keys())

    results: list[dict] = []
    for table_name in tables:
        if table_name not in DATASET_REGISTRY:
            logger.error("Unknown table '%s'. Skipping.", table_name)
            continue
        meta = DATASET_REGISTRY[table_name]
        result = ingest_dataset(spark, table_name, meta, args.input_dir, args.output_dir)
        results.append(result)

    print_summary(results)

    spark.stop()
    logger.info("Spark session stopped.  Ingestion complete.")


if __name__ == "__main__":
    main()
