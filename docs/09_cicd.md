# CI/CD Pipelines

## Overview

Two GitHub Actions workflows automate testing and deployment: one for pull request validation and one for production deployment.

**Directory:** `.github/workflows/`

```
.github/workflows/
|-- dbt_ci.yml     # PR validation for dbt changes
`-- deploy.yml     # Full deployment pipeline
```

---

## dbt CI Workflow (`dbt_ci.yml`)

### Trigger

Runs on pull requests that modify files in `dbt_project/**`.

### Concurrency

Uses a concurrency group per PR number -- prevents parallel runs from the same PR from colliding.

### Steps

| # | Step | Description |
|---|------|-------------|
| 1 | Checkout | Full git history for `state:modified+` detection |
| 2 | Python setup | Python 3.11 with pip caching |
| 3 | Install dbt | `dbt-core` and `dbt-snowflake` v1.8.3 |
| 4 | `dbt deps` | Install packages (dbt_utils, dbt_expectations) |
| 5 | `dbt compile` | Validate SQL syntax and ref/source resolution |
| 6 | Fetch manifest | Download production manifest from main branch for state comparison |
| 7 | `dbt build` | Build only modified models + downstream dependencies (`state:modified+`). Falls back to full build if no base manifest exists. |
| 8 | `dbt test` | Run all generic and singular tests |
| 9 | CI cleanup | Drop the ephemeral `CI_PR_<number>` schema |

### Isolated CI Schemas

Each pull request gets its own Snowflake schema (`CI_PR_42`, `CI_PR_87`, etc.):
- Parallel PRs never conflict with each other
- The cleanup step always runs (even on failure) to prevent schema bloat
- Deferred execution uses production models for unmodified dependencies

### Environment Variables

All Snowflake credentials are loaded from GitHub repository secrets.

---

## Deployment Workflow (`deploy.yml`)

### Trigger

- **Push to `main`:** Full deployment pipeline
- **Pull request:** Terraform plan only (no apply)

### Job Chain

```
lint-and-test --> terraform-plan/apply --> dbt-deploy --> deploy-dashboard
```

### Job 1: Lint and Test

| Step | Tool | Configuration |
|------|------|---------------|
| Python linting | flake8 | Max line length: 120 characters |
| Code formatting | black | Check mode (fails if unformatted) |
| Unit tests | pytest | Runs `ingestion/tests/` |
| Artifacts | Upload | Test results uploaded as build artifacts |

### Job 2: Terraform Plan (PRs only)

| Step | Description |
|------|-------------|
| Terraform init | Initialize providers |
| Terraform validate | Validate syntax |
| Terraform plan | Generate execution plan |
| Artifact upload | Save `tfplan` for review |

### Job 3: Terraform Apply (main branch only)

| Setting | Value |
|---------|-------|
| Environment | `production` (requires manual approval) |
| Depends on | lint-and-test |
| Action | `terraform apply` with the saved plan |

### Job 4: dbt Deploy

| Setting | Value |
|---------|-------|
| Environment | `production` (requires manual approval) |
| Depends on | terraform-apply |
| Actions | `dbt run --target prod --full-refresh`, `dbt test`, `dbt docs generate` |
| Artifacts | Documentation artifacts uploaded |

### Job 5: Deploy Dashboard

| Setting | Value |
|---------|-------|
| Environment | `production` |
| Depends on | dbt-deploy |
| Actions | Build Streamlit Docker image, push to GHCR |
| Image tags | Git SHA + `latest` |
| Optimization | Docker layer caching for faster builds |

---

## Required GitHub Secrets

| Secret | Description |
|--------|-------------|
| `SNOWFLAKE_ACCOUNT` | Snowflake account identifier |
| `SNOWFLAKE_USER` | Snowflake username |
| `SNOWFLAKE_PASSWORD` | Snowflake password |
| `SNOWFLAKE_ROLE` | Snowflake role (e.g., `TRANSFORM_ROLE`) |
| `SNOWFLAKE_WAREHOUSE` | Snowflake warehouse name |
| `SNOWFLAKE_DATABASE` | Snowflake database name |
| `AWS_ACCESS_KEY_ID` | AWS IAM access key |
| `AWS_SECRET_ACCESS_KEY` | AWS IAM secret key |
| `AWS_REGION` | AWS region (e.g., `us-east-1`) |
| `DOCKER_REGISTRY` | Container registry URL |
| `DOCKER_USERNAME` | Registry username |
| `DOCKER_PASSWORD` | Registry password or token |

---

## GitHub Environment Protection

The `production` environment should be configured with:
- **Required reviewers** -- At least one approval before deployment
- **Deployment protection rules** -- Optional wait timer, branch restrictions
- **Environment secrets** -- Production-specific credentials

This ensures that infrastructure changes and production deployments always require human approval.
