# =============================================================================
# S3 Module - Data Lake Storage for Olist E-Commerce Pipeline
# =============================================================================
# Creates two S3 buckets (raw and processed) with:
#   - Versioning enabled
#   - Server-side encryption (SSE-S3)
#   - Public access blocked
#   - Lifecycle rules (Standard -> IA -> Glacier)
#   - Bucket policies restricted to the Snowflake IAM role
#   - Folder structure prefixes for data organization
# =============================================================================

locals {
  raw_bucket_name       = "${var.s3_bucket_name}-raw-${var.environment}"
  processed_bucket_name = "${var.s3_bucket_name}-processed-${var.environment}"
}

# ---------------------------------------------------------------------------
# Raw Data Bucket
# ---------------------------------------------------------------------------

resource "aws_s3_bucket" "raw" {
  bucket = local.raw_bucket_name

  tags = merge(var.tags, {
    Name    = local.raw_bucket_name
    Purpose = "raw-data-ingestion"
  })
}

resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "raw" {
  bucket = aws_s3_bucket.raw.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id

  rule {
    id     = "transition-to-infrequent-access"
    status = "Enabled"

    filter {
      prefix = ""
    }

    transition {
      days          = 90
      storage_class = "STANDARD_IA"
    }

    transition {
      days          = 365
      storage_class = "GLACIER"
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

resource "aws_s3_bucket_policy" "raw" {
  bucket = aws_s3_bucket.raw.id

  # Ensure public access block is applied before the policy
  depends_on = [aws_s3_bucket_public_access_block.raw]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowSnowflakeRoleAccess"
        Effect    = "Allow"
        Principal = {
          AWS = var.iam_role_arn
        }
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:ListBucket"
        ]
        Resource = [
          aws_s3_bucket.raw.arn,
          "${aws_s3_bucket.raw.arn}/*"
        ]
      }
    ]
  })
}

# Raw bucket folder structure prefixes
resource "aws_s3_object" "raw_folders" {
  for_each = toset(["raw/", "processed/", "archive/"])

  bucket  = aws_s3_bucket.raw.id
  key     = each.value
  content = ""

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Processed Data Bucket
# ---------------------------------------------------------------------------

resource "aws_s3_bucket" "processed" {
  bucket = local.processed_bucket_name

  tags = merge(var.tags, {
    Name    = local.processed_bucket_name
    Purpose = "processed-transformed-data"
  })
}

resource "aws_s3_bucket_versioning" "processed" {
  bucket = aws_s3_bucket.processed.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "processed" {
  bucket = aws_s3_bucket.processed.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "processed" {
  bucket = aws_s3_bucket.processed.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "processed" {
  bucket = aws_s3_bucket.processed.id

  rule {
    id     = "transition-to-infrequent-access"
    status = "Enabled"

    filter {
      prefix = ""
    }

    transition {
      days          = 90
      storage_class = "STANDARD_IA"
    }

    transition {
      days          = 365
      storage_class = "GLACIER"
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

resource "aws_s3_bucket_policy" "processed" {
  bucket = aws_s3_bucket.processed.id

  depends_on = [aws_s3_bucket_public_access_block.processed]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowSnowflakeRoleAccess"
        Effect    = "Allow"
        Principal = {
          AWS = var.iam_role_arn
        }
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:ListBucket"
        ]
        Resource = [
          aws_s3_bucket.processed.arn,
          "${aws_s3_bucket.processed.arn}/*"
        ]
      }
    ]
  })
}

# Processed bucket folder structure prefixes
resource "aws_s3_object" "processed_folders" {
  for_each = toset(["raw/", "processed/", "archive/"])

  bucket  = aws_s3_bucket.processed.id
  key     = each.value
  content = ""

  tags = var.tags
}
