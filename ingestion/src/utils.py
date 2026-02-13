"""
Utility helpers for the Olist ingestion pipeline.

Provides:
- SparkSession creation (local and S3-aware).
- Parquet writing with optional partitioning.
- Path construction helpers.
- Logging bootstrap.
"""

from __future__ import annotations

import logging
import os
from typing import List, Optional

from pyspark.sql import DataFrame, SparkSession


# ──────────────────────────────────────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────────────────────────────────────
def setup_logging(
    name: str = "olist_ingestion",
    level: int = logging.INFO,
) -> logging.Logger:
    """Create and return a configured logger.

    Parameters
    ----------
    name : str
        Logger name.
    level : int
        Logging level (default ``INFO``).

    Returns
    -------
    logging.Logger
    """
    logger = logging.getLogger(name)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(name)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.setLevel(level)
    return logger


# ──────────────────────────────────────────────────────────────────────────────
# Spark session
# ──────────────────────────────────────────────────────────────────────────────
def get_spark_session(
    app_name: str = "OlistIngestion",
    master: str = "local[*]",
    enable_s3: bool = False,
    extra_config: Optional[dict[str, str]] = None,
) -> SparkSession:
    """Build (or retrieve) a SparkSession.

    Parameters
    ----------
    app_name : str
        Application name shown in the Spark UI.
    master : str
        Spark master URL.  Defaults to ``local[*]`` for development.
    enable_s3 : bool
        If *True*, configure Hadoop/AWS settings for S3 access.  Requires
        ``AWS_ACCESS_KEY_ID`` and ``AWS_SECRET_ACCESS_KEY`` environment
        variables (or IAM role when running on AWS infrastructure).
    extra_config : dict | None
        Arbitrary Spark config key-value pairs to set.

    Returns
    -------
    SparkSession
    """
    builder = (
        SparkSession.builder.appName(app_name)
        .master(master)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.parquet.compression.codec", "snappy")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
    )

    if enable_s3:
        aws_key = os.getenv("AWS_ACCESS_KEY_ID", "")
        aws_secret = os.getenv("AWS_SECRET_ACCESS_KEY", "")
        builder = (
            builder.config(
                "spark.hadoop.fs.s3a.impl",
                "org.apache.hadoop.fs.s3a.S3AFileSystem",
            )
            .config("spark.hadoop.fs.s3a.access.key", aws_key)
            .config("spark.hadoop.fs.s3a.secret.key", aws_secret)
            .config(
                "spark.hadoop.fs.s3a.endpoint", "s3.amazonaws.com"
            )
        )

    if extra_config:
        for key, value in extra_config.items():
            builder = builder.config(key, value)

    return builder.getOrCreate()


# ──────────────────────────────────────────────────────────────────────────────
# Path helpers
# ──────────────────────────────────────────────────────────────────────────────
def get_s3_path(bucket: str, *parts: str) -> str:
    """Construct an ``s3a://`` path from a bucket name and path segments.

    Parameters
    ----------
    bucket : str
        S3 bucket name (without scheme).
    *parts : str
        Additional path segments (e.g. ``"raw"``, ``"orders"``).

    Returns
    -------
    str
        Full ``s3a://`` URI.

    Examples
    --------
    >>> get_s3_path("my-bucket", "raw", "orders")
    's3a://my-bucket/raw/orders'
    """
    suffix = "/".join(p.strip("/") for p in parts if p)
    return f"s3a://{bucket.strip('/')}/{suffix}"


def get_local_path(base_dir: str, *parts: str) -> str:
    """Join filesystem path segments using :func:`os.path.join`.

    Parameters
    ----------
    base_dir : str
        Root directory.
    *parts : str
        Additional sub-directories or file names.

    Returns
    -------
    str
        Absolute path string.

    Examples
    --------
    >>> get_local_path("/data", "processed", "orders")
    '/data/processed/orders'
    """
    return os.path.join(base_dir, *parts)


# ──────────────────────────────────────────────────────────────────────────────
# Parquet writer
# ──────────────────────────────────────────────────────────────────────────────
def write_to_parquet(
    df: DataFrame,
    output_path: str,
    mode: str = "overwrite",
    partition_by: Optional[List[str]] = None,
    coalesce: Optional[int] = None,
) -> None:
    """Write a DataFrame to Parquet.

    Parameters
    ----------
    df : DataFrame
        The DataFrame to persist.
    output_path : str
        Destination path (local or ``s3a://``).
    mode : str
        Spark save mode (``overwrite``, ``append``, ``ignore``,
        ``errorifexists``).
    partition_by : list[str] | None
        Columns to partition the output by.
    coalesce : int | None
        If provided, coalesce the DataFrame to this many partitions before
        writing.  Useful for reducing small-file overhead.
    """
    writer = df
    if coalesce is not None:
        writer = writer.coalesce(coalesce)

    write_builder = writer.write.mode(mode)

    if partition_by:
        write_builder = write_builder.partitionBy(*partition_by)

    write_builder.parquet(output_path)
