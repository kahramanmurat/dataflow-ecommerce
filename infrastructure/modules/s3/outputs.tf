# =============================================================================
# S3 Module Outputs
# =============================================================================

output "raw_bucket_name" {
  description = "Name of the raw data S3 bucket."
  value       = aws_s3_bucket.raw.id
}

output "raw_bucket_arn" {
  description = "ARN of the raw data S3 bucket."
  value       = aws_s3_bucket.raw.arn
}

output "raw_bucket_domain_name" {
  description = "Regional domain name of the raw data S3 bucket."
  value       = aws_s3_bucket.raw.bucket_regional_domain_name
}

output "processed_bucket_name" {
  description = "Name of the processed data S3 bucket."
  value       = aws_s3_bucket.processed.id
}

output "processed_bucket_arn" {
  description = "ARN of the processed data S3 bucket."
  value       = aws_s3_bucket.processed.arn
}

output "processed_bucket_domain_name" {
  description = "Regional domain name of the processed data S3 bucket."
  value       = aws_s3_bucket.processed.bucket_regional_domain_name
}
