"""Seller Analytics Page."""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Seller Analytics", page_icon="🏪", layout="wide")
st.title("Seller Analytics")
st.markdown("Monitor seller performance, delivery metrics, and geographic distribution.")


def get_demo_data():
    """Generate demo seller data."""
    np.random.seed(42)
    states = ["SP", "RJ", "MG", "PR", "RS", "SC", "BA", "GO", "DF", "CE"]
    tiers = ["Gold", "Silver", "Bronze"]
    n_sellers = 150

    sellers = pd.DataFrame({
        "seller_id": [f"seller_{i}" for i in range(n_sellers)],
        "seller_state": np.random.choice(states, n_sellers, p=[0.3, 0.15, 0.12, 0.1, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03]),
        "total_revenue": np.random.lognormal(mean=8, sigma=1.5, size=n_sellers).round(2),
        "order_count": np.random.randint(5, 2000, n_sellers),
        "product_count": np.random.randint(1, 100, n_sellers),
        "avg_review_score": np.random.uniform(2.0, 5.0, n_sellers).round(2),
        "avg_delivery_days": np.random.uniform(3, 25, n_sellers).round(1),
        "performance_tier": np.random.choice(tiers, n_sellers, p=[0.2, 0.5, 0.3]),
    })
    return sellers


try:
    from utils.snowflake_connector import SnowflakeConnection

    @st.cache_data(ttl=600)
    def load_sellers():
        conn = SnowflakeConnection()
        conn.connect()
        return conn.execute_query("""
            SELECT
                seller_id,
                state AS seller_state,
                total_revenue,
                order_count,
                product_count,
                COALESCE(avg_review_score, 0) AS avg_review_score,
                COALESCE(avg_delivery_days, 0) AS avg_delivery_days,
                performance_tier
            FROM ECOMMERCE.MARTS.DIM_SELLERS
            ORDER BY total_revenue DESC
        """)

    sellers = load_sellers()
except Exception:
    st.sidebar.warning("Using demo data (Snowflake not connected)")
    sellers = get_demo_data()

# --- KPIs ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Sellers", f"{len(sellers):,}")
col2.metric("Total Revenue", f"R$ {sellers['total_revenue'].sum():,.0f}")
col3.metric("Avg Review Score", f"{sellers['avg_review_score'].mean():.2f}")
col4.metric("Avg Delivery Time", f"{sellers['avg_delivery_days'].mean():.1f} days")

st.divider()

# --- Top Sellers ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Top 15 Sellers by Revenue")
    top = sellers.nlargest(15, "total_revenue")
    fig = px.bar(
        top,
        x="total_revenue",
        y="seller_id",
        orientation="h",
        color="performance_tier",
        color_discrete_map={"Gold": "#FFD700", "Silver": "#C0C0C0", "Bronze": "#CD7F32"},
        labels={"total_revenue": "Revenue (R$)", "seller_id": "Seller"},
    )
    fig.update_layout(height=500, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Performance Tier Distribution")
    tier_counts = sellers["performance_tier"].value_counts().reset_index()
    tier_counts.columns = ["tier", "count"]
    fig = px.pie(
        tier_counts,
        values="count",
        names="tier",
        color="tier",
        color_discrete_map={"Gold": "#FFD700", "Silver": "#C0C0C0", "Bronze": "#CD7F32"},
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

# --- Geography ---
st.subheader("Sellers by State")
state_stats = sellers.groupby("seller_state").agg(
    seller_count=("seller_id", "count"),
    total_revenue=("total_revenue", "sum"),
    avg_review=("avg_review_score", "mean"),
).reset_index().sort_values("total_revenue", ascending=False)

fig = px.bar(
    state_stats,
    x="seller_state",
    y=["seller_count", "total_revenue"],
    barmode="group",
    labels={"value": "Value", "seller_state": "State"},
)
fig.update_layout(height=400)
st.plotly_chart(fig, use_container_width=True)

# --- Delivery & Review Metrics ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Delivery Time by Tier")
    fig = px.box(
        sellers,
        x="performance_tier",
        y="avg_delivery_days",
        color="performance_tier",
        color_discrete_map={"Gold": "#FFD700", "Silver": "#C0C0C0", "Bronze": "#CD7F32"},
        labels={"avg_delivery_days": "Avg Delivery Days", "performance_tier": "Tier"},
    )
    fig.update_layout(height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Review Score Distribution")
    fig = px.histogram(
        sellers,
        x="avg_review_score",
        nbins=30,
        color="performance_tier",
        color_discrete_map={"Gold": "#FFD700", "Silver": "#C0C0C0", "Bronze": "#CD7F32"},
        labels={"avg_review_score": "Avg Review Score"},
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

# --- Data Table ---
st.subheader("Seller Details")
st.dataframe(
    sellers.sort_values("total_revenue", ascending=False).head(50),
    use_container_width=True,
    hide_index=True,
)
