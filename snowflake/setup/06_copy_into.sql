-- =============================================================================
-- Brazilian E-Commerce (Olist) Pipeline
-- Script: 06_copy_into.sql
-- Purpose: Create raw tables and load data from S3 via COPY INTO
-- Run as: SYSADMIN
-- Depends on: 01-05 setup scripts
--
-- The table schemas below mirror the Olist Brazilian E-Commerce dataset:
--   https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
--
-- Column types are intentionally generous (VARCHAR for IDs, FLOAT for
-- monetary values) to survive ingestion without errors. The dbt staging
-- layer casts them to stricter types.
-- =============================================================================

USE ROLE SYSADMIN;
USE DATABASE ECOMMERCE;
USE SCHEMA RAW;
USE WAREHOUSE ETL_WH;

-- =============================================================================
-- TABLE DEFINITIONS
-- =============================================================================

-- --------------------------------------------------------
-- 1. raw_orders
--    Source file: olist_orders_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_ORDERS (
    ORDER_ID                        VARCHAR(50)   NOT NULL,
    CUSTOMER_ID                     VARCHAR(50)   NOT NULL,
    ORDER_STATUS                    VARCHAR(20),
    ORDER_PURCHASE_TIMESTAMP        TIMESTAMP_NTZ,
    ORDER_APPROVED_AT               TIMESTAMP_NTZ,
    ORDER_DELIVERED_CARRIER_DATE    TIMESTAMP_NTZ,
    ORDER_DELIVERED_CUSTOMER_DATE   TIMESTAMP_NTZ,
    ORDER_ESTIMATED_DELIVERY_DATE   TIMESTAMP_NTZ,
    _LOADED_AT                      TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw orders from olist_orders_dataset.csv';

-- --------------------------------------------------------
-- 2. raw_order_items
--    Source file: olist_order_items_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_ORDER_ITEMS (
    ORDER_ID            VARCHAR(50)   NOT NULL,
    ORDER_ITEM_ID       INTEGER       NOT NULL,
    PRODUCT_ID          VARCHAR(50)   NOT NULL,
    SELLER_ID           VARCHAR(50)   NOT NULL,
    SHIPPING_LIMIT_DATE TIMESTAMP_NTZ,
    PRICE               FLOAT,
    FREIGHT_VALUE       FLOAT,
    _LOADED_AT          TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw order items from olist_order_items_dataset.csv';

-- --------------------------------------------------------
-- 3. raw_products
--    Source file: olist_products_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_PRODUCTS (
    PRODUCT_ID                  VARCHAR(50)  NOT NULL,
    PRODUCT_CATEGORY_NAME       VARCHAR(100),
    PRODUCT_NAME_LENGTH         INTEGER,
    PRODUCT_DESCRIPTION_LENGTH  INTEGER,
    PRODUCT_PHOTOS_QTY          INTEGER,
    PRODUCT_WEIGHT_G            FLOAT,
    PRODUCT_LENGTH_CM           FLOAT,
    PRODUCT_HEIGHT_CM           FLOAT,
    PRODUCT_WIDTH_CM            FLOAT,
    _LOADED_AT                  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw products from olist_products_dataset.csv';

-- --------------------------------------------------------
-- 4. raw_customers
--    Source file: olist_customers_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_CUSTOMERS (
    CUSTOMER_ID               VARCHAR(50)  NOT NULL,
    CUSTOMER_UNIQUE_ID        VARCHAR(50)  NOT NULL,
    CUSTOMER_ZIP_CODE_PREFIX  VARCHAR(10),
    CUSTOMER_CITY             VARCHAR(100),
    CUSTOMER_STATE            VARCHAR(5),
    _LOADED_AT                TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw customers from olist_customers_dataset.csv';

-- --------------------------------------------------------
-- 5. raw_sellers
--    Source file: olist_sellers_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_SELLERS (
    SELLER_ID               VARCHAR(50)  NOT NULL,
    SELLER_ZIP_CODE_PREFIX  VARCHAR(10),
    SELLER_CITY             VARCHAR(100),
    SELLER_STATE            VARCHAR(5),
    _LOADED_AT              TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw sellers from olist_sellers_dataset.csv';

-- --------------------------------------------------------
-- 6. raw_payments
--    Source file: olist_order_payments_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_PAYMENTS (
    ORDER_ID              VARCHAR(50)  NOT NULL,
    PAYMENT_SEQUENTIAL    INTEGER      NOT NULL,
    PAYMENT_TYPE          VARCHAR(30),
    PAYMENT_INSTALLMENTS  INTEGER,
    PAYMENT_VALUE         FLOAT,
    _LOADED_AT            TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw payments from olist_order_payments_dataset.csv';

-- --------------------------------------------------------
-- 7. raw_reviews
--    Source file: olist_order_reviews_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_REVIEWS (
    REVIEW_ID               VARCHAR(50)   NOT NULL,
    ORDER_ID                VARCHAR(50)   NOT NULL,
    REVIEW_SCORE            INTEGER,
    REVIEW_COMMENT_TITLE    VARCHAR(500),
    REVIEW_COMMENT_MESSAGE  VARCHAR(5000),
    REVIEW_CREATION_DATE    TIMESTAMP_NTZ,
    REVIEW_ANSWER_TIMESTAMP TIMESTAMP_NTZ,
    _LOADED_AT              TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw reviews from olist_order_reviews_dataset.csv';

-- --------------------------------------------------------
-- 8. raw_geolocation
--    Source file: olist_geolocation_dataset.csv
-- --------------------------------------------------------
CREATE OR REPLACE TABLE RAW_GEOLOCATION (
    GEOLOCATION_ZIP_CODE_PREFIX VARCHAR(10),
    GEOLOCATION_LAT             FLOAT,
    GEOLOCATION_LNG             FLOAT,
    GEOLOCATION_CITY            VARCHAR(100),
    GEOLOCATION_STATE           VARCHAR(5),
    _LOADED_AT                  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Raw geolocation from olist_geolocation_dataset.csv';


-- =============================================================================
-- COPY INTO – Load data from S3 CSV stage
-- =============================================================================
-- Each COPY uses FORCE = FALSE (default) so re-running the script is safe;
-- Snowflake tracks loaded files and skips duplicates automatically.
-- ON_ERROR = 'CONTINUE' allows partial loads with error logging.
-- =============================================================================

-- 1. Orders
COPY INTO RAW_ORDERS (
    ORDER_ID, CUSTOMER_ID, ORDER_STATUS,
    ORDER_PURCHASE_TIMESTAMP, ORDER_APPROVED_AT,
    ORDER_DELIVERED_CARRIER_DATE, ORDER_DELIVERED_CUSTOMER_DATE,
    ORDER_ESTIMATED_DELIVERY_DATE
)
FROM @RAW_CSV_STAGE/olist_orders_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 2. Order Items
COPY INTO RAW_ORDER_ITEMS (
    ORDER_ID, ORDER_ITEM_ID, PRODUCT_ID, SELLER_ID,
    SHIPPING_LIMIT_DATE, PRICE, FREIGHT_VALUE
)
FROM @RAW_CSV_STAGE/olist_order_items_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 3. Products
COPY INTO RAW_PRODUCTS (
    PRODUCT_ID, PRODUCT_CATEGORY_NAME,
    PRODUCT_NAME_LENGTH, PRODUCT_DESCRIPTION_LENGTH, PRODUCT_PHOTOS_QTY,
    PRODUCT_WEIGHT_G, PRODUCT_LENGTH_CM, PRODUCT_HEIGHT_CM, PRODUCT_WIDTH_CM
)
FROM @RAW_CSV_STAGE/olist_products_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 4. Customers
COPY INTO RAW_CUSTOMERS (
    CUSTOMER_ID, CUSTOMER_UNIQUE_ID,
    CUSTOMER_ZIP_CODE_PREFIX, CUSTOMER_CITY, CUSTOMER_STATE
)
FROM @RAW_CSV_STAGE/olist_customers_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 5. Sellers
COPY INTO RAW_SELLERS (
    SELLER_ID, SELLER_ZIP_CODE_PREFIX, SELLER_CITY, SELLER_STATE
)
FROM @RAW_CSV_STAGE/olist_sellers_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 6. Payments
COPY INTO RAW_PAYMENTS (
    ORDER_ID, PAYMENT_SEQUENTIAL, PAYMENT_TYPE,
    PAYMENT_INSTALLMENTS, PAYMENT_VALUE
)
FROM @RAW_CSV_STAGE/olist_order_payments_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 7. Reviews
COPY INTO RAW_REVIEWS (
    REVIEW_ID, ORDER_ID, REVIEW_SCORE,
    REVIEW_COMMENT_TITLE, REVIEW_COMMENT_MESSAGE,
    REVIEW_CREATION_DATE, REVIEW_ANSWER_TIMESTAMP
)
FROM @RAW_CSV_STAGE/olist_order_reviews_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';

-- 8. Geolocation
COPY INTO RAW_GEOLOCATION (
    GEOLOCATION_ZIP_CODE_PREFIX, GEOLOCATION_LAT, GEOLOCATION_LNG,
    GEOLOCATION_CITY, GEOLOCATION_STATE
)
FROM @RAW_CSV_STAGE/olist_geolocation_dataset.csv
FILE_FORMAT = (FORMAT_NAME = 'CSV_FORMAT')
ON_ERROR    = 'CONTINUE';


-- =============================================================================
-- Post-load verification
-- =============================================================================
SELECT 'RAW_ORDERS'       AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM RAW_ORDERS
UNION ALL
SELECT 'RAW_ORDER_ITEMS',                COUNT(*)              FROM RAW_ORDER_ITEMS
UNION ALL
SELECT 'RAW_PRODUCTS',                   COUNT(*)              FROM RAW_PRODUCTS
UNION ALL
SELECT 'RAW_CUSTOMERS',                  COUNT(*)              FROM RAW_CUSTOMERS
UNION ALL
SELECT 'RAW_SELLERS',                    COUNT(*)              FROM RAW_SELLERS
UNION ALL
SELECT 'RAW_PAYMENTS',                   COUNT(*)              FROM RAW_PAYMENTS
UNION ALL
SELECT 'RAW_REVIEWS',                    COUNT(*)              FROM RAW_REVIEWS
UNION ALL
SELECT 'RAW_GEOLOCATION',               COUNT(*)              FROM RAW_GEOLOCATION
ORDER BY TABLE_NAME;
