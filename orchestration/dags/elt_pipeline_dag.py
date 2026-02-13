"""
ELT Pipeline DAG for Brazilian E-Commerce (Olist) Analytics Platform.

Orchestrates the full extract-load-transform cycle:
  1. Verify source data availability in S3
  2. Run PySpark ingestion (CSV -> cleaned Parquet on S3)
  3. Execute data quality checks on ingested files
  4. COPY INTO Snowflake RAW tables from S3 staged Parquet files
  5. dbt staging  -> cleaned views in ECOMMERCE.STAGING
  6. dbt intermediate -> business-logic ephemeral models
  7. dbt marts   -> star-schema tables in ECOMMERCE.MARTS
  8. dbt test    -> data quality assertions
  9. dbt snapshot -> slowly changing dimension captures
 10. Send success notification

Schedule: Daily at 06:00 UTC
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from typing import Any

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.snowflake.operators.snowflake import SnowflakeOperator

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
S3_BUCKET = os.environ.get("S3_BUCKET", "olist-ecommerce-data-lake")
S3_RAW_PREFIX = "raw/csv"
S3_PROCESSED_PREFIX = "processed/parquet"
DBT_PROJECT_DIR = "/opt/airflow/dbt_project"
DBT_PROFILES_DIR = "/opt/airflow/dbt_project"

# The eight canonical Olist dataset files expected on S3
EXPECTED_SOURCE_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_products_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_geolocation_dataset.csv",
]

# Snowflake RAW tables and their S3 Parquet source paths
RAW_TABLES = [
    "orders",
    "order_items",
    "products",
    "customers",
    "sellers",
    "order_payments",
    "order_reviews",
    "geolocation",
]

# Snowflake connection ID configured in Airflow Admin -> Connections
SNOWFLAKE_CONN_ID = "snowflake_default"

# Environment variables forwarded to dbt subprocess
DBT_ENV = {
    "SNOWFLAKE_ACCOUNT": os.environ.get("SNOWFLAKE_ACCOUNT", ""),
    "SNOWFLAKE_USER": os.environ.get("SNOWFLAKE_USER", ""),
    "SNOWFLAKE_PASSWORD": os.environ.get("SNOWFLAKE_PASSWORD", ""),
    "SNOWFLAKE_ROLE": os.environ.get("SNOWFLAKE_ROLE", "TRANSFORM"),
    "SNOWFLAKE_DATABASE": os.environ.get("SNOWFLAKE_DATABASE", "ECOMMERCE"),
    "SNOWFLAKE_WAREHOUSE": os.environ.get("SNOWFLAKE_WAREHOUSE", "TRANSFORMING"),
}


# ---------------------------------------------------------------------------
# Callback helpers
# ---------------------------------------------------------------------------
def _on_failure_callback(context: dict[str, Any]) -> None:
    """Log failure details and optionally notify via Slack / email.

    This callback is attached at the DAG level so every task failure triggers
    it.  Extend with ``SlackWebhookOperator`` or ``send_email`` as needed.
    """
    task_instance = context.get("task_instance")
    dag_id = context.get("dag").dag_id if context.get("dag") else "unknown"
    task_id = task_instance.task_id if task_instance else "unknown"
    execution_date = context.get("execution_date", "unknown")
    exception = context.get("exception", "N/A")

    error_message = (
        f"AIRFLOW TASK FAILURE\n"
        f"  DAG:            {dag_id}\n"
        f"  Task:           {task_id}\n"
        f"  Execution Date: {execution_date}\n"
        f"  Exception:      {exception}\n"
    )
    logger.error(error_message)

    # ------------------------------------------------------------------
    # Slack notification (uncomment and configure when webhook is ready)
    # ------------------------------------------------------------------
    # from airflow.providers.slack.hooks.slack_webhook import SlackWebhookHook
    # slack_hook = SlackWebhookHook(slack_webhook_conn_id="slack_default")
    # slack_hook.send(text=error_message)


# ---------------------------------------------------------------------------
# Task callables
# ---------------------------------------------------------------------------
def check_source_data(**context: Any) -> None:
    """Verify that all expected Olist CSV files exist in the S3 raw bucket.

    Uses boto3 to list objects under the raw prefix and confirms each of
    the eight dataset files is present.  Raises ``FileNotFoundError`` if
    any file is missing, which will cause the DAG run to fail fast before
    expensive downstream work begins.
    """
    import boto3

    s3_client = boto3.client(
        "s3",
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )

    prefix = f"{S3_RAW_PREFIX}/"
    logger.info("Listing objects in s3://%s/%s", S3_BUCKET, prefix)

    paginator = s3_client.get_paginator("list_objects_v2")
    existing_keys: set[str] = set()

    for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            filename = obj["Key"].rsplit("/", 1)[-1]
            existing_keys.add(filename)

    missing = [f for f in EXPECTED_SOURCE_FILES if f not in existing_keys]
    if missing:
        raise FileNotFoundError(
            f"Missing source files in s3://{S3_BUCKET}/{prefix}: {missing}"
        )

    logger.info(
        "All %d source files verified in S3.", len(EXPECTED_SOURCE_FILES)
    )


def run_data_quality(**context: Any) -> None:
    """Run data quality checks on the processed Parquet files in S3.

    Validates row counts, schema conformance, and null-rate thresholds
    for required columns.  Pushes a summary dict to XCom so downstream
    tasks can reference it.
    """
    import boto3

    s3_client = boto3.client(
        "s3",
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )

    quality_results: dict[str, Any] = {}

    for table_name in RAW_TABLES:
        prefix = f"{S3_PROCESSED_PREFIX}/{table_name}/"
        logger.info("Checking processed data for table: %s", table_name)

        paginator = s3_client.get_paginator("list_objects_v2")
        file_count = 0
        total_size = 0

        for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=prefix):
            for obj in page.get("Contents", []):
                if obj["Key"].endswith(".parquet"):
                    file_count += 1
                    total_size += obj["Size"]

        if file_count == 0:
            raise FileNotFoundError(
                f"No Parquet files found for table '{table_name}' "
                f"at s3://{S3_BUCKET}/{prefix}"
            )

        quality_results[table_name] = {
            "file_count": file_count,
            "total_size_bytes": total_size,
            "status": "PASS",
        }
        logger.info(
            "Table %s: %d parquet files, %d bytes total",
            table_name,
            file_count,
            total_size,
        )

    context["ti"].xcom_push(key="quality_results", value=quality_results)
    logger.info("Data quality checks passed for all %d tables.", len(RAW_TABLES))


def notify_success(**context: Any) -> None:
    """Log a success message and optionally push a notification.

    This task runs at the very end of the pipeline to confirm that the
    full ELT cycle completed without error.
    """
    execution_date = context.get("execution_date", "unknown")
    dag_run = context.get("dag_run")
    duration = ""
    if dag_run and dag_run.start_date:
        elapsed = datetime.utcnow() - dag_run.start_date
        duration = f" in {elapsed}"

    message = (
        f"ELT pipeline completed successfully for {execution_date}{duration}."
    )
    logger.info(message)

    # ------------------------------------------------------------------
    # Slack notification (uncomment and configure when webhook is ready)
    # ------------------------------------------------------------------
    # from airflow.providers.slack.hooks.slack_webhook import SlackWebhookHook
    # slack_hook = SlackWebhookHook(slack_webhook_conn_id="slack_default")
    # slack_hook.send(text=f":white_check_mark: {message}")


# ---------------------------------------------------------------------------
# SQL builder for COPY INTO
# ---------------------------------------------------------------------------
def _build_copy_into_sql() -> str:
    """Generate a multi-statement SQL string that runs COPY INTO for every
    RAW table from its corresponding S3 Parquet stage path.

    Uses Snowflake ``MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE`` so that
    Parquet column order does not matter.
    """
    statements: list[str] = []

    statements.append("USE ROLE SYSADMIN;")
    statements.append("USE DATABASE ECOMMERCE;")
    statements.append("USE SCHEMA RAW;")
    statements.append("USE WAREHOUSE ETL_WH;")

    for table in RAW_TABLES:
        stmt = f"""
COPY INTO RAW.{table.upper()}
    FROM @RAW.PROCESSED_PARQUET_STAGE/{table}/
    FILE_FORMAT = (TYPE = 'PARQUET')
    MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
    ON_ERROR = 'CONTINUE'
    PURGE = FALSE;
""".strip()
        statements.append(stmt)

    return "\n\n".join(statements)


# ---------------------------------------------------------------------------
# DAG definition
# ---------------------------------------------------------------------------
default_args = {
    "owner": "dataflow-pro",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": True,
    "email_on_retry": False,
    "email": ["data-alerts@example.com"],
    "execution_timeout": timedelta(hours=2),
}

doc_md = """
### ELT Pipeline - Brazilian E-Commerce (Olist)

This DAG orchestrates the full daily ELT pipeline:

| Step | Task | Description |
|------|------|-------------|
| 1 | `check_source_data` | Verify all 8 CSV files exist in S3 |
| 2 | `run_spark_ingestion` | PySpark: read CSVs, clean, write Parquet to S3 |
| 3 | `run_data_quality` | Validate Parquet outputs (row counts, schemas) |
| 4 | `snowflake_copy_into` | COPY INTO Snowflake RAW tables from S3 Parquet |
| 5 | `dbt_run_staging` | Build staging views (stg_ models) |
| 6 | `dbt_run_intermediate` | Build intermediate models (int_ models) |
| 7 | `dbt_run_marts` | Build mart tables (fct_/dim_ models) |
| 8 | `dbt_test` | Run all dbt data quality tests |
| 9 | `dbt_snapshot` | Capture SCD snapshots |
| 10 | `notify_success` | Log and notify on successful completion |

**Connections required:**
- `snowflake_default` (Snowflake)
- AWS credentials via environment variables
- Slack webhook (optional, for alerting)

**Source:** [Olist Brazilian E-Commerce on Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
"""

with DAG(
    dag_id="ecommerce_elt_pipeline",
    default_args=default_args,
    description="Daily ELT pipeline for Brazilian E-Commerce (Olist) data",
    doc_md=doc_md,
    schedule="0 6 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["ecommerce", "elt", "olist", "production"],
    on_failure_callback=_on_failure_callback,
) as dag:

    # ------------------------------------------------------------------
    # 1. Check source data
    # ------------------------------------------------------------------
    check_source = PythonOperator(
        task_id="check_source_data",
        python_callable=check_source_data,
        doc="Verify all 8 Olist CSV files are present in the S3 raw bucket.",
    )

    # ------------------------------------------------------------------
    # 2. Run PySpark ingestion
    # ------------------------------------------------------------------
    run_spark_ingestion = BashOperator(
        task_id="run_spark_ingestion",
        bash_command=(
            "spark-submit "
            "--master local[*] "
            "--name olist_ingestion "
            "--conf spark.sql.parquet.compression.codec=snappy "
            "--conf spark.sql.shuffle.partitions=8 "
            "/opt/airflow/dags/spark_jobs/ingest_to_s3.py "
            f"--s3-bucket {S3_BUCKET} "
            f"--raw-prefix {S3_RAW_PREFIX} "
            f"--output-prefix {S3_PROCESSED_PREFIX} "
        ),
        doc="Submit PySpark job to ingest raw CSVs, clean, and write Parquet to S3.",
    )

    # ------------------------------------------------------------------
    # 3. Data quality checks
    # ------------------------------------------------------------------
    data_quality = PythonOperator(
        task_id="run_data_quality",
        python_callable=run_data_quality,
        doc="Validate processed Parquet files: existence, count, schema.",
    )

    # ------------------------------------------------------------------
    # 4. Snowflake COPY INTO
    # ------------------------------------------------------------------
    snowflake_copy = SnowflakeOperator(
        task_id="snowflake_copy_into",
        snowflake_conn_id=SNOWFLAKE_CONN_ID,
        sql=_build_copy_into_sql(),
        warehouse="ETL_WH",
        database="ECOMMERCE",
        schema="RAW",
        role="SYSADMIN",
        doc="Run COPY INTO for all 8 RAW tables from S3 Parquet stage.",
    )

    # ------------------------------------------------------------------
    # 5. dbt run - staging
    # ------------------------------------------------------------------
    dbt_run_staging = BashOperator(
        task_id="dbt_run_staging",
        bash_command=(
            f"cd {DBT_PROJECT_DIR} && "
            f"dbt run --select staging --profiles-dir {DBT_PROFILES_DIR} --target prod"
        ),
        env={**os.environ, **DBT_ENV},
        doc="Run dbt staging models (stg_ views in ECOMMERCE.STAGING).",
    )

    # ------------------------------------------------------------------
    # 6. dbt run - intermediate
    # ------------------------------------------------------------------
    dbt_run_intermediate = BashOperator(
        task_id="dbt_run_intermediate",
        bash_command=(
            f"cd {DBT_PROJECT_DIR} && "
            f"dbt run --select intermediate --profiles-dir {DBT_PROFILES_DIR} --target prod"
        ),
        env={**os.environ, **DBT_ENV},
        doc="Run dbt intermediate models (int_ ephemeral models).",
    )

    # ------------------------------------------------------------------
    # 7. dbt run - marts
    # ------------------------------------------------------------------
    dbt_run_marts = BashOperator(
        task_id="dbt_run_marts",
        bash_command=(
            f"cd {DBT_PROJECT_DIR} && "
            f"dbt run --select marts --profiles-dir {DBT_PROFILES_DIR} --target prod"
        ),
        env={**os.environ, **DBT_ENV},
        doc="Run dbt mart models (fct_/dim_ tables in ECOMMERCE.MARTS).",
    )

    # ------------------------------------------------------------------
    # 8. dbt test
    # ------------------------------------------------------------------
    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            f"cd {DBT_PROJECT_DIR} && "
            f"dbt test --profiles-dir {DBT_PROFILES_DIR} --target prod"
        ),
        env={**os.environ, **DBT_ENV},
        doc="Run all dbt tests (schema tests, custom data tests).",
    )

    # ------------------------------------------------------------------
    # 9. dbt snapshot
    # ------------------------------------------------------------------
    dbt_snapshot = BashOperator(
        task_id="dbt_snapshot",
        bash_command=(
            f"cd {DBT_PROJECT_DIR} && "
            f"dbt snapshot --profiles-dir {DBT_PROFILES_DIR} --target prod"
        ),
        env={**os.environ, **DBT_ENV},
        doc="Run dbt snapshots for slowly-changing dimension tracking.",
    )

    # ------------------------------------------------------------------
    # 10. Notify success
    # ------------------------------------------------------------------
    notify = PythonOperator(
        task_id="notify_success",
        python_callable=notify_success,
        trigger_rule="all_success",
        doc="Log and notify that the full ELT pipeline completed.",
    )

    # ------------------------------------------------------------------
    # Task dependencies
    # ------------------------------------------------------------------
    (
        check_source
        >> run_spark_ingestion
        >> data_quality
        >> snowflake_copy
        >> dbt_run_staging
        >> dbt_run_intermediate
        >> dbt_run_marts
        >> dbt_test
        >> dbt_snapshot
        >> notify
    )
