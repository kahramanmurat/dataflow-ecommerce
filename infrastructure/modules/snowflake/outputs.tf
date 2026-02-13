output "database_name" {
  description = "Name of the Snowflake database"
  value       = snowflake_database.ecommerce.name
}

output "etl_warehouse_name" {
  description = "Name of the ETL warehouse"
  value       = snowflake_warehouse.etl.name
}

output "analytics_warehouse_name" {
  description = "Name of the Analytics warehouse"
  value       = snowflake_warehouse.analytics.name
}

output "raw_schema_name" {
  description = "Name of the RAW schema"
  value       = snowflake_schema.raw.name
}

output "storage_integration_name" {
  description = "Name of the S3 storage integration"
  value       = snowflake_storage_integration.s3.name
}

output "transform_role_name" {
  description = "Name of the transform role"
  value       = snowflake_role.transform.name
}

output "analytics_role_name" {
  description = "Name of the analytics role"
  value       = snowflake_role.analytics.name
}
