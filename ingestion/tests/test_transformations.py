"""
Unit tests for ingestion.src.transformations.

All tests use small in-memory DataFrames created via a shared SparkSession
fixture.  Run with::

    pytest ingestion/tests/test_transformations.py -v
"""

from __future__ import annotations

import pytest
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from ingestion.src.transformations import (
    add_ingestion_metadata,
    cast_timestamp_columns,
    clean_column_names,
    remove_duplicates,
    standardize_strings,
    validate_not_null,
)


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="session")
def spark():
    """Create a shared local SparkSession for all tests."""
    session = (
        SparkSession.builder.master("local[1]")
        .appName("test_transformations")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "localhost")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture()
def sample_df(spark):
    """A small DataFrame used across multiple tests."""
    schema = StructType(
        [
            StructField("Order_ID", StringType(), True),
            StructField("Customer City", StringType(), True),
            StructField("customer_state", StringType(), True),
            StructField("amount", IntegerType(), True),
        ]
    )
    data = [
        ("A001", "  Sao Paulo ", "SP", 100),
        ("A002", "Rio de Janeiro", "RJ", 200),
        ("A003", None, "MG", 300),
        ("A001", "  Sao Paulo ", "SP", 100),  # duplicate
    ]
    return spark.createDataFrame(data, schema)


# ──────────────────────────────────────────────────────────────────────────────
# Tests: clean_column_names
# ──────────────────────────────────────────────────────────────────────────────
class TestCleanColumnNames:
    def test_lowercases_names(self, sample_df):
        result = clean_column_names(sample_df)
        for col in result.columns:
            assert col == col.lower(), f"Column '{col}' is not lowercase"

    def test_replaces_spaces_with_underscore(self, sample_df):
        result = clean_column_names(sample_df)
        assert "customer_city" in result.columns
        assert "Customer City" not in result.columns

    def test_strips_leading_trailing_spaces(self, spark):
        df = spark.createDataFrame([(1,)], ["  padded  "])
        result = clean_column_names(df)
        assert result.columns == ["padded"]

    def test_preserves_row_count(self, sample_df):
        result = clean_column_names(sample_df)
        assert result.count() == sample_df.count()


# ──────────────────────────────────────────────────────────────────────────────
# Tests: remove_duplicates
# ──────────────────────────────────────────────────────────────────────────────
class TestRemoveDuplicates:
    def test_removes_full_row_duplicates(self, sample_df):
        result = remove_duplicates(sample_df)
        assert result.count() == 3  # 4 rows -> 3 unique

    def test_removes_duplicates_by_subset(self, spark):
        df = spark.createDataFrame(
            [("A", 1), ("A", 2), ("B", 3)],
            ["id", "val"],
        )
        result = remove_duplicates(df, subset=["id"])
        assert result.count() == 2

    def test_no_duplicates_returns_same_count(self, spark):
        df = spark.createDataFrame(
            [("X",), ("Y",), ("Z",)],
            ["id"],
        )
        result = remove_duplicates(df)
        assert result.count() == 3


# ──────────────────────────────────────────────────────────────────────────────
# Tests: cast_timestamp_columns
# ──────────────────────────────────────────────────────────────────────────────
class TestCastTimestampColumns:
    def test_casts_valid_timestamps(self, spark):
        df = spark.createDataFrame(
            [("2023-01-15 10:30:00",), ("2023-06-20 14:00:00",)],
            ["ts"],
        )
        result = cast_timestamp_columns(df, ["ts"])
        assert isinstance(result.schema["ts"].dataType, TimestampType)
        assert result.count() == 2

    def test_invalid_timestamp_becomes_null(self, spark):
        df = spark.createDataFrame(
            [("not-a-date",), ("2023-01-01 00:00:00",)],
            ["ts"],
        )
        result = cast_timestamp_columns(df, ["ts"])
        null_count = result.filter(F.col("ts").isNull()).count()
        assert null_count == 1

    def test_ignores_missing_columns(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = cast_timestamp_columns(df, ["nonexistent"])
        assert result.columns == ["val"]  # unchanged

    def test_preserves_other_columns(self, spark):
        df = spark.createDataFrame(
            [("2023-01-01 00:00:00", "hello")],
            ["ts", "name"],
        )
        result = cast_timestamp_columns(df, ["ts"])
        assert "name" in result.columns
        row = result.first()
        assert row["name"] == "hello"


# ──────────────────────────────────────────────────────────────────────────────
# Tests: add_ingestion_metadata
# ──────────────────────────────────────────────────────────────────────────────
class TestAddIngestionMetadata:
    def test_adds_both_columns(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = add_ingestion_metadata(df, source_file="test.csv")
        assert "_ingested_at" in result.columns
        assert "_source_file" in result.columns

    def test_source_file_literal(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = add_ingestion_metadata(df, source_file="orders.csv")
        row = result.first()
        assert row["_source_file"] == "orders.csv"

    def test_ingested_at_is_timestamp(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = add_ingestion_metadata(df, source_file="test.csv")
        assert isinstance(result.schema["_ingested_at"].dataType, TimestampType)

    def test_without_source_file_uses_input_file_name(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = add_ingestion_metadata(df)
        assert "_source_file" in result.columns
        # When created from in-memory data, input_file_name() returns ""
        row = result.first()
        assert row["_source_file"] == ""


# ──────────────────────────────────────────────────────────────────────────────
# Tests: validate_not_null
# ──────────────────────────────────────────────────────────────────────────────
class TestValidateNotNull:
    def test_filter_removes_null_rows(self, spark):
        df = spark.createDataFrame(
            [("A", 1), (None, 2), ("C", None)],
            ["id", "val"],
        )
        result = validate_not_null(df, ["id"], action="filter")
        assert result.count() == 2  # row with id=None is dropped

    def test_filter_with_multiple_required_cols(self, spark):
        df = spark.createDataFrame(
            [("A", 1), (None, 2), ("C", None)],
            ["id", "val"],
        )
        result = validate_not_null(df, ["id", "val"], action="filter")
        assert result.count() == 1  # only ("A", 1) survives

    def test_report_does_not_change_data(self, spark, capsys):
        df = spark.createDataFrame(
            [("A", 1), (None, 2)],
            ["id", "val"],
        )
        result = validate_not_null(df, ["id"], action="report")
        assert result.count() == 2  # unchanged
        captured = capsys.readouterr()
        assert "1 nulls" in captured.out

    def test_invalid_action_raises(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        with pytest.raises(ValueError, match="action must be"):
            validate_not_null(df, ["val"], action="invalid")

    def test_missing_column_handled_gracefully(self, spark, capsys):
        df = spark.createDataFrame([(1,)], ["val"])
        result = validate_not_null(df, ["nonexistent"], action="report")
        captured = capsys.readouterr()
        assert "COLUMN MISSING" in captured.out
        assert result.count() == 1


# ──────────────────────────────────────────────────────────────────────────────
# Tests: standardize_strings
# ──────────────────────────────────────────────────────────────────────────────
class TestStandardizeStrings:
    def test_trims_and_lowercases_city(self, sample_df):
        cleaned = clean_column_names(sample_df)
        result = standardize_strings(cleaned)
        rows = result.select("customer_city").collect()
        cities = [r["customer_city"] for r in rows if r["customer_city"] is not None]
        for city in cities:
            assert city == city.strip().lower()

    def test_auto_detects_city_state_columns(self, sample_df):
        cleaned = clean_column_names(sample_df)
        result = standardize_strings(cleaned)
        row = result.filter(F.col("customer_state").isNotNull()).first()
        assert row["customer_state"] == row["customer_state"].lower().strip()

    def test_explicit_columns(self, spark):
        df = spark.createDataFrame(
            [("  HELLO  ",)],
            ["greeting"],
        )
        result = standardize_strings(df, columns=["greeting"])
        assert result.first()["greeting"] == "hello"

    def test_null_values_preserved(self, sample_df):
        cleaned = clean_column_names(sample_df)
        result = standardize_strings(cleaned)
        null_count = result.filter(F.col("customer_city").isNull()).count()
        assert null_count == 1  # original null row is preserved

    def test_no_matching_columns_returns_unchanged(self, spark):
        df = spark.createDataFrame([(1,)], ["val"])
        result = standardize_strings(df)
        assert result.columns == ["val"]
        assert result.count() == 1
