# =============================================================================
# Snowflake Module - Data Warehouse Resources for Olist E-Commerce Pipeline
# =============================================================================
# Creates:
#   - Database: ECOMMERCE
#   - Schemas: RAW, STAGING, INTERMEDIATE, MARTS
#   - Warehouses: ETL_WH (xsmall), ANALYTICS_WH (xsmall)
#   - Roles: TRANSFORM_ROLE, ANALYTICS_ROLE with appropriate grants
#   - Storage integration for S3 connectivity
#   - External stage pointing to the raw S3 bucket
# =============================================================================

locals {
  database_name = upper("${var.project_name}_${var.environment}_ECOMMERCE")
  env_upper     = upper(var.environment)
}

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

resource "snowflake_database" "ecommerce" {
  name    = local.database_name
  comment = "Olist Brazilian E-Commerce data pipeline - ${var.environment} environment"
}

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

resource "snowflake_schema" "raw" {
  database = snowflake_database.ecommerce.name
  name     = "RAW"
  comment  = "Raw data ingested from S3 sources without transformation."
}

resource "snowflake_schema" "staging" {
  database = snowflake_database.ecommerce.name
  name     = "STAGING"
  comment  = "Staging area for data cleansing and initial transformations."
}

resource "snowflake_schema" "intermediate" {
  database = snowflake_database.ecommerce.name
  name     = "INTERMEDIATE"
  comment  = "Intermediate models joining and reshaping staged data."
}

resource "snowflake_schema" "marts" {
  database = snowflake_database.ecommerce.name
  name     = "MARTS"
  comment  = "Business-facing analytics models and aggregations."
}

# ---------------------------------------------------------------------------
# Warehouses
# ---------------------------------------------------------------------------

resource "snowflake_warehouse" "etl" {
  name           = upper("${var.project_name}_${var.environment}_ETL_WH")
  warehouse_size = "xsmall"
  auto_suspend   = 60
  auto_resume    = true

  initially_suspended  = true
  min_cluster_count    = 1
  max_cluster_count    = 1
  scaling_policy       = "STANDARD"

  comment = "Warehouse for ETL/ELT workloads - ${var.environment}"
}

resource "snowflake_warehouse" "analytics" {
  name           = upper("${var.project_name}_${var.environment}_ANALYTICS_WH")
  warehouse_size = "xsmall"
  auto_suspend   = 120
  auto_resume    = true

  initially_suspended  = true
  min_cluster_count    = 1
  max_cluster_count    = 1
  scaling_policy       = "STANDARD"

  comment = "Warehouse for analytics and BI queries - ${var.environment}"
}

# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------

resource "snowflake_role" "transform" {
  name    = upper("${var.project_name}_${var.environment}_TRANSFORM_ROLE")
  comment = "Role for dbt/ETL transformations - ${var.environment}"
}

resource "snowflake_role" "analytics" {
  name    = upper("${var.project_name}_${var.environment}_ANALYTICS_ROLE")
  comment = "Role for analytics users and BI tools - ${var.environment}"
}

# ---------------------------------------------------------------------------
# Role Grants - TRANSFORM_ROLE
# ---------------------------------------------------------------------------

# Database usage
resource "snowflake_database_grant" "transform_usage" {
  database_name = snowflake_database.ecommerce.name
  privilege     = "USAGE"
  roles         = [snowflake_role.transform.name]
}

# Schema usage for all schemas
resource "snowflake_schema_grant" "transform_raw_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.raw.name
  privilege     = "USAGE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_staging_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.staging.name
  privilege     = "USAGE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_intermediate_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.intermediate.name
  privilege     = "USAGE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_marts_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.marts.name
  privilege     = "USAGE"
  roles         = [snowflake_role.transform.name]
}

# Table select on RAW schema for transform role
resource "snowflake_schema_grant" "transform_raw_create_table" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.raw.name
  privilege     = "CREATE TABLE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_staging_create_table" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.staging.name
  privilege     = "CREATE TABLE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_intermediate_create_table" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.intermediate.name
  privilege     = "CREATE TABLE"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_marts_create_table" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.marts.name
  privilege     = "CREATE TABLE"
  roles         = [snowflake_role.transform.name]
}

# Create view grants for transform role
resource "snowflake_schema_grant" "transform_staging_create_view" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.staging.name
  privilege     = "CREATE VIEW"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_intermediate_create_view" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.intermediate.name
  privilege     = "CREATE VIEW"
  roles         = [snowflake_role.transform.name]
}

resource "snowflake_schema_grant" "transform_marts_create_view" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.marts.name
  privilege     = "CREATE VIEW"
  roles         = [snowflake_role.transform.name]
}

# Warehouse usage for transform role
resource "snowflake_warehouse_grant" "transform_etl_usage" {
  warehouse_name = snowflake_warehouse.etl.name
  privilege      = "USAGE"
  roles          = [snowflake_role.transform.name]
}

# ---------------------------------------------------------------------------
# Role Grants - ANALYTICS_ROLE
# ---------------------------------------------------------------------------

# Database usage
resource "snowflake_database_grant" "analytics_usage" {
  database_name = snowflake_database.ecommerce.name
  privilege     = "USAGE"
  roles         = [snowflake_role.analytics.name]
}

# Schema usage for marts (primary) and intermediate (for reference)
resource "snowflake_schema_grant" "analytics_marts_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.marts.name
  privilege     = "USAGE"
  roles         = [snowflake_role.analytics.name]
}

resource "snowflake_schema_grant" "analytics_intermediate_usage" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.intermediate.name
  privilege     = "USAGE"
  roles         = [snowflake_role.analytics.name]
}

# Select on all tables in marts
resource "snowflake_table_grant" "analytics_marts_select" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.marts.name
  privilege     = "SELECT"
  roles         = [snowflake_role.analytics.name]

  on_future = true
}

# Select on all tables in intermediate
resource "snowflake_table_grant" "analytics_intermediate_select" {
  database_name = snowflake_database.ecommerce.name
  schema_name   = snowflake_schema.intermediate.name
  privilege     = "SELECT"
  roles         = [snowflake_role.analytics.name]

  on_future = true
}

# Warehouse usage for analytics role
resource "snowflake_warehouse_grant" "analytics_wh_usage" {
  warehouse_name = snowflake_warehouse.analytics.name
  privilege      = "USAGE"
  roles          = [snowflake_role.analytics.name]
}

# ---------------------------------------------------------------------------
# Storage Integration for S3
# ---------------------------------------------------------------------------

resource "snowflake_storage_integration" "s3" {
  name    = upper("${var.project_name}_${var.environment}_S3_INTEGRATION")
  type    = "EXTERNAL_STAGE"
  enabled = true

  storage_provider         = "S3"
  storage_allowed_locations = ["s3://${var.raw_bucket_name}/"]
  storage_aws_role_arn     = var.iam_role_arn

  comment = "S3 storage integration for Olist raw data - ${var.environment}"
}

# ---------------------------------------------------------------------------
# External Stage (pointing to raw S3 bucket)
# ---------------------------------------------------------------------------

resource "snowflake_stage" "raw_s3" {
  name        = upper("${var.project_name}_${var.environment}_RAW_S3_STAGE")
  database    = snowflake_database.ecommerce.name
  schema      = snowflake_schema.raw.name
  url         = "s3://${var.raw_bucket_name}/raw/"
  comment     = "External stage for raw Olist data files in S3 - ${var.environment}"

  storage_integration = snowflake_storage_integration.s3.name

  file_format = "TYPE = CSV FIELD_OPTIONALLY_ENCLOSED_BY = '\"' SKIP_HEADER = 1"
}
