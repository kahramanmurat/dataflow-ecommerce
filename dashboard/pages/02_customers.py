"""
Customer Segmentation Page
============================
Customer trends, RFM analysis, segment distribution, top customers, and
geographic heatmap.
"""

import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.snowflake_connector import get_snowflake_connection, is_demo_mode

st.set_page_config(page_title="Customer Segmentation", layout="wide")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BRAZILIAN_STATES = [
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA",
    "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN",
    "RO", "RR", "RS", "SC", "SE", "SP", "TO",
]

# Approximate latitude/longitude for each state (for the scatter-geo map)
STATE_COORDS = {
    "AC": (-8.77, -70.55), "AL": (-9.71, -35.73), "AM": (-3.07, -61.66),
    "AP": (1.41, -51.77), "BA": (-12.96, -38.51), "CE": (-3.71, -38.54),
    "DF": (-15.83, -47.86), "ES": (-19.19, -40.34), "GO": (-16.64, -49.31),
    "MA": (-2.55, -44.28), "MG": (-18.10, -44.38), "MS": (-20.51, -54.54),
    "MT": (-12.64, -55.42), "PA": (-5.53, -52.29), "PB": (-7.06, -35.55),
    "PE": (-8.28, -35.07), "PI": (-8.28, -43.68), "PR": (-24.89, -51.55),
    "RJ": (-22.84, -43.15), "RN": (-5.22, -36.52), "RO": (-11.22, -62.80),
    "RR": (1.89, -61.22), "RS": (-30.01, -51.22), "SC": (-27.33, -49.44),
    "SE": (-10.90, -37.07), "SP": (-23.55, -46.64), "TO": (-10.25, -48.25),
}

RFM_SEGMENTS = ["Champions", "Loyal", "Potential Loyal", "At Risk", "Hibernating"]

# ---------------------------------------------------------------------------
# Demo data generators
# ---------------------------------------------------------------------------


def _state_weights():
    w = np.ones(len(BRAZILIAN_STATES))
    w[BRAZILIAN_STATES.index("SP")] = 12
    w[BRAZILIAN_STATES.index("RJ")] = 6
    w[BRAZILIAN_STATES.index("MG")] = 5
    w[BRAZILIAN_STATES.index("RS")] = 3
    w[BRAZILIAN_STATES.index("PR")] = 3
    return w / w.sum()


def _generate_demo_customer_orders() -> pd.DataFrame:
    """Generate order-level data with customer information."""
    np.random.seed(202)
    n_customers = 3000
    n_orders = 8000
    customer_ids = [f"CUST-{i:06d}" for i in range(n_customers)]

    dates = pd.date_range("2017-01-01", "2018-12-31", periods=n_orders)
    return pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(n_orders)],
            "customer_unique_id": np.random.choice(customer_ids, n_orders),
            "order_purchase_timestamp": dates,
            "customer_state": np.random.choice(BRAZILIAN_STATES, n_orders, p=_state_weights()),
            "payment_value": np.round(np.random.lognormal(4.5, 1.0, n_orders), 2),
            "review_score": np.random.choice([1, 2, 3, 4, 5], n_orders, p=[0.05, 0.05, 0.10, 0.30, 0.50]),
        }
    )


def _generate_demo_rfm() -> pd.DataFrame:
    """Generate an RFM-scored customer table."""
    np.random.seed(303)
    n = 3000
    return pd.DataFrame(
        {
            "customer_unique_id": [f"CUST-{i:06d}" for i in range(n)],
            "recency_days": np.random.randint(1, 365, n),
            "frequency": np.random.poisson(2, n) + 1,
            "monetary": np.round(np.random.lognormal(5.0, 1.2, n), 2),
            "rfm_segment": np.random.choice(
                RFM_SEGMENTS, n, p=[0.15, 0.25, 0.20, 0.20, 0.20]
            ),
            "customer_state": np.random.choice(BRAZILIAN_STATES, n, p=_state_weights()),
        }
    )


# ---------------------------------------------------------------------------
# Cached data loaders
# ---------------------------------------------------------------------------


@st.cache_data(ttl=600)
def load_customer_orders(start_date: str, end_date: str, states: list[str]) -> pd.DataFrame:
    conn = get_snowflake_connection()
    if conn is None:
        df = _generate_demo_customer_orders()
    else:
        state_filter = ""
        if states:
            quoted = ", ".join(f"'{s}'" for s in states)
            state_filter = f"AND c.state IN ({quoted})"
        query = f"""
            SELECT
                f.order_id,
                c.customer_unique_id,
                f.purchased_at AS order_purchase_timestamp,
                c.state AS customer_state,
                f.total_order_amount AS payment_value,
                f.review_score
            FROM MARTS.fct_orders f
            LEFT JOIN STAGING.stg_customers c ON f.customer_id = c.customer_id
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


@st.cache_data(ttl=600)
def load_rfm_data(states: list[str]) -> pd.DataFrame:
    conn = get_snowflake_connection()
    if conn is None:
        df = _generate_demo_rfm()
    else:
        state_filter = ""
        if states:
            quoted = ", ".join(f"'{s}'" for s in states)
            state_filter = f"WHERE state IN ({quoted})"
        query = f"""
            SELECT
                customer_unique_id,
                recency_days,
                order_count AS frequency,
                total_spend AS monetary,
                rfm_segment,
                state AS customer_state
            FROM MARTS.dim_customers
            {state_filter}
        """
        df = conn.execute_query(query)

    if conn is None and states:
        df = df[df["customer_state"].isin(states)]
    return df


# ---------------------------------------------------------------------------
# Read filters
# ---------------------------------------------------------------------------

start_date = st.session_state.get("filter_start_date", "2017-01-01")
end_date = st.session_state.get("filter_end_date", "2018-12-31")
selected_states = st.session_state.get("filter_states", [])

orders_df = load_customer_orders(start_date, end_date, selected_states)
rfm_df = load_rfm_data(selected_states)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("Customer Segmentation")
st.markdown(
    "Analyze customer growth, RFM segmentation, top customers, and geographic "
    "distribution across Brazilian states."
)

if is_demo_mode():
    st.info("Running in demo mode with synthetic data.")

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------

total_customers = orders_df["customer_unique_id"].nunique()
avg_orders_per_customer = orders_df.groupby("customer_unique_id")["order_id"].nunique().mean()
avg_monetary = rfm_df["monetary"].mean()
pct_champions = (rfm_df["rfm_segment"] == "Champions").mean() * 100

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.metric("Unique Customers", f"{total_customers:,}")
with k2:
    st.metric("Avg Orders / Customer", f"{avg_orders_per_customer:.2f}")
with k3:
    st.metric("Avg Customer Value", f"R$ {avg_monetary:,.2f}")
with k4:
    st.metric("Champions (%)", f"{pct_champions:.1f}%")

st.markdown("---")

# ---------------------------------------------------------------------------
# Customer count over time
# ---------------------------------------------------------------------------

st.subheader("New Customers Over Time")

first_purchase = (
    orders_df.groupby("customer_unique_id")["order_purchase_timestamp"]
    .min()
    .reset_index()
)
first_purchase["month"] = first_purchase["order_purchase_timestamp"].dt.to_period("M").astype(str)
new_cust_monthly = (
    first_purchase.groupby("month")["customer_unique_id"]
    .nunique()
    .reset_index()
    .rename(columns={"month": "Month", "customer_unique_id": "New Customers"})
)

fig_new = px.line(
    new_cust_monthly,
    x="Month",
    y="New Customers",
    markers=True,
    title="Monthly New Customer Acquisitions",
)
fig_new.update_layout(hovermode="x unified", height=380)
st.plotly_chart(fig_new, use_container_width=True)

# ---------------------------------------------------------------------------
# RFM scatter and segment distribution
# ---------------------------------------------------------------------------

st.markdown("---")
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("RFM Segmentation Scatter")
    # Sample for performance if needed
    rfm_sample = rfm_df.sample(min(len(rfm_df), 2000), random_state=42)
    fig_rfm = px.scatter(
        rfm_sample,
        x="recency_days",
        y="monetary",
        size="frequency",
        color="rfm_segment",
        hover_data=["customer_unique_id"],
        title="Recency vs. Monetary (bubble = frequency)",
        labels={
            "recency_days": "Recency (days)",
            "monetary": "Monetary (R$)",
            "frequency": "Frequency",
            "rfm_segment": "Segment",
        },
    )
    fig_rfm.update_layout(height=480)
    st.plotly_chart(fig_rfm, use_container_width=True)

with col_right:
    st.subheader("Customer Segment Distribution")
    seg_counts = (
        rfm_df["rfm_segment"]
        .value_counts()
        .reset_index()
        .rename(columns={"rfm_segment": "Segment", "count": "Customers"})
    )
    fig_seg = px.pie(
        seg_counts,
        names="Segment",
        values="Customers",
        title="Share of Customer Segments",
        hole=0.35,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig_seg.update_layout(height=480)
    st.plotly_chart(fig_seg, use_container_width=True)

# ---------------------------------------------------------------------------
# Top customers table
# ---------------------------------------------------------------------------

st.markdown("---")
st.subheader("Top 20 Customers by Total Spend")

top_customers = (
    orders_df.groupby("customer_unique_id", as_index=False)
    .agg(
        total_spend=("payment_value", "sum"),
        order_count=("order_id", "nunique"),
        avg_review=("review_score", "mean"),
        state=("customer_state", "first"),
    )
    .sort_values("total_spend", ascending=False)
    .head(20)
    .reset_index(drop=True)
)
top_customers.index += 1
top_customers["total_spend"] = top_customers["total_spend"].apply(lambda x: f"R$ {x:,.2f}")
top_customers["avg_review"] = top_customers["avg_review"].round(2)
top_customers.columns = ["Customer ID", "Total Spend", "Orders", "Avg Review", "State"]

st.dataframe(top_customers, use_container_width=True)

# ---------------------------------------------------------------------------
# Customer geography heatmap
# ---------------------------------------------------------------------------

st.markdown("---")
st.subheader("Customer Distribution by State")

state_counts = (
    orders_df.groupby("customer_state")["customer_unique_id"]
    .nunique()
    .reset_index()
    .rename(columns={"customer_state": "State", "customer_unique_id": "Customers"})
)
state_counts["lat"] = state_counts["State"].map(lambda s: STATE_COORDS.get(s, (0, 0))[0])
state_counts["lon"] = state_counts["State"].map(lambda s: STATE_COORDS.get(s, (0, 0))[1])

fig_geo = px.scatter_geo(
    state_counts,
    lat="lat",
    lon="lon",
    size="Customers",
    color="Customers",
    hover_name="State",
    title="Customer Count by State",
    scope="south america",
    color_continuous_scale="YlOrRd",
    size_max=40,
)
fig_geo.update_geos(
    fitbounds="locations",
    visible=True,
    showcountries=True,
    countrycolor="lightgray",
)
fig_geo.update_layout(height=550)
st.plotly_chart(fig_geo, use_container_width=True)

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown("---")
st.caption("DataFlow Pro Analytics | Customer Segmentation")
