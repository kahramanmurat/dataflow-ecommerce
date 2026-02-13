# Docker and Containerization

## Overview

Docker provides reproducible local development and production deployment. Two custom Dockerfiles build the Airflow and Streamlit services, and Docker Compose orchestrates the full stack.

**Files:**

```
Dockerfile.airflow       # Airflow orchestration container
Dockerfile.streamlit     # Dashboard container
docker-compose.yml       # Multi-service orchestration
```

---

## Airflow Container (`Dockerfile.airflow`)

### Base Image

`apache/airflow:2.9.1-python3.11`

### What It Installs

| Package | Version | Purpose |
|---------|---------|---------|
| `git` | System | Required for dbt package installation |
| `dbt-core` | 1.8.3 | SQL-based transformation engine |
| `dbt-snowflake` | 1.8.3 | Snowflake adapter for dbt |
| `snowflake-connector-python` | 3.10.0 | Snowflake connection library |
| `apache-airflow-providers-snowflake` | 5.5.0 | Airflow Snowflake integration |

### What It Copies

| Source | Destination | Purpose |
|--------|-------------|---------|
| `orchestration/dags/` | `/opt/airflow/dags/` | DAG definitions |
| `dbt_project/` | `/opt/airflow/dbt_project/` | dbt models and configuration |

---

## Streamlit Container (`Dockerfile.streamlit`)

### Base Image

`python:3.11-slim`

### Configuration

| Setting | Value |
|---------|-------|
| Working directory | `/app` |
| Exposed port | 8501 |
| Entrypoint | `streamlit run app.py --server.address 0.0.0.0` |
| Healthcheck | `curl -f http://localhost:8501/_stcore/health` |

### What It Installs

Dashboard Python dependencies from `dashboard/requirements.txt` (includes Streamlit, Plotly, snowflake-connector-python, pandas).

### What It Copies

| Source | Destination |
|--------|-------------|
| `dashboard/` | `/app/` |

---

## Docker Compose (`docker-compose.yml`)

### Services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `postgres` | `postgres:15` | 5432 | Airflow metadata database |
| `airflow-init` | Custom (Dockerfile.airflow) | -- | One-shot: initializes DB and creates admin user |
| `airflow-webserver` | Custom (Dockerfile.airflow) | 8080 | Airflow web UI |
| `airflow-scheduler` | Custom (Dockerfile.airflow) | -- | Airflow DAG scheduler |
| `streamlit` | Custom (Dockerfile.streamlit) | 8501 | Analytics dashboard |

### Shared Airflow Configuration (`x-airflow-common`)

All Airflow services share a YAML anchor with common settings:

| Setting | Value |
|---------|-------|
| Executor | `LocalExecutor` |
| Database | PostgreSQL (internal `postgres` service) |
| Load examples | Disabled |
| DAGs folder | `/opt/airflow/dags` |

### Volume Mounts

| Host Path | Container Path | Purpose |
|-----------|---------------|---------|
| `orchestration/dags/` | `/opt/airflow/dags` | DAG definitions (live reload) |
| `orchestration/plugins/` | `/opt/airflow/plugins` | Custom operators |
| `orchestration/config/` | `/opt/airflow/config` | Configuration overrides |
| `dbt_project/` | `/opt/airflow/dbt_project` | dbt models |
| `orchestration/logs/` | `/opt/airflow/logs` | Airflow task logs |
| `dashboard/` | `/app` | Dashboard code (live reload for Streamlit) |

### Environment Variables

Passed through from the host `.env` file:

| Variable | Service | Default |
|----------|---------|---------|
| `SNOWFLAKE_ACCOUNT` | All | Required |
| `SNOWFLAKE_USER` | All | Required |
| `SNOWFLAKE_PASSWORD` | All | Required |
| `SNOWFLAKE_ROLE` | Airflow: Required / Streamlit: `ANALYTICS_ROLE` | -- |
| `SNOWFLAKE_WAREHOUSE` | Airflow: Required / Streamlit: `ANALYTICS_WH` | -- |
| `SNOWFLAKE_DATABASE` | Airflow: Required / Streamlit: `ECOMMERCE` | -- |
| `SNOWFLAKE_SCHEMA` | Streamlit only | `MARTS` |
| `AWS_ACCESS_KEY_ID` | Airflow only | Required |
| `AWS_SECRET_ACCESS_KEY` | Airflow only | Required |
| `AWS_REGION` | Airflow only | `us-east-1` |
| `S3_BUCKET` | Airflow only | Required |

### Healthchecks

| Service | Check | Interval |
|---------|-------|----------|
| Postgres | `pg_isready -U airflow` | 10s |
| Airflow Webserver | `curl -f http://localhost:8080/health` | 30s |
| Airflow Scheduler | `airflow jobs check --job-type SchedulerJob` | 30s |
| Streamlit | `curl -f http://localhost:8501/_stcore/health` | (via Dockerfile) |

### Dependency Chain

```
postgres (healthy)
  --> airflow-init (runs once)
  --> airflow-webserver (always restart)
  --> airflow-scheduler (always restart)

streamlit (independent, restart unless-stopped)
```

### Persistent Volume

| Volume | Purpose |
|--------|---------|
| `postgres_data` | Airflow metadata database persistence across restarts |

---

## Common Commands

```bash
# Build all Docker images
make docker-build

# Start all services
make docker-up
# or: docker-compose up -d

# Start only Airflow
make airflow-up
# or: docker-compose up -d airflow-webserver airflow-scheduler

# Start only Streamlit
docker-compose up -d streamlit

# View logs
docker-compose logs -f airflow-webserver
docker-compose logs -f streamlit

# Stop all services
make docker-down
# or: docker-compose down

# Stop and remove volumes (full reset)
docker-compose down -v
```

### Access URLs

| Service | URL | Credentials |
|---------|-----|-------------|
| Airflow UI | http://localhost:8080 | admin / admin |
| Streamlit Dashboard | http://localhost:8501 | -- |
| PostgreSQL | localhost:5432 | airflow / airflow |
