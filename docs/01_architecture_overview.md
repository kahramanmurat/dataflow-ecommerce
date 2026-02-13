# Architecture Overview

## System Architecture

```
                         DataFlow Pro -- System Architecture
 ============================================================================

   +----------+     +-----------+     +----------+     +----------+     +------------+
   |          |     |           |     |          |     |          |     |            |
   |  Kaggle  | --> |  PySpark  | --> |  AWS S3  | --> | Snowflake| --> |  Streamlit |
   | (source) |     | (ingest)  |     | (lake)   |     |  (DWH)   |     | (dashboard)|
   |          |     |           |     |          |     |          |     |            |
   +----------+     +-----------+     +----------+     +----+-----+     +------------+
                                                            |
                                                       +----+-----+
                                                       |          |
                                                       |   dbt    |
                                                       | (models) |
                                                       |          |
                                                       +----------+

   Orchestration: Apache Airflow          Infrastructure: Terraform
   CI/CD:         GitHub Actions          Monitoring:     dbt tests + Airflow alerts

 ============================================================================
```

## End-to-End Data Flow

```
Kaggle CSVs --> PySpark (clean/validate) --> S3 Parquet --> Snowflake RAW
  --> dbt staging (views) --> dbt intermediate (ephemeral CTEs)
    --> dbt marts (star schema tables) --> Streamlit dashboard
```

### Step-by-Step Flow

1. **Extract** -- `scripts/download_dataset.py` downloads 9 CSV files (~100K orders, 8 entity tables) from Kaggle via the API.
2. **Transform & Load (Ingestion)** -- PySpark reads raw CSVs, applies schema validation, deduplication, timestamp casting, and string standardization, then writes clean Parquet files to S3.
3. **Load into Warehouse** -- Snowflake `COPY INTO` loads Parquet from the S3 stage into the RAW schema.
4. **Model (dbt)** -- Three-layer dbt project (staging, intermediate, marts) builds a clean analytics-ready star schema.
5. **Serve** -- Streamlit dashboard queries the marts layer to visualize KPIs, trends, and geographic distribution.

## Tech Stack

| Layer              | Technology                        | Purpose                                   |
|--------------------|-----------------------------------|-------------------------------------------|
| **Source Data**    | Kaggle API                        | Download the Olist Brazilian E-Commerce dataset |
| **Ingestion**      | PySpark 3.5                       | Schema enforcement, cleaning, Parquet conversion |
| **Storage**        | AWS S3                            | Data lake (raw + processed zones)         |
| **Warehouse**      | Snowflake                         | Cloud data warehouse with RBAC            |
| **Transformation** | dbt-core 1.8                      | SQL-based ELT modeling (staging/intermediate/marts) |
| **Orchestration**  | Apache Airflow 2.9                | DAG scheduling and pipeline monitoring    |
| **Visualization**  | Streamlit 1.35 + Plotly           | Interactive analytics dashboard           |
| **Infrastructure** | Terraform 1.5+                    | IaC for S3, IAM, and Snowflake resources  |
| **CI/CD**          | GitHub Actions                    | Automated testing, linting, deployment    |
| **Containerization** | Docker + Docker Compose         | Reproducible local development            |
| **Testing**        | pytest, dbt tests, Great Expectations (dbt_expectations) | Data quality at every layer |

## Key Design Principles

1. **Modular Architecture** -- Each concern (ingestion, transformation, consumption) is isolated in its own directory with its own dependencies.
2. **Scalability** -- Cloud-native services (AWS S3 + Snowflake) handle growing data volumes. Auto-scaling is disabled for cost control in dev but can be enabled for production.
3. **Reliability** -- Retry logic in Airflow, data quality checks at every layer, and dbt test assertions ensure data integrity.
4. **Observability** -- Comprehensive cost monitoring, query profiling, and resource usage tracking in Snowflake. Airflow provides DAG-level alerting.
5. **Security** -- Role-based access control in Snowflake, encrypted S3 storage, no embedded credentials (all via environment variables), and IAM role federation for cross-service access.
6. **Cost Optimization** -- S3 lifecycle rules (Standard -> Standard-IA -> Glacier), Snowflake resource monitors with credit quotas, and warehouse auto-suspend.
7. **DevOps Best Practices** -- Infrastructure-as-Code (Terraform), CI/CD with approval gates, containerization, and isolated CI schemas per pull request.
8. **Data Governance** -- Clear data lineage from raw through staging and intermediate to consumption-ready marts. Source freshness monitoring warns when data is stale.

## Monitoring Overview

| Layer         | Mechanism                          | Details                                      |
|---------------|------------------------------------|----------------------------------------------|
| **Ingestion** | PySpark row-count logging          | Input vs. output row counts per table         |
| **Warehouse** | Snowflake source freshness         | `warn_after: 24h`, `error_after: 48h`        |
| **dbt**       | Schema tests + dbt_expectations    | Uniqueness, not-null, accepted values, ranges |
| **Airflow**   | DAG-level email alerts             | On task failure and SLA miss                  |
| **Dashboard** | Streamlit health check             | Docker HEALTHCHECK on `/_stcore/health`       |
| **CI/CD**     | GitHub Actions status checks       | Required to pass before merge                 |
