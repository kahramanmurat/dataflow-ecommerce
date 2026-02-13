-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: 05_file_formats.sql
-- Purpose: Create named file formats for CSV and Parquet ingestion
-- Run as: SYSADMIN
-- Depends on: 01_databases.sql, 02_schemas.sql
-- =============================================================================

USE ROLE SYSADMIN;
USE DATABASE ECOMMERCE;
USE SCHEMA RAW;

-- --------------------------------------------------------
-- 1. CSV file format
--    Matches the Olist Kaggle dataset conventions:
--    - Header row in every file (SKIP_HEADER = 1)
--    - Fields may be enclosed in double quotes
--    - Empty strings and the literal 'NA' treated as NULL
--    - Flexible column count to tolerate trailing delimiters
-- --------------------------------------------------------
CREATE OR REPLACE FILE FORMAT CSV_FORMAT
    TYPE                            = 'CSV'
    FIELD_DELIMITER                 = ','
    SKIP_HEADER                     = 1
    FIELD_OPTIONALLY_ENCLOSED_BY    = '"'
    TRIM_SPACE                      = TRUE
    NULL_IF                         = ('', 'NA', 'N/A', 'null', 'NULL', '\\N')
    EMPTY_FIELD_AS_NULL             = TRUE
    ERROR_ON_COLUMN_COUNT_MISMATCH  = FALSE
    ESCAPE_UNENCLOSED_FIELD         = NONE
    DATE_FORMAT                     = 'AUTO'
    TIMESTAMP_FORMAT                = 'AUTO'
    COMMENT                         = 'CSV format for Olist raw data files (header row, double-quote enclosed)';

-- --------------------------------------------------------
-- 2. Parquet file format
--    Used for processed/enriched data written by PySpark.
--    Snappy is the default Parquet compression codec.
-- --------------------------------------------------------
CREATE OR REPLACE FILE FORMAT PARQUET_FORMAT
    TYPE        = 'PARQUET'
    COMPRESSION = 'SNAPPY'
    COMMENT     = 'Parquet format with Snappy compression for processed data';

-- --------------------------------------------------------
-- Verification
-- --------------------------------------------------------
SHOW FILE FORMATS IN SCHEMA ECOMMERCE.RAW;
