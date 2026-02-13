# =============================================================================
# Root Variables - Brazilian E-Commerce (Olist) Data Pipeline
# =============================================================================

# ---------------------------------------------------------------------------
# Project Metadata
# ---------------------------------------------------------------------------

variable "project_name" {
  description = "Name of the project, used as a prefix for all resource names."
  type        = string
  default     = "dataflow-pro"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.project_name))
    error_message = "Project name must be 3-25 lowercase alphanumeric characters or hyphens, starting with a letter."
  }
}

variable "environment" {
  description = "Deployment environment (dev or prod)."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "Environment must be either 'dev' or 'prod'."
  }
}

variable "aws_region" {
  description = "AWS region for resource deployment."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = can(regex("^[a-z]{2}-[a-z]+-[0-9]{1}$", var.aws_region))
    error_message = "Must be a valid AWS region identifier (e.g., us-east-1)."
  }
}

# ---------------------------------------------------------------------------
# S3 Configuration
# ---------------------------------------------------------------------------

variable "s3_bucket_name" {
  description = "Base name for the S3 data buckets. Environment suffix is appended automatically."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.s3_bucket_name))
    error_message = "S3 bucket name must comply with AWS naming rules: 3-63 lowercase alphanumeric characters, hyphens, or periods."
  }
}

# ---------------------------------------------------------------------------
# Snowflake Configuration
# ---------------------------------------------------------------------------

variable "snowflake_account" {
  description = "Snowflake account identifier (e.g., 'xy12345.us-east-1')."
  type        = string
}

variable "snowflake_user" {
  description = "Snowflake username for the Terraform provider."
  type        = string
}

variable "snowflake_password" {
  description = "Snowflake password for the Terraform provider."
  type        = string
  sensitive   = true
}

# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

variable "tags" {
  description = "Additional tags to apply to all resources. Merged with default project tags."
  type        = map(string)
  default     = {}
}
