# =============================================================================
# Root Outputs - Brazilian E-Commerce (Olist) Data Pipeline
# =============================================================================

# ---------------------------------------------------------------------------
# S3 Outputs
# ---------------------------------------------------------------------------

output "s3_raw_bucket_name" {
  description = "Name of the S3 bucket for raw ingested data."
  value       = module.s3.raw_bucket_name
}

output "s3_raw_bucket_arn" {
  description = "ARN of the S3 bucket for raw ingested data."
  value       = module.s3.raw_bucket_arn
}

output "s3_processed_bucket_name" {
  description = "Name of the S3 bucket for processed/transformed data."
  value       = module.s3.processed_bucket_name
}

output "s3_processed_bucket_arn" {
  description = "ARN of the S3 bucket for processed/transformed data."
  value       = module.s3.processed_bucket_arn
}

# ---------------------------------------------------------------------------
# Snowflake Outputs
# ---------------------------------------------------------------------------

output "snowflake_database_name" {
  description = "Name of the Snowflake database."
  value       = module.snowflake.database_name
}

output "snowflake_etl_warehouse_name" {
  description = "Name of the Snowflake ETL warehouse."
  value       = module.snowflake.etl_warehouse_name
}

output "snowflake_analytics_warehouse_name" {
  description = "Name of the Snowflake analytics warehouse."
  value       = module.snowflake.analytics_warehouse_name
}

output "snowflake_storage_integration_name" {
  description = "Name of the Snowflake storage integration for S3."
  value       = module.snowflake.storage_integration_name
}

output "snowflake_raw_stage_url" {
  description = "URL of the Snowflake external stage pointing to the raw S3 bucket."
  value       = module.snowflake.raw_stage_url
}

# ---------------------------------------------------------------------------
# IAM Outputs
# ---------------------------------------------------------------------------

output "iam_snowflake_role_arn" {
  description = "ARN of the IAM role that Snowflake assumes to access S3."
  value       = module.iam.role_arn
}

output "iam_snowflake_policy_arn" {
  description = "ARN of the IAM policy attached to the Snowflake S3 access role."
  value       = module.iam.policy_arn
}
