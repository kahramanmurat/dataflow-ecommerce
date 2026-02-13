# =============================================================================
# Root Module - Brazilian E-Commerce (Olist) Data Pipeline Infrastructure
# =============================================================================
# This Terraform configuration provisions all cloud infrastructure required
# for the Olist e-commerce data pipeline, including S3 storage, Snowflake
# data warehouse resources, and IAM roles for secure cross-service access.
#
# Usage:
#   terraform init
#   terraform plan -var-file=environments/dev.tfvars
#   terraform apply -var-file=environments/dev.tfvars
# =============================================================================

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    snowflake = {
      source  = "Snowflake-Labs/snowflake"
      version = "~> 0.89"
    }
  }

  # ---------------------------------------------------------------------------
  # Remote Backend Configuration (S3)
  # ---------------------------------------------------------------------------
  # Uncomment the block below to store Terraform state remotely in S3.
  # Before enabling, create the S3 bucket and DynamoDB table manually:
  #
  #   aws s3api create-bucket --bucket <your-state-bucket> --region us-east-1
  #   aws dynamodb create-table \
  #     --table-name terraform-state-lock \
  #     --attribute-definitions AttributeName=LockID,AttributeType=S \
  #     --key-schema AttributeName=LockID,KeyType=HASH \
  #     --billing-mode PAY_PER_REQUEST
  #
  # Then uncomment and fill in your values:
  #
  # backend "s3" {
  #   bucket         = "dataflow-pro-terraform-state"
  #   key            = "ecommerce-pipeline/terraform.tfstate"
  #   region         = "us-east-1"
  #   encrypt        = true
  #   dynamodb_table = "terraform-state-lock"
  # }
}

# ---------------------------------------------------------------------------
# Provider Configuration
# ---------------------------------------------------------------------------

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}

provider "snowflake" {
  account  = var.snowflake_account
  user     = var.snowflake_user
  password = var.snowflake_password
}

# ---------------------------------------------------------------------------
# Local Values
# ---------------------------------------------------------------------------

locals {
  name_prefix = "${var.project_name}-${var.environment}"

  common_tags = merge(
    {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
      Pipeline    = "olist-ecommerce"
    },
    var.tags
  )
}

# ---------------------------------------------------------------------------
# Module: S3 - Data Lake Storage
# ---------------------------------------------------------------------------

module "s3" {
  source = "./modules/s3"

  project_name   = var.project_name
  environment    = var.environment
  s3_bucket_name = var.s3_bucket_name
  iam_role_arn   = module.iam.role_arn
  tags           = local.common_tags
}

# ---------------------------------------------------------------------------
# Module: IAM - Cross-Service Access Roles
# ---------------------------------------------------------------------------

module "iam" {
  source = "./modules/iam"

  project_name          = var.project_name
  environment           = var.environment
  raw_bucket_arn        = module.s3.raw_bucket_arn
  processed_bucket_arn  = module.s3.processed_bucket_arn
  snowflake_external_id = var.snowflake_account
  tags                  = local.common_tags
}

# ---------------------------------------------------------------------------
# Module: Snowflake - Data Warehouse Resources
# ---------------------------------------------------------------------------

module "snowflake" {
  source = "./modules/snowflake"

  project_name       = var.project_name
  environment        = var.environment
  snowflake_account  = var.snowflake_account
  raw_bucket_name    = module.s3.raw_bucket_name
  raw_bucket_arn     = module.s3.raw_bucket_arn
  iam_role_arn       = module.iam.role_arn
  tags               = local.common_tags
}
