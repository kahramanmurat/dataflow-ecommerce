"""
Revenue Analytics Page
=======================
Monthly trends, geographic breakdown, payment methods, and category performance.
"""

import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.snowflake_connector import get_snowflake_connection, is_demo_mode

st.set_page_config(page_title="Revenue Analytics", layout="wide")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BRAZILIAN_STATES = [
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA",
    "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN",
    "RO", "RR", "RS", "SC", "SE", "SP", "TO",
]

CATEGORIES = [
    "bed_bath_table", "health_beauty", "sports_leisure",
    "furniture_decor", "computers_accessories", "housewares",
    "watches_gifts", "telephony", "garden_tools", "auto",
    "toys", "perfumery", "electronics", "stationery", "fashion_bags",
]

PAYMENT_TYPES = ["credit_card", "boleto", "voucher", "debit_card"]

# ---------------------------------------------------------------------------
# Demo data
# ---------------------------------------------------------------------------


def _state_weights():
    w = np.ones(len(BRAZILIAN_STATES))
    w[BRAZILIAN_STATES.index("SP")] = 12
    w[BRAZILIAN_STATES.index("RJ")] = 6
    w[BRAZILIAN_STATES.index("MG")] = 5
    w[BRAZILIAN_STATES.index("RS")] = 3
    w[BRAZILIAN_STATES.index("PR")] = 3
    return w / w.sum()


def _generate_demo_revenue_data() -> pd.DataFrame:
    np.random.seed(101)
    n = 8000
    dates = pd.date_range("2017-01-01", "2018-12-31", periods=n)
    return pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(n)],
            "order_purchase_timestamp": dates,
            "customer_state": np.random.choice(BRAZILIAN_STATES, n, p=_state_weights()),
            "payment_value": np.round(np.random.lognormal(4.5, 1.0, n), 2),
            "payment_type": np.random.choice(PAYMENT_TYPES, n, p=[0.70, 0.18, 0.07, 0.05]),
            "product_category": np.random.choice(CATEGORIES, n),
        }
    )


# ---------------------------------------------------------------------------
# Cached data loader
# ---------------------------------------------------------------------------


@st.cache_data(ttl=600)
def load_revenue_data(start_date: str, end_date: str, states: list[str]) -> pd.DataFrame:
    conn = get_snowflake_connection()
    if conn is None:
        df = _generate_demo_revenue_data()
    else:
        state_filter = ""
        if states:
            quoted = ", ".join(f"'{s}'" for s in states)
            state_filter = f"AND c.state IN ({quoted})"
        query = f"""
            SELECT
                f.order_id,
                f.purchased_at AS order_purchase_timestamp,
                c.state AS customer_state,
                oi.price + oi.freight_value AS payment_value,
                f.primary_payment_type AS payment_type,
                COALESCE(p.product_category_name_english, p.product_category_name, 'unknown') AS product_category
            FROM STAGING.stg_order_items oi
            JOIN MARTS.fct_orders f ON oi.order_id = f.order_id
            LEFT JOIN STAGING.stg_customers c ON f.customer_id = c.customer_id
            LEFT JOIN MARTS.dim_products p ON oi.product_id = p.product_id
            WHERE f.purchased_at BETWEEN '{start_date}' AND '{end_date}'
            {state_filter}
        """
        df = conn.execute_query(query)

    if conn is None:
        mask = (
            (df["order_purchase_timestamp"] >= pd.Timestamp(start_date))
            & (df["order_purchase_timestamp"] <= pd.Timestamp(end_date))
        )
        if states:
            mask &= df["customer_state"].isin(states)
        df = df.loc[mask]

    df["order_purchase_timestamp"] = pd.to_datetime(df["order_purchase_timestamp"])
    return df


# ---------------------------------------------------------------------------
# Read shared filters from session state
# ---------------------------------------------------------------------------

start_date = st.session_state.get("filter_start_date", "2017-01-01")
end_date = st.session_state.get("filter_end_date", "2018-12-31")
selected_states = st.session_state.get("filter_states", [])

df = load_revenue_data(start_date, end_date, selected_states)

# ---------------------------------------------------------------------------
# Page header
# ---------------------------------------------------------------------------

st.title("Revenue Analytics")
st.markdown(
    "Deep-dive into revenue trends, geographic distribution, payment methods, "
    "and product category performance."
)

if is_demo_mode():
    st.info("Running in demo mode with synthetic data.")

# ---------------------------------------------------------------------------
# KPI row -- MoM and YoY growth
# ---------------------------------------------------------------------------

df["month"] = df["order_purchase_timestamp"].dt.to_period("M")
monthly_rev = df.groupby("month")["payment_value"].sum().sort_index()

if len(monthly_rev) >= 2:
    latest_month_rev = monthly_rev.iloc[-1]
    prev_month_rev = monthly_rev.iloc[-2]
    mom_growth = ((latest_month_rev - prev_month_rev) / prev_month_rev * 100) if prev_month_rev else 0
else:
    latest_month_rev = monthly_rev.iloc[-1] if len(monthly_rev) else 0
    mom_growth = 0

if len(monthly_rev) >= 13:
    yoy_current = monthly_rev.iloc[-1]
    yoy_prev = monthly_rev.iloc[-13]
    yoy_growth = ((yoy_current - yoy_prev) / yoy_prev * 100) if yoy_prev else 0
else:
    yoy_growth = None

total_rev = df["payment_value"].sum()
avg_monthly = monthly_rev.mean() if len(monthly_rev) else 0

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.metric("Total Revenue", f"R$ {total_rev:,.2f}")
with k2:
    st.metric("Avg Monthly Revenue", f"R$ {avg_monthly:,.2f}")
with k3:
    st.metric("MoM Growth (latest)", f"{mom_growth:+.1f}%")
with k4:
    if yoy_growth is not None:
        st.metric("YoY Growth (latest)", f"{yoy_growth:+.1f}%")
    else:
        st.metric("YoY Growth", "N/A (need 13+ months)")

st.markdown("---")

# ---------------------------------------------------------------------------
# Monthly revenue time series
# ---------------------------------------------------------------------------

st.subheader("Monthly Revenue Trend")

monthly_df = (
    monthly_rev.reset_index()
    .rename(columns={"month": "Month", "payment_value": "Revenue"})
)
monthly_df["Month"] = monthly_df["Month"].astype(str)

fig_ts = px.line(
    monthly_df,
    x="Month",
    y="Revenue",
    markers=True,
    title="Monthly Revenue (R$)",
    labels={"Revenue": "Revenue (R$)"},
)
fig_ts.update_layout(hovermode="x unified", height=400)
st.plotly_chart(fig_ts, use_container_width=True)

# ---------------------------------------------------------------------------
# Revenue by state and payment method
# ---------------------------------------------------------------------------

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Revenue by State")
    state_rev = (
        df.groupby("customer_state", as_index=False)["payment_value"]
        .sum()
        .rename(columns={"customer_state": "State", "payment_value": "Revenue"})
        .sort_values("Revenue", ascending=True)
    )
    fig_state = px.bar(
        state_rev,
        x="Revenue",
        y="State",
        orientation="h",
        title="Revenue by Customer State",
        color="Revenue",
        color_continuous_scale="Blues",
    )
    fig_state.update_layout(height=600, showlegend=False)
    st.plotly_chart(fig_state, use_container_width=True)

with col_right:
    st.subheader("Revenue by Payment Method")
    pay_rev = (
        df.groupby("payment_type", as_index=False)["payment_value"]
        .sum()
        .rename(columns={"payment_type": "Payment Method", "payment_value": "Revenue"})
    )
    fig_pay = px.pie(
        pay_rev,
        names="Payment Method",
        values="Revenue",
        title="Revenue Share by Payment Method",
        hole=0.4,
    )
    fig_pay.update_layout(height=400)
    st.plotly_chart(fig_pay, use_container_width=True)

    # -----------------------------------------------------------------------
    # Payment method table
    # -----------------------------------------------------------------------
    pay_rev["Share (%)"] = (pay_rev["Revenue"] / pay_rev["Revenue"].sum() * 100).round(1)
    pay_rev["Revenue"] = pay_rev["Revenue"].apply(lambda x: f"R$ {x:,.2f}")
    st.dataframe(pay_rev, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# Revenue by product category
# ---------------------------------------------------------------------------

st.markdown("---")
st.subheader("Revenue by Product Category (Top 15)")

cat_rev = (
    df.groupby("product_category", as_index=False)["payment_value"]
    .sum()
    .rename(columns={"product_category": "Category", "payment_value": "Revenue"})
    .sort_values("Revenue", ascending=True)
    .tail(15)
)

fig_cat = px.bar(
    cat_rev,
    x="Revenue",
    y="Category",
    orientation="h",
    title="Top 15 Product Categories by Revenue",
    color="Revenue",
    color_continuous_scale="Viridis",
)
fig_cat.update_layout(height=500, showlegend=False)
st.plotly_chart(fig_cat, use_container_width=True)

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown("---")
st.caption("DataFlow Pro Analytics | Revenue Analytics")
