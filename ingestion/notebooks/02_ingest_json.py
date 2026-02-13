#!/usr/bin/env python3
"""
02_ingest_json.py
=================
Ingest Olist review data stored as JSON (or JSON-Lines) with potentially
nested fields, flatten the structure, and write the result as Parquet.

Background
----------
The ``olist_order_reviews_dataset`` is occasionally distributed as JSON where
comment titles and messages may be nested under a ``comment`` object::

    {
        "review_id": "...",
        "order_id": "...",
        "review_score": 5,
        "comment": {
            "title": "...",
            "message": "..."
        },
        "review_creation_date": "2018-01-01 00:00:00",
        "review_answer_timestamp": "2018-01-02 10:00:00"
    }

This script handles **both** the flat CSV-style layout and the nested layout
transparently.

Usage
-----
::

    spark-submit ingestion/notebooks/02_ingest_json.py \\
        --input-path data/raw/olist_order_reviews_dataset.json \\
        --output-path data/processed/order_reviews_json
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

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from ingestion.src.transformations import (
    add_ingestion_metadata,
    cast_timestamp_columns,
    clean_column_names,
    remove_duplicates,
    standardize_strings,
    validate_not_null,
)
from ingestion.src.utils import (
    get_spark_session,
    setup_logging,
    write_to_parquet,
)

logger = setup_logging(name="ingest_json")

# Columns expected in the final output
_TIMESTAMP_COLS = ["review_creation_date", "review_answer_timestamp"]
_REQUIRED_COLS = ["review_id", "order_id"]


# ──────────────────────────────────────────────────────────────────────────────
# Flattening logic
# ──────────────────────────────────────────────────────────────────────────────
def flatten_reviews(df: DataFrame) -> DataFrame:
    """Flatten nested ``comment`` struct into top-level columns.

    If the DataFrame already has ``review_comment_title`` and
    ``review_comment_message`` at the top level (flat layout), no changes
    are made.  Otherwise the function looks for a ``comment`` struct and
    promotes its ``title`` and ``message`` sub-fields.

    Parameters
    ----------
    df : DataFrame
        Raw DataFrame read from JSON.

    Returns
    -------
    DataFrame
        DataFrame with a consistent flat schema.
    """
    col_names = {c.lower() for c in df.columns}

    # Already flat -- nothing to do.
    if "review_comment_title" in col_names and "review_comment_message" in col_names:
        logger.info("  JSON layout is already flat.")
        return df

    # Nested under "comment" struct
    if "comment" in col_names:
        logger.info("  Detected nested 'comment' struct -- flattening.")
        df = df.withColumn(
            "review_comment_title",
            F.col("comment.title"),
        ).withColumn(
            "review_comment_message",
            F.col("comment.message"),
        ).drop("comment")
        return df

    # Variation: nested under "review_comment"
    if "review_comment" in col_names:
        logger.info("  Detected nested 'review_comment' struct -- flattening.")
        df = df.withColumn(
            "review_comment_title",
            F.col("review_comment.title"),
        ).withColumn(
            "review_comment_message",
            F.col("review_comment.message"),
        ).drop("review_comment")
        return df

    logger.warning(
        "  Could not find comment fields.  Proceeding with columns as-is: %s",
        df.columns,
    )
    return df


# ──────────────────────────────────────────────────────────────────────────────
# Main ingestion
# ──────────────────────────────────────────────────────────────────────────────
def ingest_json(
    spark,
    input_path: str,
    output_path: str,
) -> dict:
    """Read JSON reviews, flatten, transform, and write as Parquet.

    Returns
    -------
    dict
        Summary statistics for the run.
    """
    logger.info("Reading JSON from %s", input_path)
    start = time.time()

    df = (
        spark.read.format("json")
        .option("multiLine", "true")
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", "_corrupt_record")
        .load(input_path)
    )

    input_count = df.count()
    logger.info("  Loaded %s rows.", f"{input_count:,}")

    # Handle corrupt records if any
    if "_corrupt_record" in df.columns:
        corrupt_count = df.filter(F.col("_corrupt_record").isNotNull()).count()
        if corrupt_count > 0:
            logger.warning(
                "  %s corrupt records detected -- they will be dropped.",
                f"{corrupt_count:,}",
            )
            df = df.filter(F.col("_corrupt_record").isNull()).drop("_corrupt_record")

    # Flatten nested structures
    df = flatten_reviews(df)

    # Standard transformations
    df = clean_column_names(df)
    df = remove_duplicates(df, subset=["review_id", "order_id"])
    df = cast_timestamp_columns(df, _TIMESTAMP_COLS)
    df = standardize_strings(df)
    df = validate_not_null(df, _REQUIRED_COLS, action="filter")
    df = add_ingestion_metadata(df, source_file=os.path.basename(input_path))

    output_count = df.count()
    logger.info("  After transforms: %s rows.", f"{output_count:,}")

    # Write Parquet
    write_to_parquet(df, output_path, mode="overwrite", coalesce=2)
    logger.info("  Written to %s", output_path)

    elapsed = time.time() - start
    return {
        "table": "order_reviews_json",
        "status": "OK",
        "input_rows": input_count,
        "output_rows": output_count,
        "elapsed_s": round(elapsed, 2),
    }


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────
def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest Olist order reviews from JSON."
    )
    parser.add_argument(
        "--input-path",
        default=os.path.join(
            _PROJECT_ROOT, "data", "raw", "olist_order_reviews_dataset.json"
        ),
        help="Path to the JSON reviews file.",
    )
    parser.add_argument(
        "--output-path",
        default=os.path.join(
            _PROJECT_ROOT, "data", "processed", "order_reviews_json"
        ),
        help="Output Parquet directory.",
    )
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)

    spark = get_spark_session(app_name="OlistJSONIngestion")
    spark.sparkContext.setLogLevel("WARN")

    if not os.path.exists(args.input_path):
        logger.error(
            "Input file not found: %s.  "
            "Ensure the JSON file exists or provide the correct --input-path.",
            args.input_path,
        )
        spark.stop()
        sys.exit(1)

    result = ingest_json(spark, args.input_path, args.output_path)

    # Print summary
    print("\n" + "-" * 60)
    print("JSON INGESTION SUMMARY")
    print("-" * 60)
    for key, value in result.items():
        print(f"  {key:<15}: {value}")
    print("-" * 60 + "\n")

    spark.stop()
    logger.info("Spark session stopped.  JSON ingestion complete.")


if __name__ == "__main__":
    main()
