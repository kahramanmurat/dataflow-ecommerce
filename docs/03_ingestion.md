# PySpark Ingestion Layer

## Overview

The ingestion layer reads raw CSV files downloaded from Kaggle, applies a standardized transformation pipeline, and writes clean Parquet files ready for loading into Snowflake. It is organized into four sub-modules: schemas, transformations, utilities, and ingestion scripts.

**Directory:** `ingestion/`

```
ingestion/
|-- src/
|   |-- schemas.py           # PySpark StructType schemas for all 8 tables
|   |-- transformations.py   # Reusable transformation functions
|   `-- utils.py             # Spark session, path helpers, Parquet writer
|-- notebooks/
|   |-- 01_ingest_csv.py     # Batch CSV ingestion
|   |-- 02_ingest_json.py    # JSON review data ingestion
|   `-- 03_data_quality.py   # Post-ingestion validation
`-- tests/
    `-- test_transformations.py  # 25 unit tests
```

---

## Schemas (`ingestion/src/schemas.py`)

Defines strict PySpark `StructType` schemas for all 8 Olist datasets.

### Schema Definitions

| Schema | Fields | Notable Types |
|--------|--------|---------------|
| `ORDERS_SCHEMA` | 8 fields | Timestamps as `StringType` (cast later) |
| `ORDER_ITEMS_SCHEMA` | 7 fields | `DoubleType` for price, freight |
| `PRODUCTS_SCHEMA` | 9 fields | `IntegerType` for dimensions, `DoubleType` for weight |
| `CUSTOMERS_SCHEMA` | 5 fields | All `StringType` |
| `SELLERS_SCHEMA` | 4 fields | All `StringType` |
| `ORDER_PAYMENTS_SCHEMA` | 5 fields | `IntegerType` for installments, `DoubleType` for value |
| `ORDER_REVIEWS_SCHEMA` | 7 fields | `IntegerType` for score, `StringType` for timestamps |
| `GEOLOCATION_SCHEMA` | 5 fields | `DoubleType` for lat/lng |

### Design Decision: Timestamps as StringType

Timestamps are read as `StringType` during CSV ingestion to avoid parse errors. Actual casting to `TimestampType` happens in the transformation step (`cast_timestamp_columns`), which handles invalid formats gracefully by producing `null` instead of failing.

### DATASET_REGISTRY

A central dictionary mapping each table name to its metadata:

```python
DATASET_REGISTRY = {
    "orders": {
        "schema": ORDERS_SCHEMA,
        "filename": "olist_orders_dataset.csv",
        "timestamp_columns": ["order_purchase_timestamp", ...],
        "required_columns": ["order_id", "customer_id"]
    },
    # ... 7 more entries
}
```

This registry drives the ingestion scripts -- they iterate over it to process all tables uniformly.

---

## Transformations (`ingestion/src/transformations.py`)

Six pure-functional transformation functions. Each takes a PySpark DataFrame as input and returns a new DataFrame (no side effects).

### 1. `clean_column_names(df)`

- Lowercases all column names
- Strips leading/trailing whitespace
- Replaces interior whitespace sequences with underscores

**Example:** `" Order ID "` -> `"order_id"`

### 2. `remove_duplicates(df, subset=None)`

- Drops duplicate rows
- Can deduplicate by full row or by a subset of columns
- When `subset` is provided, keeps first occurrence

### 3. `cast_timestamp_columns(df, columns, fmt="yyyy-MM-dd HH:mm:ss")`

- Converts `StringType` columns to `TimestampType`
- Uses Java `SimpleDateFormat` pattern
- Silently skips columns that don't exist in the DataFrame
- Invalid timestamps become `null` (no pipeline failures)

### 4. `standardize_strings(df, columns=None)`

- Trims whitespace and lowercases string values
- If `columns` is `None`, auto-detects columns ending in `_city` or `_state`
- Ensures consistency for joins and aggregations

### 5. `validate_not_null(df, required_columns, action="filter")`

Two modes:
- **`"filter"`** -- Drops rows where any required column is null
- **`"report"`** -- Prints a null count summary without modifying data

Raises `ValueError` if `action` is neither `"filter"` nor `"report"`.

### 6. `add_ingestion_metadata(df, source_file=None)`

Appends two audit columns:
- `_ingested_at` -- Current timestamp (`current_timestamp()`)
- `_source_file` -- Literal filename or `input_file_name()` if not specified

### Transformation Pipeline Order

The scripts apply transformations in this fixed sequence:

```
1. clean_column_names
2. remove_duplicates
3. cast_timestamp_columns
4. standardize_strings
5. validate_not_null (filter mode)
6. add_ingestion_metadata
```

---

## Utilities (`ingestion/src/utils.py`)

Infrastructure helpers for Spark session management, logging, and I/O.

### `setup_logging(name, level)`

Creates a configured Python logger with formatted output (`YYYY-MM-DD HH:MM:SS`).

### `get_spark_session(app_name, master, enable_s3, extra_config)`

Builds a `SparkSession` with sensible defaults:
- UTC timezone
- Snappy compression for Parquet
- Dynamic partition overwrite mode
- Optional S3 support (configures Hadoop/AWS settings when `enable_s3=True`)
- Accepts arbitrary additional Spark configuration

### `get_s3_path(bucket, *parts)`

Constructs `s3a://` URIs from bucket name and path segments.

### `get_local_path(base_dir, *parts)`

Wrapper around `os.path.join` for filesystem paths.

### `write_to_parquet(df, output_path, mode, partition_by, coalesce)`

Writes DataFrames to Parquet format:
- `mode` -- Write mode (default: `"overwrite"`)
- `partition_by` -- Optional list of columns to partition by
- `coalesce` -- Optional integer to reduce output file count (reduces fragmentation)

---

## Ingestion Scripts (`ingestion/notebooks/`)

### `01_ingest_csv.py` -- Batch CSV Ingestion

**Purpose:** Ingests all 8 Olist CSV datasets and writes cleaned Parquet files.

**Key function: `ingest_dataset(spark, table_name, meta, input_dir, output_dir)`**
1. Reads CSV with schema from `DATASET_REGISTRY`
2. Applies the full 6-step transformation pipeline
3. Writes Parquet with 4 output files (`coalesce=4`)
4. Returns a summary dict: table name, status, input/output row counts, elapsed time

**CLI arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `--input-dir` | `data/raw` | Directory containing raw CSV files |
| `--output-dir` | `data/processed` | Directory for Parquet output |
| `--tables` | all | Optional subset of table names to ingest |

**Usage:**

```bash
# Ingest all tables
python ingestion/notebooks/01_ingest_csv.py

# Ingest specific tables
python ingestion/notebooks/01_ingest_csv.py --tables orders customers products
```

### `02_ingest_json.py` -- JSON Review Ingestion

**Purpose:** Ingests review data from JSON format (potentially nested) and writes flattened Parquet.

**Key function: `flatten_reviews(df)`**

Handles three nested JSON layouts transparently:
- Already flat (`review_comment_title`, `review_comment_message`) -- no change
- Nested under `comment.title`, `comment.message` -- extracts and lifts to top level
- Nested under `review_comment.title`, `review_comment.message` -- extracts and lifts

After flattening, the same 6-step transformation pipeline is applied with deduplication by `(review_id, order_id)`.

**CLI arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `--input-path` | `data/raw/olist_order_reviews_dataset.json` | JSON input file |
| `--output-path` | `data/processed/order_reviews_json` | Parquet output directory |

### `03_data_quality.py` -- Post-Ingestion Validation

**Purpose:** Validates the Parquet outputs from the ingestion step.

**QualityReport class:**
- Accumulates check results as `(table, check, status, detail)` tuples
- Statuses: `PASS`, `WARN`, `FAIL`
- `has_failures` property returns `True` if any `FAIL` status exists
- `print_report()` outputs a formatted table with counts per status

**Quality checks performed:**

| Check | Logic | FAIL Condition |
|-------|-------|---------------|
| `check_existence` | Verifies Parquet directory exists | Directory missing |
| `check_row_count` | Validates count within expected ranges | 0 rows |
| `check_null_counts` | Reports per-column null values | Required column has nulls |
| `check_schema` | Compares columns against `DATASET_REGISTRY` | Expected columns missing |

**Expected row count ranges** (used for `WARN` boundaries):

| Table | Min | Max |
|-------|-----|-----|
| orders | 90,000 | 110,000 |
| order_items | 100,000 | 120,000 |
| products | 30,000 | 40,000 |
| customers | 90,000 | 110,000 |

The script exits with code `1` if any check has `FAIL` status, making it suitable as a pipeline gate.

**CLI arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `--data-dir` | `data/processed` | Directory containing Parquet files |
| `--tables` | all | Optional subset of tables to check |

---

## Tests (`ingestion/tests/test_transformations.py`)

25 unit tests using pytest with a session-scoped local Spark session (`local[1]`).

### Test Fixtures

- **`spark`** -- Session-scoped SparkSession
- **`sample_df`** -- Reusable test DataFrame with 4 rows, mixed types, includes duplicates and nulls

### Test Classes

| Class | Tests | Coverage |
|-------|-------|----------|
| `TestCleanColumnNames` | 4 | Lowercase, space-to-underscore, trim, row preservation |
| `TestRemoveDuplicates` | 3 | Full-row dedup, subset dedup, no-op when unique |
| `TestCastTimestampColumns` | 4 | Valid cast, invalid-to-null, missing columns, column preservation |
| `TestAddIngestionMetadata` | 4 | Both columns added, literal source_file, timestamp type, default behavior |
| `TestValidateNotNull` | 5 | Filter mode, multi-column, report mode, invalid action error, missing column handling |
| `TestStandardizeStrings` | 5 | Trim+lowercase, auto-detection, explicit columns, null preservation, no-match no-op |

### Running Tests

```bash
# Via Makefile
make test

# Direct execution with coverage
pytest ingestion/tests/ -v --cov=ingestion/src --cov-report=term-missing
```
