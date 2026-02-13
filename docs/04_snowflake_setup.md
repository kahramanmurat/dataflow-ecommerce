# Snowflake Setup

## Overview

The Snowflake layer provides the cloud data warehouse where raw data lands and dbt models are built. Setup consists of 6 SQL scripts run in sequence, plus monitoring queries for cost and performance analysis.

**Directory:** `snowflake/`

```
snowflake/
|-- setup/
|   |-- 01_databases.sql
|   |-- 02_schemas.sql
|   |-- 03_warehouses.sql
|   |-- 04_stages.sql
|   |-- 05_file_formats.sql
|   `-- 06_copy_into.sql
`-- monitoring/
    |-- cost_queries.sql
    `-- query_profiling.sql
```

---

## Setup Scripts

### `01_databases.sql` -- Database Creation

Creates the `ECOMMERCE` database and grants ownership to `SYSADMIN`.

This single database houses all four schemas (RAW, STAGING, INTERMEDIATE, MARTS).

### `02_schemas.sql` -- Schemas and RBAC

Creates four schemas and two roles with granular access control:

**Schemas:**

| Schema | Purpose | Data Resides Here |
|--------|---------|-------------------|
| `RAW` | Landing zone for S3 data, no transformations | 8 raw tables from COPY INTO |
| `STAGING` | Cleaned and renamed columns | dbt `stg_` views |
| `INTERMEDIATE` | Business logic joins and aggregations | dbt `int_` ephemeral models (not materialized) |
| `MARTS` | Star-schema consumption layer | dbt `fct_`/`dim_` tables |

**Roles:**

| Role | Permissions | Used By |
|------|-------------|---------|
| `TRANSFORM_ROLE` | SELECT on RAW; CREATE, DROP, SELECT, INSERT, UPDATE, DELETE on STAGING, INTERMEDIATE, MARTS | dbt, Airflow |
| `ANALYTICS_ROLE` | SELECT only on all schemas | Analysts, Streamlit dashboard |

This enforces least-privilege access: the dashboard cannot modify data, and the transformation pipeline cannot bypass the RAW layer.

### `03_warehouses.sql` -- Compute Warehouses and Cost Control

Creates two virtual warehouses with resource monitors:

| Warehouse | Size | Auto-Suspend | Auto-Resume | Purpose |
|-----------|------|-------------|-------------|---------|
| `ETL_WH` | XSMALL | 60 seconds | Yes | Data loading and dbt transforms |
| `ANALYTICS_WH` | XSMALL | 120 seconds | Yes | Dashboard queries and analyst access |

**Resource Monitors:**

| Monitor | Warehouse | Credit Quota | Triggers |
|---------|-----------|-------------|----------|
| `ETL_MONITOR` | ETL_WH | 10 credits/month | Notify at 75%, notify at 90%, suspend at 100% |
| `ANALYTICS_MONITOR` | ANALYTICS_WH | 20 credits/month | Notify at 75%, notify at 90%, suspend at 100% |

Auto-suspend prevents idle billing. Resource monitors provide hard spending caps.

### `04_stages.sql` -- External S3 Stages

Creates two external stages that point to S3 data lake locations:

| Stage | S3 Path | Purpose |
|-------|---------|---------|
| `RAW_CSV_STAGE` | `s3://<bucket>/raw/csv/` | Ingesting original Olist CSV files |
| `PROCESSED_PARQUET_STAGE` | `s3://<bucket>/processed/parquet/` | Loading PySpark-cleaned Parquet data |

Both stages use AWS credentials (access key + secret key). For production, a Storage Integration is recommended instead (see commented-out section in the script).

`DIRECTORY = TRUE` enables path listing for debugging.

### `05_file_formats.sql` -- File Format Definitions

Defines parsing rules for data ingestion:

| Format | Type | Key Settings |
|--------|------|-------------|
| `CSV_FORMAT` | CSV | Skip header row, double-quote field enclosure, trim spaces, null string handling (`''`, `'NA'`, `'N/A'`, `'null'`) |
| `PARQUET_FORMAT` | Parquet | Snappy compression |

### `06_copy_into.sql` -- RAW Table Creation and Loading

Creates 8 RAW tables mirroring the Olist dataset structure, then loads data from S3.

**RAW Tables:**

| Table | Key Columns | Notes |
|-------|-------------|-------|
| `RAW_ORDERS` | order_id, customer_id, order_status, 5 timestamp columns | Order lifecycle tracking |
| `RAW_ORDER_ITEMS` | order_id, product_id, seller_id, price, freight_value | Line items linking orders to products/sellers |
| `RAW_PRODUCTS` | product_id, category_name, dimensions, weight | Product metadata |
| `RAW_CUSTOMERS` | customer_id, customer_unique_id, zip, city, state | Customer demographics |
| `RAW_SELLERS` | seller_id, zip, city, state | Seller locations |
| `RAW_PAYMENTS` | order_id, payment_type, value, installments | Payment breakdown per order |
| `RAW_REVIEWS` | review_id, order_id, score (1-5), comments, timestamps | Customer reviews |
| `RAW_GEOLOCATION` | zip, lat, lng, city, state | Coordinate mapping |

**Loading Strategy:**
- `FORCE = FALSE` -- Idempotent; skips files already loaded
- `ON_ERROR = 'CONTINUE'` -- Partial load tolerance; bad rows are skipped
- Columns are intentionally wide (VARCHAR for IDs, FLOAT for money) to survive ingestion without errors
- The dbt staging layer applies stricter type casting

---

## Monitoring Queries

### `cost_queries.sql` -- Cost and Credit Analysis

Six queries for financial observability:

| # | Query | Purpose |
|---|-------|---------|
| 1 | Warehouse credit usage (last 30 days) | Which warehouses cost the most |
| 2 | Daily credit trends | Spot spending spikes |
| 3 | Cost by user | Allocate charges to teams |
| 4 | Storage costs | Database-level GB and estimated $/month |
| 5 | Most expensive queries (last 7 days) | Identify optimization opportunities |
| 6 | Resource monitor status | Check quota consumption vs. limits |

### `query_profiling.sql` -- Performance Analysis

Seven queries for identifying slow queries and tuning opportunities:

| # | Query | Purpose |
|---|-------|---------|
| 1 | Slow queries (>30s execution) | Optimization targets |
| 2 | Queue wait times | Warehouse sizing indicators |
| 3 | Spilling to disk | Queries needing more memory or restructuring |
| 4 | Table scan statistics | Clustering key candidates |
| 5 | Clustering depth analysis | SCD health and micro-partition efficiency |
| 6 | Warehouse utilization (7 days) | Right-sizing metrics |
| 7 | Query execution breakdown by type | Workload characterization |

---

## Running Setup

```bash
# View the setup order
make snowflake-setup

# Execute scripts in order via SnowSQL or the Snowflake UI:
snowflake/setup/01_databases.sql
snowflake/setup/02_schemas.sql
snowflake/setup/03_warehouses.sql
snowflake/setup/04_stages.sql
snowflake/setup/05_file_formats.sql
snowflake/setup/06_copy_into.sql
```

**Important:** Update the S3 bucket name and AWS credentials in `04_stages.sql` before executing.
