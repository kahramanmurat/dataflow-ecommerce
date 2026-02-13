output "role_arn" {
  description = "ARN of the IAM role for Snowflake S3 access"
  value       = aws_iam_role.snowflake_s3_access.arn
}

output "role_name" {
  description = "Name of the IAM role"
  value       = aws_iam_role.snowflake_s3_access.name
}

output "policy_arn" {
  description = "ARN of the S3 access policy"
  value       = aws_iam_policy.snowflake_s3_policy.arn
}
