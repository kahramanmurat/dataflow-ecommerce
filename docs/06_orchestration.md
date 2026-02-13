# Airflow Orchestration

## Overview

Apache Airflow manages the end-to-end ELT pipeline scheduling and monitoring. Two DAGs handle the complete workflow: a main ELT pipeline DAG and a standalone dbt DAG.

**Directory:** `orchestration/`

```
orchestration/
|-- dags/
|   |-- elt_pipeline_dag.py   # Main end-to-end ELT pipeline
|   `-- dbt_dag.py             # Standalone dbt lifecycle
|-- plugins/
|   `-- __init__.py            # Custom Airflow operators (extensible)
`-- config/                    # Airflow configuration overrides
```

---

## Main ELT Pipeline (`elt_pipeline_dag.py`)

### Schedule and Configuration

| Setting | Value |
|---------|-------|
| Schedule | Daily at 06:00 UTC |
| Timeout | 2 hours |
| Retries | 2 |
| Retry delay | 5 minutes |
| Catchup | Disabled |
| Concurrency | Sequential (strict task dependencies) |

### Task Chain

The pipeline runs 10 tasks in strict sequence:

```
check_source_data
  --> run_spark_ingestion
    --> run_data_quality
      --> snowflake_copy_into
        --> dbt_run_staging
          --> dbt_run_intermediate
            --> dbt_run_marts
              --> dbt_test
                --> dbt_snapshot
                  --> notify_success
```

### Task Details

| # | Task ID | Type | Description |
|---|---------|------|-------------|
| 1 | `check_source_data` | Sensor/Check | Verifies all 8 Olist CSV files exist in the S3 raw prefix |
| 2 | `run_spark_ingestion` | PySpark | Reads CSVs, applies cleaning pipeline, writes Parquet to S3 processed prefix |
| 3 | `run_data_quality` | Validation | Validates Parquet outputs (row counts, schemas, nulls). Passes results via XCom |
| 4 | `snowflake_copy_into` | SQL | Generates and executes COPY INTO statements for all 8 RAW tables |
| 5 | `dbt_run_staging` | dbt | Builds staging views (`stg_*` models) |
| 6 | `dbt_run_intermediate` | dbt | Builds intermediate ephemeral models (`int_*` models) |
| 7 | `dbt_run_marts` | dbt | Builds mart tables (`fct_*`/`dim_*` models) |
| 8 | `dbt_test` | dbt | Runs all generic and singular data quality tests |
| 9 | `dbt_snapshot` | dbt | Captures SCD Type 2 snapshots (order status history) |
| 10 | `notify_success` | Notification | Logs pipeline completion; optionally sends Slack notification |

### Key Features

- **Strict sequential execution** -- No parallelization to ensure data consistency at each layer
- **Failure callback** -- Logs errors and supports Slack notification on task failure
- **XCom integration** -- Data quality check results are passed downstream for conditional logic
- **Dynamic SQL generation** -- COPY INTO handles all 8 tables in a single task
- **Exponential backoff** -- 2 retries with 5-minute delay between attempts

---

## Standalone dbt DAG (`dbt_dag.py`)

### Schedule and Configuration

| Setting | Value |
|---------|-------|
| Schedule | None (manual trigger or external trigger) |
| Timeout | 1 hour |
| Retries | 1 |
| Catchup | Disabled |

### Task Chain

```
dbt_deps --> dbt_seed --> dbt_run --> dbt_test --> dbt_snapshot --> dbt_docs_generate
```

### Task Details

| # | Task ID | Command | Description |
|---|---------|---------|-------------|
| 1 | `dbt_deps` | `dbt deps` | Installs packages (dbt_utils 1.1.1, dbt_expectations 0.10.3) |
| 2 | `dbt_seed` | `dbt seed` | Loads CSV seed data (e.g., category name translations) |
| 3 | `dbt_run` | `dbt run` | Builds all models (staging, intermediate, marts) |
| 4 | `dbt_test` | `dbt test` | Runs schema and data quality tests |
| 5 | `dbt_snapshot` | `dbt snapshot` | Captures SCD Type 2 snapshots |
| 6 | `dbt_docs_generate` | `dbt docs generate` | Generates documentation site artifacts |

### Key Features

- **Decoupled from ingestion** -- Can be triggered independently of the main ELT pipeline
- **Environment variable injection** -- Snowflake credentials are injected from the Airflow environment
- **Failure callback** -- Observability for failed dbt steps
- **Useful for:** Manual model rebuilds, documentation generation, ad-hoc testing

---

## Running Airflow

```bash
# Start Airflow services (webserver + scheduler + Postgres)
make airflow-up

# Access the UI
# URL: http://localhost:8080
# Username: admin
# Password: admin

# Stop Airflow
make airflow-down
```

## Environment Variables

Both DAGs require these environment variables (set in `docker-compose.yml` or `.env`):

| Variable | Description |
|----------|-------------|
| `SNOWFLAKE_ACCOUNT` | Snowflake account identifier |
| `SNOWFLAKE_USER` | Snowflake username |
| `SNOWFLAKE_PASSWORD` | Snowflake password |
| `SNOWFLAKE_ROLE` | Snowflake role (e.g., `TRANSFORM_ROLE`) |
| `SNOWFLAKE_WAREHOUSE` | Snowflake warehouse name |
| `SNOWFLAKE_DATABASE` | Snowflake database name |
| `AWS_ACCESS_KEY_ID` | AWS IAM access key |
| `AWS_SECRET_ACCESS_KEY` | AWS IAM secret key |
| `AWS_REGION` | AWS region (default: `us-east-1`) |
| `S3_BUCKET` | S3 bucket name |
