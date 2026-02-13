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

variable "s3_bucket_name" {
  description = "Name of the S3 data bucket"
  type        = string
}

variable "iam_role_arn" {
  description = "ARN of the IAM role for S3 access"
  type        = string
}

variable "etl_warehouse_size" {
  description = "Size of the ETL warehouse"
  type        = string
  default     = "XSMALL"
}

variable "analytics_warehouse_size" {
  description = "Size of the Analytics warehouse"
  type        = string
  default     = "XSMALL"
}

variable "tags" {
  description = "Tags for resources"
  type        = map(string)
  default     = {}
}
