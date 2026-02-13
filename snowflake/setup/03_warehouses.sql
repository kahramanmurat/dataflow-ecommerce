-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: 03_warehouses.sql
-- Purpose: Create virtual warehouses and resource monitors
-- Run as: SYSADMIN / ACCOUNTADMIN (resource monitors require ACCOUNTADMIN)
-- Depends on: 02_schemas.sql (roles must exist for warehouse grants)
-- =============================================================================

-- --------------------------------------------------------
-- 1. Resource monitors
--    Resource monitors cap credit consumption to prevent
--    runaway costs during development or unexpected workloads.
-- --------------------------------------------------------
USE ROLE ACCOUNTADMIN;

-- Monitor for the ETL warehouse – 10 credits/month cap
CREATE RESOURCE MONITOR IF NOT EXISTS ETL_MONITOR
    WITH
        CREDIT_QUOTA = 10
        FREQUENCY    = MONTHLY
        START_TIMESTAMP = IMMEDIATELY
    TRIGGERS
        ON 75 PERCENT DO NOTIFY
        ON 90 PERCENT DO NOTIFY
        ON 100 PERCENT DO SUSPEND;

-- Monitor for the Analytics warehouse – 20 credits/month cap
CREATE RESOURCE MONITOR IF NOT EXISTS ANALYTICS_MONITOR
    WITH
        CREDIT_QUOTA = 20
        FREQUENCY    = MONTHLY
        START_TIMESTAMP = IMMEDIATELY
    TRIGGERS
        ON 75 PERCENT DO NOTIFY
        ON 90 PERCENT DO NOTIFY
        ON 100 PERCENT DO SUSPEND;

-- --------------------------------------------------------
-- 2. Virtual warehouses
-- --------------------------------------------------------
USE ROLE SYSADMIN;

-- ETL_WH – used by Airflow / dbt for data loading and transformations.
-- XSMALL keeps costs low; auto_suspend=60s avoids idle billing.
CREATE WAREHOUSE IF NOT EXISTS ETL_WH
    WITH
        WAREHOUSE_SIZE      = 'XSMALL'
        AUTO_SUSPEND        = 60          -- seconds of inactivity before suspend
        AUTO_RESUME         = TRUE
        INITIALLY_SUSPENDED = TRUE
        MIN_CLUSTER_COUNT   = 1
        MAX_CLUSTER_COUNT   = 1
        SCALING_POLICY      = 'STANDARD'
        COMMENT             = 'ETL warehouse for data loading and dbt transformations';

-- ANALYTICS_WH – used by Streamlit dashboards and analyst ad-hoc queries.
-- Slightly longer auto_suspend (120s) to reduce cold-start during
-- interactive exploration sessions.
CREATE WAREHOUSE IF NOT EXISTS ANALYTICS_WH
    WITH
        WAREHOUSE_SIZE      = 'XSMALL'
        AUTO_SUSPEND        = 120         -- seconds
        AUTO_RESUME         = TRUE
        INITIALLY_SUSPENDED = TRUE
        MIN_CLUSTER_COUNT   = 1
        MAX_CLUSTER_COUNT   = 1
        SCALING_POLICY      = 'STANDARD'
        COMMENT             = 'Analytics warehouse for dashboards and ad-hoc queries';

-- --------------------------------------------------------
-- 3. Attach resource monitors to warehouses
-- --------------------------------------------------------
USE ROLE ACCOUNTADMIN;

ALTER WAREHOUSE ETL_WH       SET RESOURCE_MONITOR = ETL_MONITOR;
ALTER WAREHOUSE ANALYTICS_WH SET RESOURCE_MONITOR = ANALYTICS_MONITOR;

-- --------------------------------------------------------
-- 4. Warehouse grants
-- --------------------------------------------------------
USE ROLE SECURITYADMIN;

-- TRANSFORM_ROLE operates the ETL warehouse
GRANT USAGE ON WAREHOUSE ETL_WH TO ROLE TRANSFORM_ROLE;
GRANT OPERATE ON WAREHOUSE ETL_WH TO ROLE TRANSFORM_ROLE;

-- ANALYTICS_ROLE operates the Analytics warehouse
GRANT USAGE ON WAREHOUSE ANALYTICS_WH TO ROLE ANALYTICS_ROLE;
GRANT OPERATE ON WAREHOUSE ANALYTICS_WH TO ROLE ANALYTICS_ROLE;

-- Allow TRANSFORM_ROLE to also use ANALYTICS_WH (e.g. for validation queries)
GRANT USAGE ON WAREHOUSE ANALYTICS_WH TO ROLE TRANSFORM_ROLE;

-- --------------------------------------------------------
-- Verification
-- --------------------------------------------------------
USE ROLE SYSADMIN;
SHOW WAREHOUSES;
SHOW RESOURCE MONITORS;
