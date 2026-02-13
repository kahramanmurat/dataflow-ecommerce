# Terraform Infrastructure

## Overview

Terraform provisions all cloud resources: S3 data lake buckets, IAM roles for cross-service access, and Snowflake database objects. The infrastructure is organized into reusable modules.

**Directory:** `infrastructure/`

```
infrastructure/
|-- main.tf              # Root module: providers, module calls, tags
|-- variables.tf         # Input variable definitions with validation
|-- outputs.tf           # Exported values for downstream tools
|-- environments/
|   |-- dev.tfvars       # Development environment variables
|   `-- prod.tfvars      # Production environment variables
`-- modules/
    |-- s3/              # S3 data lake buckets
    |   |-- main.tf
    |   |-- variables.tf
    |   `-- outputs.tf
    |-- iam/             # Cross-service IAM roles
    |   |-- main.tf
    |   |-- variables.tf
    |   `-- outputs.tf
    `-- snowflake/       # Snowflake database objects
        |-- main.tf
        |-- variables.tf
        `-- outputs.tf
```

---

## Root Configuration (`main.tf`)

### Provider Requirements

| Provider | Version | Purpose |
|----------|---------|---------|
| `hashicorp/aws` | >= 5.0 | S3 buckets, IAM roles |
| `Snowflake-Labs/snowflake` | >= 0.89 | Snowflake resources |
| Terraform | >= 1.5 | Core engine |

### Backend

A commented S3 backend configuration is included for production use (remote state storage with DynamoDB locking). Local state is used by default for development.

### Module Calls

Three modules are instantiated with common tags:

| Tag | Value |
|-----|-------|
| `Project` | Variable: `project_name` |
| `Environment` | Variable: `environment` |
| `ManagedBy` | `terraform` |
| `Pipeline` | `dataflow-pro` |

---

## Input Variables (`variables.tf`)

| Variable | Type | Default | Validation |
|----------|------|---------|-----------|
| `project_name` | string | `dataflow-pro` | 3-25 chars, lowercase alphanumeric + hyphens |
| `environment` | string | (required) | Must be `dev` or `prod` |
| `aws_region` | string | `us-east-1` | Valid AWS region format (`xx-xxxx-N`) |
| `s3_bucket_name` | string | (required) | 3-63 chars, AWS S3 naming rules |
| `snowflake_account` | string | (required) | Snowflake account identifier |
| `snowflake_user` | string | (required) | Snowflake username |
| `snowflake_password` | string | (required, sensitive) | Snowflake password |
| `tags` | map(string) | `{}` | Additional resource tags |

---

## Outputs (`outputs.tf`)

| Output | Description |
|--------|-------------|
| `s3_raw_bucket_name` | Name of the raw data S3 bucket |
| `s3_raw_bucket_arn` | ARN of the raw data S3 bucket |
| `s3_processed_bucket_name` | Name of the processed data S3 bucket |
| `s3_processed_bucket_arn` | ARN of the processed data S3 bucket |
| `snowflake_database_name` | Snowflake database name |
| `snowflake_warehouse_name` | Snowflake warehouse name |
| `snowflake_integration_name` | Snowflake storage integration name |
| `iam_role_arn` | ARN of the Snowflake-to-S3 IAM role |
| `iam_policy_arn` | ARN of the S3 access policy |
| `raw_stage_url` | S3 URL for Snowflake COPY INTO commands |

---

## S3 Module (`modules/s3/`)

Provisions the data lake storage layer.

### Resources Created

**Two S3 Buckets:**

| Bucket | Naming Pattern | Purpose |
|--------|---------------|---------|
| Raw | `{name}-raw-{env}` | Original Olist CSV files |
| Processed | `{name}-processed-{env}` | PySpark-cleaned Parquet files |

### Security Configuration

| Setting | Value |
|---------|-------|
| Versioning | Enabled (disaster recovery) |
| Encryption | SSE-S3 (AES-256) |
| Public access | Blocked (all four block settings enabled) |
| Bucket policy | Restricts access to Snowflake IAM role only |

### Lifecycle Rules

Cost optimization through automated storage tiering:

| Transition | Timing | Purpose |
|------------|--------|---------|
| Standard | Days 0-90 | Hot data, frequent access |
| Standard-IA | Day 90 | Infrequent access, lower cost |
| Glacier | Day 365 | Archival, lowest cost |
| Noncurrent version expiration | 90 days | Prevent version bloat |

### Folder Prefixes

Three prefix objects are created in each bucket: `raw/`, `processed/`, `archive/`

---

## IAM Module (`modules/iam/`)

Enables Snowflake to read data from S3 securely.

### Resources Created

**IAM Role:** `{project}-{env}-snowflake-s3-role`

| Configuration | Value |
|---------------|-------|
| Trust policy | Allows Snowflake's AWS user to assume the role |
| External ID | Required for cross-account security verification |
| Max session duration | 1 hour |

**IAM Policy:** Grants S3 read access

| Permission | Resources |
|------------|-----------|
| `s3:GetObject` | Both raw and processed bucket objects |
| `s3:GetObjectVersion` | Both raw and processed bucket objects |
| `s3:ListBucket` | Both raw and processed buckets |

This pattern avoids embedding AWS credentials in Snowflake stages -- instead, Snowflake assumes the IAM role via a Storage Integration.

---

## Snowflake Module (`modules/snowflake/`)

Provisions all Snowflake database objects.

### Resources Created

| Resource | Name | Details |
|----------|------|---------|
| Database | `{project}_{env}_ECOMMERCE` | Main analytics database |
| Schema: RAW | `RAW` | Landing zone |
| Schema: STAGING | `STAGING` | dbt staging views |
| Schema: INTERMEDIATE | `INTERMEDIATE` | dbt ephemeral models |
| Schema: MARTS | `MARTS` | Star-schema tables |
| Warehouse: ETL | `ETL_WH` | XSMALL, 60s auto-suspend |
| Warehouse: Analytics | `ANALYTICS_WH` | XSMALL, 120s auto-suspend |
| Role: Transform | `TRANSFORM_ROLE` | dbt and Airflow access |
| Role: Analytics | `ANALYTICS_ROLE` | Dashboard and analyst access |
| Storage Integration | S3 integration | External stage for S3 data |
| External Stage | Raw stage | Points to raw S3 bucket |

### Role Grants

| Role | Granted Permissions |
|------|-------------------|
| `TRANSFORM_ROLE` | CREATE/DROP/SELECT/INSERT/UPDATE/DELETE on STAGING, INTERMEDIATE, MARTS; SELECT on RAW |
| `ANALYTICS_ROLE` | SELECT on MARTS and INTERMEDIATE only |

---

## Running Terraform

```bash
cd infrastructure

# Initialize providers
terraform init

# Preview changes (development)
terraform plan -var-file=environments/dev.tfvars

# Apply changes (development)
terraform apply -var-file=environments/dev.tfvars

# Preview changes (production)
terraform plan -var-file=environments/prod.tfvars

# Apply changes (production -- requires approval)
terraform apply -var-file=environments/prod.tfvars

# Destroy all resources
terraform destroy -var-file=environments/dev.tfvars
```

### State Management

- **Development:** Local state file (`terraform.tfstate`)
- **Production:** Recommended to use the S3 backend with DynamoDB locking (uncomment in `main.tf`)
