-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: query_profiling.sql
-- Purpose: Query performance profiling, queue analysis, and table diagnostics
-- Run as: ACCOUNTADMIN (for ACCOUNT_USAGE views) or SYSADMIN with grants
--
-- These queries help identify performance bottlenecks, inefficient scans,
-- and candidates for clustering keys or warehouse resizing.
-- =============================================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE ANALYTICS_WH;


-- =============================================================================
-- 1. SLOW RUNNING QUERIES (last 7 days)
--    Queries that exceeded 30 seconds of execution time.
--    Sorted by total elapsed time descending.
-- =============================================================================
SELECT
    QUERY_ID,
    USER_NAME,
    WAREHOUSE_NAME,
    DATABASE_NAME,
    SCHEMA_NAME,
    QUERY_TYPE,
    ROUND(TOTAL_ELAPSED_TIME         / 1000.0, 2)       AS ELAPSED_SEC,
    ROUND(COMPILATION_TIME           / 1000.0, 2)       AS COMPILE_SEC,
    ROUND(EXECUTION_TIME             / 1000.0, 2)       AS EXEC_SEC,
    ROUND(QUEUED_OVERLOAD_TIME       / 1000.0, 2)       AS QUEUED_SEC,
    ROUND(QUEUED_PROVISIONING_TIME   / 1000.0, 2)       AS PROVISIONING_SEC,
    ROUND(BYTES_SCANNED              / POWER(1024, 2), 2) AS MB_SCANNED,
    ROUND(BYTES_WRITTEN              / POWER(1024, 2), 2) AS MB_WRITTEN,
    ROWS_PRODUCED,
    PARTITIONS_SCANNED,
    PARTITIONS_TOTAL,
    LEFT(QUERY_TEXT, 300)                                AS QUERY_PREVIEW,
    START_TIME,
    END_TIME
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
  AND TOTAL_ELAPSED_TIME > 30000   -- > 30 seconds
  AND EXECUTION_STATUS = 'SUCCESS'
  AND QUERY_TYPE NOT IN ('DESCRIBE', 'SHOW')
ORDER BY TOTAL_ELAPSED_TIME DESC
LIMIT 100;


-- =============================================================================
-- 2. QUEUE WAIT TIMES (last 7 days)
--    Identifies periods when queries had to wait because all warehouse
--    clusters were busy (overload queuing) or the warehouse was resuming
--    (provisioning queuing).
-- =============================================================================
SELECT
    WAREHOUSE_NAME,
    DATE_TRUNC('HOUR', START_TIME)                      AS HOUR_SLOT,
    COUNT(*)                                            AS TOTAL_QUERIES,
    SUM(CASE WHEN QUEUED_OVERLOAD_TIME > 0 THEN 1 ELSE 0 END)
                                                        AS QUEUED_QUERIES,
    ROUND(
        SUM(CASE WHEN QUEUED_OVERLOAD_TIME > 0 THEN 1 ELSE 0 END)::FLOAT
        / NULLIF(COUNT(*), 0) * 100, 1
    )                                                   AS QUEUED_PCT,
    ROUND(AVG(QUEUED_OVERLOAD_TIME)     / 1000.0, 2)    AS AVG_QUEUE_SEC,
    ROUND(MAX(QUEUED_OVERLOAD_TIME)     / 1000.0, 2)    AS MAX_QUEUE_SEC,
    ROUND(AVG(QUEUED_PROVISIONING_TIME) / 1000.0, 2)    AS AVG_PROVISION_SEC,
    ROUND(MAX(QUEUED_PROVISIONING_TIME) / 1000.0, 2)    AS MAX_PROVISION_SEC
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
  AND WAREHOUSE_NAME IS NOT NULL
GROUP BY WAREHOUSE_NAME, HOUR_SLOT
HAVING SUM(QUEUED_OVERLOAD_TIME) > 0
    OR SUM(QUEUED_PROVISIONING_TIME) > 0
ORDER BY HOUR_SLOT DESC, QUEUED_QUERIES DESC;


-- =============================================================================
-- 3. QUERIES SPILLING TO LOCAL / REMOTE DISK (last 7 days)
--    Spilling indicates the warehouse is undersized for the workload or
--    the query can be optimized (e.g., reduce join fanout, add filters).
--    Spilling to remote storage is especially expensive.
-- =============================================================================
SELECT
    QUERY_ID,
    USER_NAME,
    WAREHOUSE_NAME,
    WAREHOUSE_SIZE,
    ROUND(TOTAL_ELAPSED_TIME         / 1000.0, 2)       AS ELAPSED_SEC,
    ROUND(BYTES_SPILLED_TO_LOCAL_STORAGE  / POWER(1024, 2), 2)
                                                        AS MB_SPILLED_LOCAL,
    ROUND(BYTES_SPILLED_TO_REMOTE_STORAGE / POWER(1024, 2), 2)
                                                        AS MB_SPILLED_REMOTE,
    ROUND(BYTES_SCANNED              / POWER(1024, 2), 2) AS MB_SCANNED,
    ROWS_PRODUCED,
    PARTITIONS_SCANNED,
    PARTITIONS_TOTAL,
    LEFT(QUERY_TEXT, 300)                                AS QUERY_PREVIEW,
    START_TIME
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
  AND (BYTES_SPILLED_TO_LOCAL_STORAGE  > 0
    OR BYTES_SPILLED_TO_REMOTE_STORAGE > 0)
  AND EXECUTION_STATUS = 'SUCCESS'
ORDER BY (BYTES_SPILLED_TO_LOCAL_STORAGE + BYTES_SPILLED_TO_REMOTE_STORAGE) DESC
LIMIT 50;


-- =============================================================================
-- 4. TABLE SCAN STATISTICS (last 7 days)
--    Identifies tables with frequent full or near-full scans. Candidates
--    for clustering keys or query rewrites.
-- =============================================================================
WITH scan_stats AS (
    SELECT
        DATABASE_NAME,
        SCHEMA_NAME,
        -- Extract table name from the first FROM/JOIN clause (heuristic)
        QUERY_ID,
        PARTITIONS_SCANNED,
        PARTITIONS_TOTAL,
        ROUND(
            CASE WHEN PARTITIONS_TOTAL > 0
                 THEN PARTITIONS_SCANNED::FLOAT / PARTITIONS_TOTAL * 100
                 ELSE 0
            END, 1
        )                                                AS SCAN_PCT,
        ROUND(BYTES_SCANNED / POWER(1024, 2), 2)        AS MB_SCANNED,
        ROUND(TOTAL_ELAPSED_TIME / 1000.0, 2)            AS ELAPSED_SEC,
        LEFT(QUERY_TEXT, 200)                            AS QUERY_PREVIEW,
        START_TIME
    FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
    WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
      AND PARTITIONS_TOTAL > 0
      AND EXECUTION_STATUS = 'SUCCESS'
      AND QUERY_TYPE = 'SELECT'
)
SELECT *
FROM scan_stats
WHERE SCAN_PCT >= 80            -- 80%+ of partitions scanned
  AND PARTITIONS_TOTAL >= 10    -- ignore tiny tables
ORDER BY MB_SCANNED DESC
LIMIT 50;


-- =============================================================================
-- 5. CLUSTERING DEPTH ANALYSIS
--    Shows the clustering health of tables in the ECOMMERCE database.
--    High average/total depth means data is poorly clustered on the
--    designated clustering key and may benefit from RECLUSTER.
--
--    Note: Only tables with a defined clustering key will appear.
-- =============================================================================
SELECT
    TABLE_CATALOG           AS DATABASE_NAME,
    TABLE_SCHEMA            AS SCHEMA_NAME,
    TABLE_NAME,
    CLUSTERING_KEY,
    ROUND(AVERAGE_OVERLAPS, 2)     AS AVG_OVERLAP,
    ROUND(AVERAGE_DEPTH, 2)        AS AVG_DEPTH,
    TOTAL_CONSTANT_PARTITION_COUNT AS CONST_PARTITIONS,
    TOTAL_PARTITION_COUNT          AS TOTAL_PARTITIONS,
    ROUND(
        CASE WHEN TOTAL_PARTITION_COUNT > 0
             THEN TOTAL_CONSTANT_PARTITION_COUNT::FLOAT / TOTAL_PARTITION_COUNT * 100
             ELSE 0
        END, 1
    )                              AS CONST_PARTITION_PCT
FROM SNOWFLAKE.ACCOUNT_USAGE.AUTOMATIC_CLUSTERING_HISTORY
WHERE TABLE_CATALOG = 'ECOMMERCE'
  AND START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
ORDER BY AVG_DEPTH DESC;

-- Alternative: per-table clustering info via SYSTEM$CLUSTERING_INFORMATION
-- (run for specific tables of interest)
-- SELECT SYSTEM$CLUSTERING_INFORMATION('ECOMMERCE.MARTS.FCT_ORDERS');
-- SELECT SYSTEM$CLUSTERING_INFORMATION('ECOMMERCE.RAW.RAW_ORDERS', '(ORDER_PURCHASE_TIMESTAMP)');


-- =============================================================================
-- 6. WAREHOUSE UTILIZATION SUMMARY (last 7 days)
--    Ratio of active vs. idle time helps right-size auto_suspend settings.
-- =============================================================================
SELECT
    WAREHOUSE_NAME,
    COUNT(*)                                            AS METERING_INTERVALS,
    ROUND(SUM(CREDITS_USED), 4)                         AS TOTAL_CREDITS,
    ROUND(AVG(CREDITS_USED), 6)                         AS AVG_CREDITS_PER_INTERVAL,
    MIN(START_TIME)                                     AS FIRST_ACTIVE,
    MAX(END_TIME)                                       AS LAST_ACTIVE,
    ROUND(
        DATEDIFF('MINUTE', MIN(START_TIME), MAX(END_TIME))
        / 60.0, 1
    )                                                   AS SPAN_HOURS,
    ROUND(COUNT(*) / NULLIF(
        DATEDIFF('MINUTE', MIN(START_TIME), MAX(END_TIME)) / 60.0, 0
    ), 1)                                               AS INTERVALS_PER_HOUR
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
GROUP BY WAREHOUSE_NAME
ORDER BY TOTAL_CREDITS DESC;


-- =============================================================================
-- 7. QUERY EXECUTION BREAKDOWN BY TYPE (last 7 days)
--    Helps understand the workload mix (SELECT vs. INSERT vs. COPY, etc.)
-- =============================================================================
SELECT
    WAREHOUSE_NAME,
    QUERY_TYPE,
    COUNT(*)                                            AS QUERY_COUNT,
    ROUND(AVG(TOTAL_ELAPSED_TIME)    / 1000.0, 2)      AS AVG_ELAPSED_SEC,
    ROUND(MEDIAN(TOTAL_ELAPSED_TIME) / 1000.0, 2)      AS MEDIAN_ELAPSED_SEC,
    ROUND(MAX(TOTAL_ELAPSED_TIME)    / 1000.0, 2)      AS MAX_ELAPSED_SEC,
    ROUND(SUM(BYTES_SCANNED)         / POWER(1024, 3), 4) AS TOTAL_GB_SCANNED
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE START_TIME >= DATEADD('DAY', -7, CURRENT_TIMESTAMP())
  AND WAREHOUSE_NAME IS NOT NULL
  AND EXECUTION_STATUS = 'SUCCESS'
GROUP BY WAREHOUSE_NAME, QUERY_TYPE
ORDER BY WAREHOUSE_NAME, QUERY_COUNT DESC;
