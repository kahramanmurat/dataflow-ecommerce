"""
PySpark StructType schemas for all eight Olist Brazilian E-Commerce datasets.

Each schema mirrors the original CSV column names and assigns appropriate
PySpark data types.  Timestamp columns are declared as StringType here so
that raw CSV values are ingested without parse errors; downstream
transformations (see transformations.cast_timestamp_columns) handle the
actual casting to TimestampType.

Reference
---------
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
"""

from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

# ──────────────────────────────────────────────────────────────────────────────
# Orders
# ──────────────────────────────────────────────────────────────────────────────
ORDERS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("customer_id", StringType(), nullable=False),
        StructField("order_status", StringType(), nullable=True),
        StructField("order_purchase_timestamp", StringType(), nullable=True),
        StructField("order_approved_at", StringType(), nullable=True),
        StructField("order_delivered_carrier_date", StringType(), nullable=True),
        StructField("order_delivered_customer_date", StringType(), nullable=True),
        StructField("order_estimated_delivery_date", StringType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Order Items
# ──────────────────────────────────────────────────────────────────────────────
ORDER_ITEMS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("order_item_id", IntegerType(), nullable=False),
        StructField("product_id", StringType(), nullable=False),
        StructField("seller_id", StringType(), nullable=False),
        StructField("shipping_limit_date", StringType(), nullable=True),
        StructField("price", DoubleType(), nullable=True),
        StructField("freight_value", DoubleType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Products
# ──────────────────────────────────────────────────────────────────────────────
PRODUCTS_SCHEMA = StructType(
    [
        StructField("product_id", StringType(), nullable=False),
        StructField("product_category_name", StringType(), nullable=True),
        StructField("product_name_lenght", IntegerType(), nullable=True),
        StructField("product_description_lenght", IntegerType(), nullable=True),
        StructField("product_photos_qty", IntegerType(), nullable=True),
        StructField("product_weight_g", IntegerType(), nullable=True),
        StructField("product_length_cm", IntegerType(), nullable=True),
        StructField("product_height_cm", IntegerType(), nullable=True),
        StructField("product_width_cm", IntegerType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Customers
# ──────────────────────────────────────────────────────────────────────────────
CUSTOMERS_SCHEMA = StructType(
    [
        StructField("customer_id", StringType(), nullable=False),
        StructField("customer_unique_id", StringType(), nullable=False),
        StructField("customer_zip_code_prefix", StringType(), nullable=True),
        StructField("customer_city", StringType(), nullable=True),
        StructField("customer_state", StringType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Sellers
# ──────────────────────────────────────────────────────────────────────────────
SELLERS_SCHEMA = StructType(
    [
        StructField("seller_id", StringType(), nullable=False),
        StructField("seller_zip_code_prefix", StringType(), nullable=True),
        StructField("seller_city", StringType(), nullable=True),
        StructField("seller_state", StringType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Order Payments
# ──────────────────────────────────────────────────────────────────────────────
ORDER_PAYMENTS_SCHEMA = StructType(
    [
        StructField("order_id", StringType(), nullable=False),
        StructField("payment_sequential", IntegerType(), nullable=True),
        StructField("payment_type", StringType(), nullable=True),
        StructField("payment_installments", IntegerType(), nullable=True),
        StructField("payment_value", DoubleType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Order Reviews
# ──────────────────────────────────────────────────────────────────────────────
ORDER_REVIEWS_SCHEMA = StructType(
    [
        StructField("review_id", StringType(), nullable=False),
        StructField("order_id", StringType(), nullable=False),
        StructField("review_score", IntegerType(), nullable=True),
        StructField("review_comment_title", StringType(), nullable=True),
        StructField("review_comment_message", StringType(), nullable=True),
        StructField("review_creation_date", StringType(), nullable=True),
        StructField("review_answer_timestamp", StringType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Geolocation
# ──────────────────────────────────────────────────────────────────────────────
GEOLOCATION_SCHEMA = StructType(
    [
        StructField("geolocation_zip_code_prefix", StringType(), nullable=False),
        StructField("geolocation_lat", DoubleType(), nullable=True),
        StructField("geolocation_lng", DoubleType(), nullable=True),
        StructField("geolocation_city", StringType(), nullable=True),
        StructField("geolocation_state", StringType(), nullable=True),
    ]
)

# ──────────────────────────────────────────────────────────────────────────────
# Convenience mapping  table_name -> (schema, csv_filename)
# ──────────────────────────────────────────────────────────────────────────────
DATASET_REGISTRY: dict[str, dict] = {
    "orders": {
        "schema": ORDERS_SCHEMA,
        "filename": "olist_orders_dataset.csv",
        "timestamp_columns": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "required_columns": ["order_id", "customer_id"],
    },
    "order_items": {
        "schema": ORDER_ITEMS_SCHEMA,
        "filename": "olist_order_items_dataset.csv",
        "timestamp_columns": ["shipping_limit_date"],
        "required_columns": ["order_id", "product_id", "seller_id"],
    },
    "products": {
        "schema": PRODUCTS_SCHEMA,
        "filename": "olist_products_dataset.csv",
        "timestamp_columns": [],
        "required_columns": ["product_id"],
    },
    "customers": {
        "schema": CUSTOMERS_SCHEMA,
        "filename": "olist_customers_dataset.csv",
        "timestamp_columns": [],
        "required_columns": ["customer_id", "customer_unique_id"],
    },
    "sellers": {
        "schema": SELLERS_SCHEMA,
        "filename": "olist_sellers_dataset.csv",
        "timestamp_columns": [],
        "required_columns": ["seller_id"],
    },
    "order_payments": {
        "schema": ORDER_PAYMENTS_SCHEMA,
        "filename": "olist_order_payments_dataset.csv",
        "timestamp_columns": [],
        "required_columns": ["order_id"],
    },
    "order_reviews": {
        "schema": ORDER_REVIEWS_SCHEMA,
        "filename": "olist_order_reviews_dataset.csv",
        "timestamp_columns": ["review_creation_date", "review_answer_timestamp"],
        "required_columns": ["review_id", "order_id"],
    },
    "geolocation": {
        "schema": GEOLOCATION_SCHEMA,
        "filename": "olist_geolocation_dataset.csv",
        "timestamp_columns": [],
        "required_columns": ["geolocation_zip_code_prefix"],
    },
}
