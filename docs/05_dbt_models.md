# dbt Transformation Layer

## Overview

The dbt project transforms raw Snowflake data into an analytics-ready star schema using a three-layer medallion architecture: staging (views), intermediate (ephemeral CTEs), and marts (tables).

**Directory:** `dbt_project/`

```
dbt_project/
|-- dbt_project.yml
|-- packages.yml
|-- profiles.yml
|-- models/
|   |-- staging/       # 8 views + source/model YAML
|   |-- intermediate/  # 3 ephemeral models + model YAML
|   `-- marts/         # 6 tables + model YAML
|-- macros/
|   |-- cents_to_dollars.sql
|   `-- generate_schema_name.sql
|-- tests/
|   |-- assert_positive_revenue.sql
|   `-- assert_valid_order_status.sql
`-- snapshots/
    `-- snap_orders.sql
```

---

## Configuration

### `dbt_project.yml`

| Setting | Value |
|---------|-------|
| Project name | `ecommerce_analytics` |
| Version | `1.0.0` |
| Profile | `ecommerce` |
| Staging materialization | `view` |
| Intermediate materialization | `ephemeral` |
| Marts materialization | `table` |
| Dev threads | 4 |
| Prod threads | 8 |

### `packages.yml`

| Package | Version | Purpose |
|---------|---------|---------|
| `dbt_utils` | 1.1.1 | Utility functions including `date_spine` for date dimension generation |
| `dbt_expectations` | 0.10.3 | Advanced data quality expectations |

### `profiles.yml`

Three connection targets:

| Target | Schema | Threads | Use Case |
|--------|--------|---------|----------|
| `dev` | `DEV` | 4 | Local development |
| `prod` | `PROD` | 8 | Production deployment |
| `ci` | `CI_PR_<number>` | 4 | GitHub Actions CI (isolated per PR) |

All credentials are loaded from environment variables (`SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, etc.).

---

## Staging Layer (8 Views)

**Materialized as:** Views in `STAGING` schema

One-to-one mapping with raw source tables. Each model cleans, renames, and type-casts raw data.

### Source Configuration (`_staging__sources.yml`)

Defines 8 source tables in `ECOMMERCE.RAW` with freshness monitoring:
- **Warn after:** 24 hours
- **Error after:** 48 hours

### Model Details

#### `stg_orders`
- Renames timestamps: `order_purchase_timestamp` -> `purchased_at`, `order_delivered_customer_date` -> `delivered_customer_at`, etc.
- Casts all timestamps to `timestamp_ntz`
- Filters to only valid statuses: `created`, `approved`, `invoiced`, `processing`, `shipped`, `delivered`, `unavailable`, `canceled`
- **Tests:** unique/not-null on `order_id`, foreign key to customers, accepted values for status

#### `stg_order_items`
- Casts `order_item_id` to integer, `price` and `freight_value` to `numeric(16,2)`
- Standardizes `shipping_limit_date` timestamp
- **Tests:** foreign keys to orders, products, sellers

#### `stg_products`
- Fixes column typo: `product_name_lenght` -> `product_name_length`
- Casts integer fields with `COALESCE` to 0 for nulls (name_length, description_length, photos_qty)
- Casts numeric fields with `COALESCE` to 0 (weight_g, length_cm, height_cm, width_cm)
- **Tests:** unique/not-null on `product_id`

#### `stg_customers`
- Renames zip code fields
- Applies `UPPER(TRIM(...))` on city and state for consistency
- Maintains `customer_unique_id` for cross-order customer identification
- **Tests:** unique/not-null on `customer_id`, not-null on all geographic fields

#### `stg_sellers`
- Same geographic standardization as customers (`UPPER` + `TRIM`)
- **Tests:** unique/not-null on `seller_id`

#### `stg_payments`
- Casts `payment_sequential` and `payment_installments` to integer
- Casts `payment_value` to `numeric(16,2)`
- **Tests:** foreign key to orders, accepted values for `payment_type` (`credit_card`, `boleto`, `voucher`, `debit_card`, `not_defined`)

#### `stg_reviews`
- Casts `review_score` to integer
- Renames: `review_creation_date` -> `review_created_at`, `review_answer_timestamp` -> `review_answered_at`
- **Tests:** unique/not-null on `review_id`, accepted values for score (1-5), foreign key to orders

#### `stg_geolocation`
- **Deduplicates by zip code prefix** -- Groups by `geolocation_zip_code_prefix`
- Averages latitude and longitude across multiple coordinate points per zip
- Takes `MAX(city)` and `MAX(state)` with `UPPER(TRIM(...))`
- **Result:** One row per zip code prefix with averaged coordinates
- **Tests:** unique/not-null on `zip_code_prefix`

---

## Intermediate Layer (3 Ephemeral Models)

**Materialized as:** Ephemeral (compiled as CTEs in downstream models, never stored in database)

These models contain the core business logic joins and aggregations.

### `int_orders_enriched`

**Grain:** One row per order

Joins orders with items, payments, and reviews to create a fully enriched order record.

| Computed Field | Logic |
|----------------|-------|
| `total_order_value` | `SUM(price)` from order items |
| `total_freight_value` | `SUM(freight_value)` from order items |
| `item_count` | `COUNT(*)` from order items |
| `total_payment_value` | `SUM(payment_value)` from payments |
| `max_installments` | `MAX(payment_installments)` |
| `primary_payment_type` | Payment type with highest value per order, selected via `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY payment_value DESC)` |
| `review_score` | Latest review score per order, selected via `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY review_answered_at DESC)` |
| `delivery_days` | `DATEDIFF('day', purchased_at, delivered_customer_at)` |
| `estimated_vs_actual_days` | `DATEDIFF('day', delivered_customer_at, estimated_delivery_at)` -- negative means late |

### `int_customer_orders`

**Grain:** One row per unique customer (`customer_unique_id`)

Aggregates order history from `stg_customers` joined with `int_orders_enriched`.

| Computed Field | Logic |
|----------------|-------|
| `order_count` | `COUNT(DISTINCT order_id)` |
| `total_spend` | `SUM(total_order_amount)` |
| `avg_order_value` | `AVG(total_order_amount)` |
| `first_order_at` | `MIN(purchased_at)` |
| `last_order_at` | `MAX(purchased_at)` |
| `avg_review_score` | `AVG(review_score)` |

### `int_seller_performance`

**Grain:** One row per seller

Aggregates seller-level metrics from order items, orders, and reviews.

| Computed Field | Logic |
|----------------|-------|
| `order_count` | `COUNT(DISTINCT order_id)` |
| `total_revenue` | `SUM(price + freight_value)` |
| `avg_delivery_days` | `AVG(DATEDIFF('day', purchased_at, delivered_customer_at))` |
| `avg_review_score` | `AVG(review_score)` |
| `product_count` | `COUNT(DISTINCT product_id)` |

---

## Marts Layer (6 Tables -- Star Schema)

**Materialized as:** Tables in `MARTS` schema

### Fact Tables

#### `fct_orders`

**Grain:** One row per order

Selects all fields from `int_orders_enriched` and adds a computed column:

```sql
is_delivered_late = CASE
    WHEN estimated_vs_actual_days < 0 THEN true
    ELSE false
END
```

Negative `estimated_vs_actual_days` means the order was delivered after the estimated date.

**Tests:** unique/not-null on `order_id`, not-null on `customer_id` and `order_status`

#### `fct_revenue`

**Grain:** One row per day

Daily revenue aggregation with running monthly totals.

| Field | Logic |
|-------|-------|
| `order_date` | `DATE_TRUNC('day', purchased_at)` |
| `order_month` | `DATE_TRUNC('month', purchased_at)` |
| `daily_order_count` | `COUNT(DISTINCT order_id)` |
| `daily_revenue` | `SUM(total_order_amount)` |
| `daily_freight` | `SUM(total_freight_value)` |
| `daily_avg_order_value` | `AVG(total_order_amount)` |
| `monthly_cumulative_revenue` | `SUM(daily_revenue) OVER (PARTITION BY order_month ORDER BY order_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` |

**Tests:** unique/not-null on `order_date`, positive revenue values

### Dimension Tables

#### `dim_customers`

**Grain:** One row per unique customer (`customer_unique_id`)

Features **RFM (Recency, Frequency, Monetary) segmentation** using `NTILE(5)` quintiles:

| RFM Score | Logic |
|-----------|-------|
| Recency (1-5) | `NTILE(5) OVER (ORDER BY recency_days ASC)` -- fewer days = higher score |
| Frequency (1-5) | `NTILE(5) OVER (ORDER BY order_count ASC)` -- more orders = higher score |
| Monetary (1-5) | `NTILE(5) OVER (ORDER BY total_spend ASC)` -- higher spend = higher score |

**Customer Segments:**

| Segment | Rule |
|---------|------|
| Champions | Recency >= 4 AND Frequency >= 4 AND Monetary >= 4 |
| Loyal Customers | Frequency >= 3 AND Monetary >= 3 |
| Potential Loyalists | Recency >= 4 AND Frequency <= 2 |
| At Risk | Recency <= 2 AND Frequency >= 3 |
| Lost | Recency <= 2 AND Frequency <= 2 AND Monetary <= 2 |
| Hibernating | Everything else |

#### `dim_products`

**Grain:** One row per product

- Joins `stg_products` with a seed table (`product_categories_english`) for Portuguese-to-English category translation
- Aggregates from order items and reviews: `total_orders`, `total_revenue`, `avg_review_score`

#### `dim_sellers`

**Grain:** One row per seller

Features **performance tier classification** based on revenue percentile and review score:

| Tier | Rule |
|------|------|
| Gold | Revenue >= 80th percentile AND avg_review_score >= 4.0 |
| Silver | Revenue >= 50th percentile AND avg_review_score >= 3.0 |
| Bronze | Everything else |

Uses `PERCENTILE_CONT(0.80)` and `PERCENTILE_CONT(0.50)` for dynamic threshold calculation.

#### `dim_dates`

**Grain:** One row per calendar day (2016-01-01 to 2019-12-31)

Generated via `dbt_utils.date_spine` macro.

| Field | Description |
|-------|-------------|
| `date_key` | Integer surrogate key: `YYYYMMDD` format |
| `date_day` | Calendar date |
| `day_of_week` | 0 (Monday) to 6 (Sunday), ISO standard |
| `day_of_week_name` | Monday, Tuesday, etc. |
| `day_of_month` | 1-31 |
| `day_of_year` | 1-366 |
| `week_of_year` | ISO week number |
| `month_number` | 1-12 |
| `month_name` | January, February, etc. |
| `quarter_number` | 1-4 |
| `year_number` | 2016-2019 |
| `is_weekend` | Boolean flag for Saturday/Sunday |

---

## Model Lineage

```
RAW SOURCES (ECOMMERCE.RAW)
|-- raw.orders
|-- raw.order_items
|-- raw.products
|-- raw.customers
|-- raw.sellers
|-- raw.payments
|-- raw.reviews
`-- raw.geolocation

STAGING (Views)
|-- stg_orders ──────────────┐
|-- stg_order_items ─────────┤
|-- stg_products ────────────┤
|-- stg_customers ───────────┤
|-- stg_sellers ─────────────┤
|-- stg_payments ────────────┤
|-- stg_reviews ─────────────┤
`-- stg_geolocation          │
                             v
INTERMEDIATE (Ephemeral)
|-- int_orders_enriched   <-- orders + items + payments + reviews
|-- int_customer_orders   <-- customers + int_orders_enriched
`-- int_seller_performance <-- items + orders + reviews

MARTS (Tables)
|-- fct_orders     <-- int_orders_enriched
|-- fct_revenue    <-- int_orders_enriched
|-- dim_customers  <-- stg_customers + int_customer_orders
|-- dim_products   <-- stg_products + seed + stg_order_items + stg_reviews
|-- dim_sellers    <-- stg_sellers + int_seller_performance
`-- dim_dates      <-- dbt_utils.date_spine()

SNAPSHOTS
`-- snap_orders    <-- stg_orders (tracks order_status + delivery_date changes)
```

---

## Macros

### `cents_to_dollars(column_name, precision=2)`

Currency conversion macro: `ROUND(CAST(column_name AS NUMERIC(18, 2)), precision)`

### `generate_schema_name(custom_schema_name, node)`

Custom schema routing:
- If `custom_schema_name` is provided, uses it (trimmed)
- Otherwise, uses the default `target.schema` from `profiles.yml`

---

## Tests

### Generic Tests (defined in `_staging__models.yml`)

| Test Type | Coverage |
|-----------|----------|
| `unique` | Primary keys across all models |
| `not_null` | Required columns across all models |
| `accepted_values` | `order_status`, `payment_type`, `review_score` |
| `relationships` | Foreign keys (orders -> customers, items -> orders, etc.) |
| `dbt_expectations` | Advanced data quality checks |

### Singular Tests

| Test | Logic |
|------|-------|
| `assert_positive_revenue` | Selects rows from `fct_revenue` where `total_revenue < 0`. Passes if 0 rows returned. |
| `assert_valid_order_status` | Selects rows from `fct_orders` with statuses not in the 8 valid values. Passes if 0 rows returned. |

---

## Snapshots

### `snap_orders`

Tracks historical changes to order status and delivery dates using SCD Type 2.

| Setting | Value |
|---------|-------|
| Strategy | `check` |
| Check columns | `order_status`, `order_delivered_customer_date` |
| Unique key | `order_id` |
| Hard deletes | Enabled |
| Target schema | `ECOMMERCE.SNAPSHOTS` |

When `order_status` or `delivery_date` changes, a new row is created and the old row gets an `invalidated_at` timestamp.

---

## Running dbt

```bash
# Install packages
make dbt-deps

# Run all models
make dbt-run

# Run tests
make dbt-test

# Build (run + test in DAG order)
make dbt-build

# Generate and serve documentation
make dbt-docs

# Run specific model
cd dbt_project && dbt run --select stg_orders

# Run tests for specific model
cd dbt_project && dbt test --select stg_orders
```
