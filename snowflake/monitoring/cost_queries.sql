-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: cost_queries.sql
-- Purpose: Snowflake cost monitoring and credit-usage analysis
-- Run as: ACCOUNTADMIN (most ACCOUNT_USAGE views require it)
--
-- These queries use the SNOWFLAKE.ACCOUNT_USAGE schema which has up to
-- 45 minutes of latency. For real-time data, swap to
-- SNOWFLAKE.INFORMATION_SCHEMA where noted.
-- =============================================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE ANALYTICS_WH;


-- =============================================================================
-- 1. WAREHOUSE CREDIT USAGE BY WAREHOUSE (last 30 days)
--    Identifies which warehouses are consuming the most credits.
-- =============================================================================
SELECT
    WAREHOUSE_NAME,
    ROUND(SUM(CREDITS_USED), 2)                         AS TOTAL_CREDITS_USED,
    ROUND(SUM(CREDITS_USED_COMPUTE), 2)                 AS COMPUTE_CREDITS,
    ROUND(SUM(CREDITS_USED_CLOUD_SERVICES), 2)          AS CLOUD_SERVICES_CREDITS,
    COUNT(DISTINCT DATE_TRUNC('DAY', START_TIME))        AS ACTIVE_DAYS,
    ROUND(SUM(CREDITS_USED) /
          NULLIF(COUNT(DISTINCT DATE_TRUNC('DAY', START_TIME)), 0), 4)
                                                        AS AVG_CREDITS_PER_DAY
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE START_TIME >= DATEADD('DAY', -30, CURRENT_TIMESTAMP())
GROUP BY WAREHOUSE_NAME
ORDER BY TOTAL_CREDITS_USED DESC;


-- =============================================================================
-- 2. CREDIT USAGE OVER TIME (daily trend, last 30 days)
--    Useful for spotting spikes and tracking burn rate.
-- =============================================================================
SELECT
    DATE_TRUNC('DAY', START_TIME)::DATE                 AS USAGE_DATE,
    WAREHOUSE_NAME,
    ROUND(SUM(CREDITS_USED), 4)                         AS CREDITS_USED,
    ROUND(SUM(CREDITS_USED_COMPUTE), 4)                 AS COMPUTE_CREDITS,
    ROUND(SUM(CREDITS_USED_CLOUD_SERVICES), 4)          AS CLOUD_SERVICES_CREDITS
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE START_TIME >= DATEADD('DAY', -30, CURRENT_TIMESTAMP())
GROUP BY USAGE_DATE, WAREHOUSE_NAME
ORDER BY USAGE_DATE DESC, CREDITS_USED DESC;


-- =============================================================================
-- 3. QUERY COST BY USER (last 30 days)
--    Estimates per-user credit consumption by apportioning warehouse credits
--    based on total execution time.
-- =============================================================================
WITH warehouse_credits AS (
    SELECT
        WAREHOUSE_NAME,
        DATE_TRUNC('HOUR', START_TIME)                  AS HOUR_SLOT,
        SUM(CREDITS_USED)                               AS CREDITS
    FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
    WHERE START_TIME >= DATEADD('DAY', -30, CURRENT_TIMESTAMP())
    GROUP BY WAREHOUSE_NAME, HOUR_SLOT
),
user_execution AS (
    SELECT
        USER_NAME,
        WAREHOUSE_NAME,
        DATE_TRUNC('HOUR', START_TIME)                  AS HOUR_SLOT,
        SUM(TOTAL_ELAPSED_TIME) / 1000.0                AS TOTAL_ELAPSED_SEC,
        COUNT(*)                                        AS QUERY_COUNT
    FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
    WHERE START_TIME >= DATEADD('DAY', -30, CURRENT_TIMESTAMP())
      AND WAREHOUSE_NAME IS NOT NULL
    GROUP BY USER_NAME, WAREHOUSE_NAME, HOUR_SLOT
),
hour_totals AS (
    SELECT
        WAREHOUSE_NAME,
        HOUR_SLOT,
        SUM(TOTAL_ELAPSED_SEC)                          AS HOUR_TOTAL_SEC
    FROM user_execution
    GROUP BY WAREHOUSE_NAME, HOUR_SLOT
)
SELECT
    ue.USER_NAME,
    ue.WAREHOUSE_NAME,
    SUM(ue.QUERY_COUNT)                                 AS TOTAL_QUERIES,
    ROUND(SUM(ue.TOTAL_ELAPSED_SEC), 1)                 AS TOTAL_ELAPSED_SEC,
    ROUND(SUM(
        CASE WHEN ht.HOUR_TOTAL_SEC > 0
             THEN wc.CREDITS * (ue.TOTAL_ELAPSED_SEC / ht.HOUR_TOTAL_SEC)
             ELSE 0
        END
    ), 6)                                               AS ESTIMATED_CREDITS
FROM user_execution ue
JOIN warehouse_credits wc
    ON ue.WAREHOUSE_NAME = wc.WAREHOUSE_NAME
   AND ue.HOUR_SLOT      = wc.HOUR_SLOT
JOIN hour_totals ht
    ON ue.WAREHOUSE_NAME = ht.WAREHOUSE_NAME
   AND ue.HOUR_SLOT      = ht.HOUR_SLOT
GROUP BY ue.USER_NAME, ue.WAREHOUSE_NAME
ORDER BY ESTIMATED_CREDITS DESC;


-- =============================================================================
-- 4. STORAGE COSTS
--    Shows current database-level storage consumption.
-- =============================================================================
SELECT
    DATABASE_NAME,
    ROUND(AVERAGE_DATABASE_BYTES       / POWER(1024, 3), 4)  AS AVG_STORAGE_GB,
    ROUND(AVERAGE_FAILSAFE_BYTES       / POWER(1024, 3), 4)  AS AVG_FAILSAFE_GB,
    ROUND((AVERAGE_DATABASE_BYTES + AVERAGE_FAILSAFE_BYTES)
          / POWER(1024, 3), 4)                                AS TOTAL_GB,
    -- Approximate monthly cost at $23/TB (standard on-demand)
    ROUND((AVERAGE_DATABASE_BYTES + AVERAGE_FAILSAFE_BYTES)
          / POWER(1024, 4) * 23, 2)                           AS EST_MONTHLY_COST_USD
FROM SNOWFLAKE.ACCOUNT_USAGE.DATABASE_STORAGE_USAGE_HISTORY
WHERE USAGE_DATE = (
    SELECT MAX(USAGE_DATE)
    FROM SNOWFLAKE.ACCOUNT_USAGE.DATABASE_STORAGE_USAGE_HISTORY
)
ORDER BY TOTAL_GB DESC;


-- =============================================================================
-- 5. MOST EXPENSIVE QUERIES (last 7 days)
--    Ranks individual queries by execution time as a proxy for cost.
--    Includes compilation time, bytes scanned, and rows produced.
-- =============================================================================
SELECT
    QUERY_ID,
    USER_NAME,
    WAREHOUSE_NAME,
    DATABASE_NAME,
    SCHEMA_NAME,
    QUERY_TYPE,
    EXECUTION_STATUS,
    ROUND(TOTAL_ELAPSED_TIME         / 1000.0, 2)       AS ELAPSED_SEC,
    ROUND(COMPILATION_TIME           / 1000.0, 2)       AS COMPILE_SEC,
    ROUND(EXECUTION_TIME             / 1000.0, 2)       AS EXEC_SEC,
    ROUND(QUEUED_OVERLOAD_TIME       / 1000.0, 2)       AS QUEUED_SEC,
    ROUND(BYTES_SCANNED              / POWER(1024, 2), 2) AS MB_SCANNED,
    ROWS_PRODUCED,
    PARTITIONS_SCANNED,
    PARTITIONS_TOTAL,
    ROUND(
        CASE WHEN PARTITIONS_TOTAL > 0
             THEN PARTITIONS_SCANNED::FLOAT / PARTITIONS_TOTAL * 100
             ELSE 0
        END, 1
    )                                                    AS PARTITION_SCAN_PCT,
    LEFT(QUERY_TEXT, 200)                                AS QUERY_PREVIEW,
    START_TIME
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
  AND WAREHOUSE_NAME IS NOT NULL
  AND EXECUTION_STATUS = 'SUCCESS'
ORDER BY TOTAL_ELAPSED_TIME DESC
LIMIT 50;


-- =============================================================================
-- 6. RESOURCE MONITOR STATUS
--    Quick check on current credit consumption vs. quota.
-- =============================================================================
SHOW RESOURCE MONITORS;
