project_name   = "dataflow-pro"
environment    = "prod"
aws_region     = "us-east-1"
s3_bucket_name = "dataflow-pro-ecommerce-prod"

# Snowflake credentials (override via CLI or env vars)
# snowflake_account  = ""
# snowflake_user     = ""
# snowflake_password = ""

tags = {
  Project     = "DataFlow Pro"
  Environment = "prod"
  ManagedBy   = "Terraform"
}
