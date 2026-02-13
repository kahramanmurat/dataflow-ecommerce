# =============================================================================
# S3 Module Variables
# =============================================================================

variable "project_name" {
  description = "Name of the project, used for resource naming."
  type        = string
}

variable "environment" {
  description = "Deployment environment (dev or prod)."
  type        = string
}

variable "s3_bucket_name" {
  description = "Base name for S3 buckets. Suffixed with '-raw-<env>' and '-processed-<env>'."
  type        = string
}

variable "iam_role_arn" {
  description = "ARN of the IAM role permitted to access these buckets (e.g., Snowflake role)."
  type        = string
}

variable "tags" {
  description = "Tags to apply to all S3 resources."
  type        = map(string)
  default     = {}
}
