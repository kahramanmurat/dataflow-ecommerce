# Documentation Index

Detailed technical documentation for the **DataFlow Pro: E-Commerce Analytics Pipeline**.

Each document covers a major component of the system. For a high-level overview and quick-start guide, see the project [README](../README.md).

---

## Table of Contents

| Document | Component | Description |
|----------|-----------|-------------|
| [01_architecture_overview.md](01_architecture_overview.md) | System | End-to-end architecture, data flow, and design principles |
| [02_data_extraction.md](02_data_extraction.md) | Extraction | Kaggle dataset download and source data details |
| [03_ingestion.md](03_ingestion.md) | Ingestion | PySpark schemas, transformations, ingestion scripts, and data quality |
| [04_snowflake_setup.md](04_snowflake_setup.md) | Warehouse | Snowflake databases, schemas, warehouses, stages, RBAC, and monitoring |
| [05_dbt_models.md](05_dbt_models.md) | Transformation | dbt project structure, staging/intermediate/marts layers, tests, and snapshots |
| [06_orchestration.md](06_orchestration.md) | Orchestration | Airflow DAGs, task dependencies, and scheduling |
| [07_dashboard.md](07_dashboard.md) | Visualization | Streamlit dashboard pages, charts, and demo mode |
| [08_infrastructure.md](08_infrastructure.md) | Infrastructure | Terraform modules for S3, IAM, and Snowflake provisioning |
| [09_cicd.md](09_cicd.md) | CI/CD | GitHub Actions workflows for PR validation and production deployment |
| [10_docker.md](10_docker.md) | Containerization | Dockerfiles, Docker Compose, and local development setup |
