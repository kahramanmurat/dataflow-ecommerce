-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: 04_stages.sql
-- Purpose: Create external S3 stages for raw CSV and processed Parquet files
-- Run as: SYSADMIN
-- Depends on: 01_databases.sql, 02_schemas.sql
--
-- IMPORTANT: Before running this script, replace the placeholder variables
-- below with your actual AWS values:
--   {{S3_BUCKET}}          – e.g. my-olist-data-lake
--   {{AWS_KEY_ID}}         – IAM access key ID
--   {{AWS_SECRET_KEY}}     – IAM secret access key
--   {{AWS_REGION}}         – e.g. us-east-1
-- Alternatively, use a Snowflake storage integration (recommended for
-- production) and replace the CREDENTIALS block with STORAGE_INTEGRATION.
-- =============================================================================

USE ROLE SYSADMIN;
USE DATABASE ECOMMERCE;
USE SCHEMA RAW;
USE WAREHOUSE ETL_WH;

-- --------------------------------------------------------
-- 1. External stage for raw CSV files
--    Points to the /raw/csv/ prefix in the S3 bucket where
--    the original Olist CSV files are uploaded by the
--    ingestion pipeline.
-- --------------------------------------------------------
CREATE OR REPLACE STAGE RAW_CSV_STAGE
    URL = 's3://{{S3_BUCKET}}/raw/csv/'
    CREDENTIALS = (
        AWS_KEY_ID     = '{{AWS_KEY_ID}}'
        AWS_SECRET_KEY = '{{AWS_SECRET_KEY}}'
    )
    DIRECTORY = (ENABLE = TRUE)
    COMMENT = 'External stage for raw Olist CSV files on S3';

-- --------------------------------------------------------
-- 2. External stage for processed Parquet files
--    Points to the /processed/parquet/ prefix where PySpark
--    writes cleaned Parquet output.
-- --------------------------------------------------------
CREATE OR REPLACE STAGE PROCESSED_PARQUET_STAGE
    URL = 's3://{{S3_BUCKET}}/processed/parquet/'
    CREDENTIALS = (
        AWS_KEY_ID     = '{{AWS_KEY_ID}}'
        AWS_SECRET_KEY = '{{AWS_SECRET_KEY}}'
    )
    DIRECTORY = (ENABLE = TRUE)
    COMMENT = 'External stage for processed Parquet files on S3';

-- --------------------------------------------------------
-- (Optional) Storage Integration approach – preferred for
-- production because credentials are managed centrally and
-- are not embedded in stage definitions.
--
-- Uncomment the block below and replace CREDENTIALS in the
-- stages above with:
--   STORAGE_INTEGRATION = S3_OLIST_INTEGRATION
-- --------------------------------------------------------
/*
USE ROLE ACCOUNTADMIN;

CREATE OR REPLACE STORAGE INTEGRATION S3_OLIST_INTEGRATION
    TYPE                  = EXTERNAL_STAGE
    STORAGE_PROVIDER      = 'S3'
    ENABLED               = TRUE
    STORAGE_AWS_ROLE_ARN  = 'arn:aws:iam::{{AWS_ACCOUNT_ID}}:role/{{SNOWFLAKE_S3_ROLE}}'
    STORAGE_ALLOWED_LOCATIONS = (
        's3://{{S3_BUCKET}}/raw/',
        's3://{{S3_BUCKET}}/processed/'
    )
    COMMENT = 'Storage integration for Olist S3 data lake';

-- After creation, run DESC INTEGRATION S3_OLIST_INTEGRATION; to retrieve
-- the STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID values.
-- Configure these in the AWS IAM role trust policy.

GRANT USAGE ON INTEGRATION S3_OLIST_INTEGRATION TO ROLE SYSADMIN;

USE ROLE SYSADMIN;
*/

-- --------------------------------------------------------
-- Grant stage usage to TRANSFORM_ROLE
-- --------------------------------------------------------
GRANT USAGE ON STAGE ECOMMERCE.RAW.RAW_CSV_STAGE            TO ROLE TRANSFORM_ROLE;
GRANT USAGE ON STAGE ECOMMERCE.RAW.PROCESSED_PARQUET_STAGE  TO ROLE TRANSFORM_ROLE;

-- --------------------------------------------------------
-- Verification – list files in stages (requires valid creds)
-- --------------------------------------------------------
-- LIST @RAW_CSV_STAGE;
-- LIST @PROCESSED_PARQUET_STAGE;
