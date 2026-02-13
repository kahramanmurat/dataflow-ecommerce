# Streamlit Dashboard

## Overview

The Streamlit dashboard is the visualization layer that queries the Snowflake marts and surfaces interactive analytics. It features four pages covering revenue, customers, products, and sellers, plus a home page with KPI cards.

**Directory:** `dashboard/`

```
dashboard/
|-- app.py                        # Main application entrypoint
|-- utils/
|   |-- __init__.py
|   `-- snowflake_connector.py    # Database connection manager
`-- pages/
    |-- 01_revenue.py             # Revenue analytics
    |-- 02_customers.py           # Customer segmentation
    |-- 03_products.py            # Product performance
    `-- 04_sellers.py             # Seller analytics
```

---

## Connection Layer (`utils/snowflake_connector.py`)

### `SnowflakeConnection` Class

Manages Snowflake connectivity with graceful degradation.

| Method | Purpose |
|--------|---------|
| `__init__()` | Loads credentials from environment variables or Streamlit secrets |
| `__enter__()` / `__exit__()` | Context manager for safe connection lifecycle |
| `execute_query(sql)` | Executes SQL and returns results as a pandas DataFrame |
| `is_demo_mode()` | Returns `True` if Snowflake is unavailable |

**Key Features:**
- **Cached singleton** via `@st.cache_resource` -- prevents connection pool issues
- **Demo mode fallback** -- When Snowflake credentials are missing or connection fails, the dashboard generates synthetic data with realistic distributions instead of crashing

---

## Home Page (`app.py`)

### Configuration
- Wide layout
- 10-minute cached data loading (`@st.cache_data(ttl=600)`)
- Shared filters: date range picker and Brazilian state multi-select (persisted across pages)

### KPI Cards (4 columns)

| Card | Metric | Source |
|------|--------|--------|
| Total Revenue | Sum of order revenue | `fct_orders` |
| Total Orders | Count of orders | `fct_orders` |
| Avg Order Value | Revenue / Orders | Computed |
| Avg Review Score | Mean review score | `fct_orders` |

### Quick Charts
- **Monthly Revenue Trend** -- Line chart showing revenue over time
- **Orders by State** -- Bar chart of order volume by Brazilian state

---

## Page 1: Revenue Analytics (`pages/01_revenue.py`)

Deep-dive into revenue trends and breakdowns.

### Visualizations

| Chart | Type | Description |
|-------|------|-------------|
| Monthly Revenue Trend | Line chart | Revenue over time with trend line |
| MoM Growth | Metric | Month-over-month growth percentage |
| YoY Growth | Metric | Year-over-year growth percentage |
| Revenue by State | Horizontal bar | Geographic revenue distribution |
| Revenue by Payment Method | Donut/pie chart | Credit card, boleto, voucher, debit card split |
| Revenue by Product Category | Sorted bar chart | Top 15 categories by revenue |

### Data Sources
- `fct_revenue` -- Daily/monthly aggregations
- `fct_orders` -- Order-level data for geographic and payment breakdowns

---

## Page 2: Customer Segmentation (`pages/02_customers.py`)

RFM analysis, acquisition trends, and geographic distribution.

### Data Loading
- **Order history** -- From `fct_orders` joined with `dim_customers`
- **RFM data** -- Pre-computed from `dim_customers` (recency, frequency, monetary scores and segments)

### Visualizations

| Chart | Type | Description |
|-------|------|-------------|
| New Customer Acquisition | Line chart | Monthly cohorts of first-time customers |
| RFM Scatter Plot | Scatter | X = Recency, Y = Monetary, bubble size = Frequency |
| Customer Segment Distribution | Pie chart | Champions, Loyal, Potential Loyalists, At Risk, Lost, Hibernating |
| Top 20 Customers | Table | Ranked by total spend |
| Geographic Distribution | Bubble map | Customer density by Brazilian state with bubble sizing |

### RFM Segments Explained

| Segment | Description | Action |
|---------|-------------|--------|
| Champions | High recency, frequency, and monetary | Reward and retain |
| Loyal Customers | High frequency and monetary | Upsell and cross-sell |
| Potential Loyalists | Recent but low frequency | Nurture with engagement |
| At Risk | Low recency but historically active | Win-back campaigns |
| Lost | Low on all three dimensions | Re-engagement or deprioritize |
| Hibernating | Mixed signals | Monitor and test offers |

---

## Page 3: Product Performance (`pages/03_products.py`)

Product and category-level analytics.

### KPI Cards

| Card | Metric |
|------|--------|
| Total Products | Count of unique products |
| Categories | Count of unique product categories |
| Avg Price | Mean product price |
| Avg Review Score | Mean review score across products |

### Visualizations

| Chart | Type | Description |
|-------|------|-------------|
| Top 20 Products by Revenue | Colored bar chart | Color-coded by category |
| Category Revenue Comparison | Horizontal bar | All categories ranked by revenue |
| Avg Review Score by Category | Bar chart | With overall average reference line |
| Price Distribution | Histogram | Shows right-skewed lognormal distribution |
| Price vs Review Score | Scatter | Bubble size = order count |
| Product Details | Sortable table | Full product metrics |

---

## Page 4: Seller Analytics (`pages/04_sellers.py`)

Marketplace health and seller performance monitoring.

### KPI Cards

| Card | Metric |
|------|--------|
| Total Sellers | Count of active sellers |
| Total Revenue | Sum of seller revenue |
| Avg Review Score | Mean seller review score |
| Avg Delivery Time | Mean delivery days |

### Visualizations

| Chart | Type | Description |
|-------|------|-------------|
| Top 15 Sellers by Revenue | Bar chart | Color-coded by tier (Gold/Silver/Bronze) |
| Performance Tier Distribution | Pie chart | Proportion of Gold, Silver, Bronze sellers |
| Sellers by State | Grouped bar | Seller count + revenue side by side |
| Delivery Time by Tier | Box plot | Distribution of delivery days per tier |
| Review Score Distribution | Histogram | Grouped by performance tier |
| Seller Details | Sortable table | All seller metrics |

### Performance Tiers

| Tier | Criteria |
|------|----------|
| Gold | Revenue >= 80th percentile AND avg review >= 4.0 |
| Silver | Revenue >= 50th percentile AND avg review >= 3.0 |
| Bronze | Everything else |

---

## Demo Mode

When Snowflake credentials are not configured, the dashboard operates in **demo mode**:
- Generates synthetic data with realistic distributions
- All charts and KPIs render normally with sample data
- Useful for local development, demos, and testing without a Snowflake account

---

## Running the Dashboard

```bash
# Local execution
make dashboard

# Via Docker Compose
docker-compose up streamlit

# Access at http://localhost:8501
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SNOWFLAKE_ACCOUNT` | -- | Snowflake account identifier |
| `SNOWFLAKE_USER` | -- | Snowflake username |
| `SNOWFLAKE_PASSWORD` | -- | Snowflake password |
| `SNOWFLAKE_ROLE` | `ANALYTICS_ROLE` | Snowflake role |
| `SNOWFLAKE_WAREHOUSE` | `ANALYTICS_WH` | Snowflake warehouse |
| `SNOWFLAKE_DATABASE` | `ECOMMERCE` | Snowflake database |
| `SNOWFLAKE_SCHEMA` | `MARTS` | Schema to query |
