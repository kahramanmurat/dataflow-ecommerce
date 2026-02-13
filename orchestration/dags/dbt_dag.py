"""
dbt Build & Test DAG for Brazilian E-Commerce (Olist) Analytics Platform.

This DAG handles the complete dbt lifecycle independently of the main ELT
pipeline.  It can be triggered manually for ad-hoc dbt runs or invoked
externally by the ``ecommerce_elt_pipeline`` DAG via TriggerDagRunOperator.

Execution flow:
  1. dbt deps     - install dbt packages (dbt_utils, dbt_expectations)
  2. dbt seed     - load seed/reference data into Snowflake
  3. dbt run      - build all models (staging -> intermediate -> marts)
  4. dbt test     - run schema tests and custom data tests
  5. dbt snapshot - capture SCD snapshot records
  6. dbt docs generate - build documentation catalog and manifest

Schedule: None (triggered externally or run manually)
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
DBT_PROJECT_DIR = "/opt/airflow/dbt_project"
DBT_PROFILES_DIR = "/opt/airflow/dbt_project"
DBT_TARGET = os.environ.get("DBT_TARGET", "prod")

# Snowflake connection environment variables required by dbt profiles.yml.
# These are injected by docker-compose.yml from the host environment.
DBT_ENV = {
    "SNOWFLAKE_ACCOUNT": os.environ.get("SNOWFLAKE_ACCOUNT", ""),
    "SNOWFLAKE_USER": os.environ.get("SNOWFLAKE_USER", ""),
    "SNOWFLAKE_PASSWORD": os.environ.get("SNOWFLAKE_PASSWORD", ""),
    "SNOWFLAKE_ROLE": os.environ.get("SNOWFLAKE_ROLE", "TRANSFORM"),
    "SNOWFLAKE_DATABASE": os.environ.get("SNOWFLAKE_DATABASE", "ECOMMERCE"),
    "SNOWFLAKE_WAREHOUSE": os.environ.get("SNOWFLAKE_WAREHOUSE", "TRANSFORMING"),
}

# Base dbt command with common flags
DBT_BASE_CMD = (
    f"cd {DBT_PROJECT_DIR} && "
    f"dbt --no-use-colors"
)
DBT_GLOBAL_FLAGS = f"--profiles-dir {DBT_PROFILES_DIR} --target {DBT_TARGET}"


# ---------------------------------------------------------------------------
# Helper to build full env dict (inherit process env + overlay dbt vars)
# ---------------------------------------------------------------------------
def _build_env() -> dict[str, str]:
    """Merge current process environment with dbt-specific variables.

    Returning the merged dict ensures that BashOperator children inherit
    PATH, HOME, and other essentials while also receiving Snowflake
    credentials.
    """
    env = os.environ.copy()
    env.update(DBT_ENV)
    return env


# ---------------------------------------------------------------------------
# Failure callback
# ---------------------------------------------------------------------------
def _on_failure_callback(context: dict) -> None:
    """Log failure details for observability."""
    task_instance = context.get("task_instance")
    dag_id = context.get("dag").dag_id if context.get("dag") else "unknown"
    task_id = task_instance.task_id if task_instance else "unknown"
    exception = context.get("exception", "N/A")

    logger.error(
        "dbt DAG task failure - DAG: %s | Task: %s | Exception: %s",
        dag_id,
        task_id,
        exception,
    )

    # ------------------------------------------------------------------
    # Slack notification (uncomment when webhook is configured)
    # ------------------------------------------------------------------
    # from airflow.providers.slack.hooks.slack_webhook import SlackWebhookHook
    # hook = SlackWebhookHook(slack_webhook_conn_id="slack_default")
    # hook.send(
    #     text=f":x: dbt task `{task_id}` failed in DAG `{dag_id}`.\n"
    #          f"Exception: {exception}"
    # )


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
    "execution_timeout": timedelta(hours=1),
}

doc_md = """
### dbt Build & Test - Brazilian E-Commerce (Olist)

Standalone DAG for the dbt lifecycle.  Can be triggered manually from the
Airflow UI or externally from the `ecommerce_elt_pipeline` DAG.

| Step | Task | dbt Command |
|------|------|-------------|
| 1 | `dbt_deps` | `dbt deps` - install packages (dbt_utils, dbt_expectations) |
| 2 | `dbt_seed` | `dbt seed` - load CSV seed data into Snowflake |
| 3 | `dbt_run` | `dbt run` - build all models (staging, intermediate, marts) |
| 4 | `dbt_test` | `dbt test` - run all schema and data tests |
| 5 | `dbt_snapshot` | `dbt snapshot` - capture SCD snapshot rows |
| 6 | `dbt_docs_generate` | `dbt docs generate` - build documentation site |

**Environment variables required:**
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_USER`
- `SNOWFLAKE_PASSWORD`
- `SNOWFLAKE_ROLE` (default: `TRANSFORM`)
- `SNOWFLAKE_DATABASE` (default: `ECOMMERCE`)
- `SNOWFLAKE_WAREHOUSE` (default: `TRANSFORMING`)

**dbt packages:**
- `dbt-labs/dbt_utils` 1.1.1
- `calogica/dbt_expectations` 0.10.3
"""

with DAG(
    dag_id="dbt_build_and_test",
    default_args=default_args,
    description="dbt build, test, snapshot, and docs for Olist e-commerce analytics",
    doc_md=doc_md,
    schedule=None,  # Triggered externally or run manually
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["dbt", "ecommerce", "olist", "transformation"],
    on_failure_callback=_on_failure_callback,
) as dag:

    # ------------------------------------------------------------------
    # 1. dbt deps - install packages
    # ------------------------------------------------------------------
    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"{DBT_BASE_CMD} deps {DBT_GLOBAL_FLAGS}",
        env=_build_env(),
        doc="Install dbt packages defined in packages.yml (dbt_utils, dbt_expectations).",
    )

    # ------------------------------------------------------------------
    # 2. dbt seed - load seed/reference data
    # ------------------------------------------------------------------
    dbt_seed = BashOperator(
        task_id="dbt_seed",
        bash_command=f"{DBT_BASE_CMD} seed {DBT_GLOBAL_FLAGS} --full-refresh",
        env=_build_env(),
        doc="Load CSV seed files into Snowflake (e.g. category translations, mappings).",
    )

    # ------------------------------------------------------------------
    # 3. dbt run - build all models
    # ------------------------------------------------------------------
    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=f"{DBT_BASE_CMD} run {DBT_GLOBAL_FLAGS}",
        env=_build_env(),
        doc="Build all dbt models: staging views, intermediate CTEs, mart tables.",
    )

    # ------------------------------------------------------------------
    # 4. dbt test - run all tests
    # ------------------------------------------------------------------
    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=f"{DBT_BASE_CMD} test {DBT_GLOBAL_FLAGS}",
        env=_build_env(),
        doc="Run all dbt tests (unique, not_null, relationships, custom).",
    )

    # ------------------------------------------------------------------
    # 5. dbt snapshot - SCD tracking
    # ------------------------------------------------------------------
    dbt_snapshot = BashOperator(
        task_id="dbt_snapshot",
        bash_command=f"{DBT_BASE_CMD} snapshot {DBT_GLOBAL_FLAGS}",
        env=_build_env(),
        doc="Capture slowly-changing dimension snapshots.",
    )

    # ------------------------------------------------------------------
    # 6. dbt docs generate - build documentation
    # ------------------------------------------------------------------
    dbt_docs_generate = BashOperator(
        task_id="dbt_docs_generate",
        bash_command=f"{DBT_BASE_CMD} docs generate {DBT_GLOBAL_FLAGS}",
        env=_build_env(),
        doc="Generate dbt documentation (catalog.json and manifest.json).",
    )

    # ------------------------------------------------------------------
    # Task dependencies - strict sequential chain
    # ------------------------------------------------------------------
    (
        dbt_deps
        >> dbt_seed
        >> dbt_run
        >> dbt_test
        >> dbt_snapshot
        >> dbt_docs_generate
    )
