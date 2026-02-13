data "aws_caller_identity" "current" {}

# IAM Role for Snowflake to access S3
resource "aws_iam_role" "snowflake_s3_access" {
  name = "${var.project_name}-${var.environment}-snowflake-s3-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = var.snowflake_aws_iam_user_arn
        }
        Action = "sts:AssumeRole"
        Condition = {
          StringEquals = {
            "sts:ExternalId" = var.snowflake_external_id
          }
        }
      }
    ]
  })

  tags = merge(var.tags, {
    Name = "${var.project_name}-${var.environment}-snowflake-s3-role"
  })
}

# IAM Policy for S3 access
resource "aws_iam_policy" "snowflake_s3_policy" {
  name        = "${var.project_name}-${var.environment}-snowflake-s3-policy"
  description = "Allow Snowflake to read from S3 data buckets"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
        ]
        Resource = [
          "${var.s3_bucket_arn}/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket",
          "s3:GetBucketLocation",
        ]
        Resource = [
          var.s3_bucket_arn
        ]
      }
    ]
  })

  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "snowflake_s3" {
  role       = aws_iam_role.snowflake_s3_access.name
  policy_arn = aws_iam_policy.snowflake_s3_policy.arn
}
