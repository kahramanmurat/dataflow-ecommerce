"""
Common PySpark transformation functions for the Olist ingestion pipeline.

Every function follows a pure-functional style: it accepts a DataFrame (and
optional parameters) and returns a new DataFrame.  This keeps the pipeline
composable and easy to unit-test.
"""

from __future__ import annotations

import re
from typing import List, Optional

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import TimestampType


# ──────────────────────────────────────────────────────────────────────────────
# Column-name cleaning
# ──────────────────────────────────────────────────────────────────────────────
def clean_column_names(df: DataFrame) -> DataFrame:
    """Lowercase all column names, strip leading/trailing whitespace, and
    replace interior whitespace sequences with a single underscore.

    Parameters
    ----------
    df : DataFrame
        Input PySpark DataFrame.

    Returns
    -------
    DataFrame
        DataFrame with cleaned column names.
    """
    new_columns = []
    for col_name in df.columns:
        cleaned = col_name.strip().lower()
        cleaned = re.sub(r"\s+", "_", cleaned)
        new_columns.append(cleaned)

    for old_name, new_name in zip(df.columns, new_columns):
        df = df.withColumnRenamed(old_name, new_name)

    return df


# ──────────────────────────────────────────────────────────────────────────────
# Deduplication
# ──────────────────────────────────────────────────────────────────────────────
def remove_duplicates(
    df: DataFrame,
    subset: Optional[List[str]] = None,
) -> DataFrame:
    """Drop duplicate rows.

    Parameters
    ----------
    df : DataFrame
        Input DataFrame.
    subset : list[str] | None
        Column names to consider when identifying duplicates.  If *None*,
        all columns are used.

    Returns
    -------
    DataFrame
        Deduplicated DataFrame.
    """
    return df.dropDuplicates(subset=subset) if subset else df.dropDuplicates()


# ──────────────────────────────────────────────────────────────────────────────
# Timestamp casting
# ──────────────────────────────────────────────────────────────────────────────
def cast_timestamp_columns(
    df: DataFrame,
    columns: List[str],
    fmt: str = "yyyy-MM-dd HH:mm:ss",
) -> DataFrame:
    """Cast string columns to TimestampType using the given format.

    Parameters
    ----------
    df : DataFrame
        Input DataFrame.
    columns : list[str]
        Column names to cast.
    fmt : str
        Expected timestamp format (Java ``SimpleDateFormat`` pattern).

    Returns
    -------
    DataFrame
        DataFrame with specified columns cast to TimestampType.
    """
    for col_name in columns:
        if col_name in df.columns:
            df = df.withColumn(
                col_name,
                F.to_timestamp(F.col(col_name), fmt).cast(TimestampType()),
            )
    return df


# ──────────────────────────────────────────────────────────────────────────────
# Ingestion metadata
# ──────────────────────────────────────────────────────────────────────────────
def add_ingestion_metadata(
    df: DataFrame,
    source_file: Optional[str] = None,
) -> DataFrame:
    """Append ``_ingested_at`` and ``_source_file`` metadata columns.

    Parameters
    ----------
    df : DataFrame
        Input DataFrame.
    source_file : str | None
        Logical name or path of the source file.  When *None* the built-in
        ``input_file_name()`` function is used to capture the physical path
        that Spark read the row from.

    Returns
    -------
    DataFrame
        DataFrame with two additional columns.
    """
    df = df.withColumn("_ingested_at", F.current_timestamp())

    if source_file is not None:
        df = df.withColumn("_source_file", F.lit(source_file))
    else:
        df = df.withColumn("_source_file", F.input_file_name())

    return df


# ──────────────────────────────────────────────────────────────────────────────
# Not-null validation
# ──────────────────────────────────────────────────────────────────────────────
def validate_not_null(
    df: DataFrame,
    required_columns: List[str],
    action: str = "filter",
) -> DataFrame:
    """Validate that *required_columns* contain no null values.

    Parameters
    ----------
    df : DataFrame
        Input DataFrame.
    required_columns : list[str]
        Columns that must not be null.
    action : str
        ``"filter"`` -- silently drop rows where any required column is null.
        ``"report"`` -- print a summary of null counts but return the
        original DataFrame unchanged.

    Returns
    -------
    DataFrame
        Depending on *action*, a filtered or the original DataFrame.

    Raises
    ------
    ValueError
        If *action* is not one of the recognised values.
    """
    if action not in ("filter", "report"):
        raise ValueError(f"action must be 'filter' or 'report', got '{action}'")

    if action == "report":
        print("--- Not-Null Validation Report ---")
        for col_name in required_columns:
            if col_name in df.columns:
                null_count = df.filter(F.col(col_name).isNull()).count()
                print(f"  {col_name}: {null_count} nulls")
            else:
                print(f"  {col_name}: COLUMN MISSING")
        print("----------------------------------")
        return df

    # action == "filter"
    condition = None
    for col_name in required_columns:
        if col_name in df.columns:
            col_condition = F.col(col_name).isNotNull()
            condition = col_condition if condition is None else (condition & col_condition)

    if condition is not None:
        return df.filter(condition)
    return df


# ──────────────────────────────────────────────────────────────────────────────
# String standardisation
# ──────────────────────────────────────────────────────────────────────────────
def standardize_strings(
    df: DataFrame,
    columns: Optional[List[str]] = None,
) -> DataFrame:
    """Trim whitespace and lowercase string columns.

    Useful for city / state fields so that downstream joins and aggregations
    are not tripped up by casing or padding inconsistencies.

    Parameters
    ----------
    df : DataFrame
        Input DataFrame.
    columns : list[str] | None
        Columns to standardise.  If *None*, the function auto-detects columns
        whose names end with ``_city`` or ``_state`` and applies the transform
        to those.

    Returns
    -------
    DataFrame
        DataFrame with standardised string values.
    """
    if columns is None:
        columns = [
            c for c in df.columns if c.endswith("_city") or c.endswith("_state")
        ]

    for col_name in columns:
        if col_name in df.columns:
            df = df.withColumn(col_name, F.lower(F.trim(F.col(col_name))))

    return df
