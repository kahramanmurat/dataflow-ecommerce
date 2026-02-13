"""Product Performance Analytics Page."""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Product Analytics", page_icon="📦", layout="wide")
st.title("Product Performance")
st.markdown("Analyze product and category performance across the marketplace.")


def get_demo_data():
    """Generate demo product data."""
    np.random.seed(42)
    categories = [
        "health_beauty", "computers_accessories", "furniture_decor",
        "sports_leisure", "housewares", "watches_gifts", "telephony",
        "baby", "toys", "garden_tools", "auto", "cool_stuff",
        "bed_bath_table", "perfumery", "stationery"
    ]
    n_products = 200
    return {
        "products": pd.DataFrame({
            "product_id": [f"prod_{i}" for i in range(n_products)],
            "category": np.random.choice(categories, n_products),
            "price": np.random.lognormal(mean=4, sigma=0.8, size=n_products).round(2),
            "freight_value": np.random.uniform(5, 50, n_products).round(2),
            "total_revenue": np.random.lognormal(mean=7, sigma=1.2, size=n_products).round(2),
            "order_count": np.random.randint(1, 500, n_products),
            "avg_review_score": np.random.uniform(2.5, 5.0, n_products).round(1),
            "review_count": np.random.randint(0, 200, n_products),
        }),
        "category_stats": pd.DataFrame({
            "category": categories,
            "total_revenue": np.random.lognormal(mean=10, sigma=0.8, size=len(categories)).round(2),
            "product_count": np.random.randint(20, 300, len(categories)),
            "avg_price": np.random.uniform(30, 300, len(categories)).round(2),
            "avg_review_score": np.random.uniform(3.0, 4.8, len(categories)).round(2),
            "order_count": np.random.randint(500, 15000, len(categories)),
        }),
    }


try:
    from utils.snowflake_connector import SnowflakeConnection

    @st.cache_data(ttl=600)
    def load_data():
        conn = SnowflakeConnection()
        conn.connect()
        products = conn.execute_query("""
            SELECT
                p.product_id,
                COALESCE(p.product_category_name_english, p.product_category_name, 'unknown') AS category,
                COALESCE(oi.avg_price, 0) AS price,
                COALESCE(oi.avg_freight, 0) AS freight_value,
                p.total_revenue,
                p.total_orders AS order_count,
                COALESCE(p.avg_review_score, 0) AS avg_review_score,
                COALESCE(oi.review_count, 0) AS review_count
            FROM ECOMMERCE.MARTS.DIM_PRODUCTS p
            LEFT JOIN (
                SELECT product_id,
                       AVG(price) AS avg_price,
                       AVG(freight_value) AS avg_freight,
                       COUNT(*) AS review_count
                FROM ECOMMERCE.STAGING.STG_ORDER_ITEMS
                GROUP BY product_id
            ) oi ON p.product_id = oi.product_id
            ORDER BY p.total_revenue DESC
        """)
        category_stats = conn.execute_query("""
            SELECT
                COALESCE(p.product_category_name_english, p.product_category_name, 'unknown') AS category,
                SUM(p.total_revenue) AS total_revenue,
                COUNT(*) AS product_count,
                AVG(COALESCE(oi.avg_price, 0)) AS avg_price,
                AVG(COALESCE(p.avg_review_score, 0)) AS avg_review_score,
                SUM(p.total_orders) AS order_count
            FROM ECOMMERCE.MARTS.DIM_PRODUCTS p
            LEFT JOIN (
                SELECT product_id, AVG(price) AS avg_price
                FROM ECOMMERCE.STAGING.STG_ORDER_ITEMS
                GROUP BY product_id
            ) oi ON p.product_id = oi.product_id
            GROUP BY 1
            ORDER BY 2 DESC
        """)
        return {"products": products, "category_stats": category_stats}

    data = load_data()
except Exception:
    st.sidebar.warning("Using demo data (Snowflake not connected)")
    data = get_demo_data()

products = data["products"]
category_stats = data["category_stats"]

# --- KPIs ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Products", f"{len(products):,}")
col2.metric("Categories", f"{products['category'].nunique()}")
col3.metric("Avg Price", f"R$ {products['price'].mean():,.2f}")
col4.metric("Avg Review Score", f"{products['avg_review_score'].mean():.1f} / 5.0")

st.divider()

# --- Top Products by Revenue ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Top 20 Products by Revenue")
    top_products = products.nlargest(20, "total_revenue")
    fig = px.bar(
        top_products,
        x="total_revenue",
        y="product_id",
        orientation="h",
        color="category",
        labels={"total_revenue": "Revenue (R$)", "product_id": "Product"},
    )
    fig.update_layout(height=500, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Category Revenue Comparison")
    cat_sorted = category_stats.sort_values("total_revenue", ascending=True)
    fig = px.bar(
        cat_sorted,
        x="total_revenue",
        y="category",
        orientation="h",
        color="total_revenue",
        color_continuous_scale="Blues",
        labels={"total_revenue": "Revenue (R$)", "category": "Category"},
    )
    fig.update_layout(height=500, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

# --- Review Scores by Category ---
st.subheader("Average Review Score by Category")
cat_reviews = category_stats.sort_values("avg_review_score", ascending=False)
fig = px.bar(
    cat_reviews,
    x="category",
    y="avg_review_score",
    color="avg_review_score",
    color_continuous_scale="RdYlGn",
    labels={"avg_review_score": "Avg Review Score", "category": "Category"},
)
fig.update_layout(xaxis_tickangle=-45, height=400)
fig.add_hline(y=cat_reviews["avg_review_score"].mean(), line_dash="dash", line_color="gray",
              annotation_text="Overall Average")
st.plotly_chart(fig, use_container_width=True)

# --- Price Distribution ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Price Distribution")
    fig = px.histogram(
        products,
        x="price",
        nbins=50,
        color_discrete_sequence=["#636EFA"],
        labels={"price": "Price (R$)"},
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Price vs. Review Score")
    # Filter to products with sales and valid reviews, sample for readability
    scatter_df = products[(products["price"] > 0) & (products["avg_review_score"] > 0)].copy()
    top_cats = scatter_df.groupby("category")["order_count"].sum().nlargest(10).index
    scatter_df["category_group"] = scatter_df["category"].where(scatter_df["category"].isin(top_cats), "other")
    scatter_df = scatter_df.nlargest(500, "order_count")
    fig = px.scatter(
        scatter_df,
        x="price",
        y="avg_review_score",
        size="order_count",
        color="category_group",
        hover_data=["product_id", "category"],
        labels={"price": "Price (R$)", "avg_review_score": "Avg Review", "category_group": "Category"},
        opacity=0.7,
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

# --- Data Table ---
st.subheader("Product Details")
st.dataframe(
    products.sort_values("total_revenue", ascending=False).head(50),
    use_container_width=True,
    hide_index=True,
)
