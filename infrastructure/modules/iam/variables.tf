variable "project_name" {
  description = "Project name for resource naming"
  type        = string
}

variable "environment" {
  description = "Environment (dev/prod)"
  type        = string
}

variable "s3_bucket_arn" {
  description = "ARN of the S3 data bucket"
  type        = string
}

variable "snowflake_aws_iam_user_arn" {
  description = "Snowflake AWS IAM user ARN (from DESCRIBE INTEGRATION)"
  type        = string
  default     = "arn:aws:iam::root"
}

variable "snowflake_external_id" {
  description = "Snowflake external ID (from DESCRIBE INTEGRATION)"
  type        = string
  default     = "0000"
}

variable "tags" {
  description = "Tags for resources"
  type        = map(string)
  default     = {}
}
