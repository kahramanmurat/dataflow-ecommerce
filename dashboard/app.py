"""
DataFlow Pro Analytics -- Main Dashboard
==========================================
Entry point for the Streamlit application.  Displays high-level KPIs and
provides sidebar filters shared across all pages.
"""

import datetime

import numpy as np
import pandas as pd
import streamlit as st

from utils.snowflake_connector import get_snowflake_connection, is_demo_mode

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="DataFlow Pro Analytics",
    page_icon=":bar_chart:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS for KPI cards
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #1e2130;
        border: 1px solid #3a3f5c;
        border-radius: 8px;
        padding: 16px;
    }
    div[data-testid="stMetric"] label {
        font-size: 0.85rem;
        color: #a3a8c3;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Demo data generators
# ---------------------------------------------------------------------------

BRAZILIAN_STATES = [
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA",
    "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN",
    "RO", "RR", "RS", "SC", "SE", "SP", "TO",
]


def _generate_demo_orders() -> pd.DataFrame:
    """Generate a realistic sample orders DataFrame for demo mode."""
    np.random.seed(42)
    n = 5000
    start = datetime.datetime(2017, 1, 1)
    end = datetime.datetime(2018, 12, 31)
    dates = pd.date_range(start, end, periods=n)

    df = pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(n)],
            "order_purchase_timestamp": dates,
            "customer_state": np.random.choice(
                BRAZILIAN_STATES, size=n, p=_state_weights()
            ),
            "payment_value": np.round(np.random.lognormal(4.5, 1.0, n), 2),
            "review_score": np.random.choice([1, 2, 3, 4, 5], size=n, p=[0.05, 0.05, 0.10, 0.30, 0.50]),
            "product_category": np.random.choice(
                [
                    "bed_bath_table", "health_beauty", "sports_leisure",
                    "furniture_decor", "computers_accessories", "housewares",
                    "watches_gifts", "telephony", "garden_tools", "auto",
                ],
                size=n,
            ),
            "payment_type": np.random.choice(
                ["credit_card", "boleto", "voucher", "debit_card"],
                size=n,
                p=[0.70, 0.18, 0.07, 0.05],
            ),
        }
    )
    return df


def _state_weights():
    """Return probability weights for Brazilian states (SP-heavy)."""
    w = np.ones(len(BRAZILIAN_STATES))
    w[BRAZILIAN_STATES.index("SP")] = 12
    w[BRAZILIAN_STATES.index("RJ")] = 6
    w[BRAZILIAN_STATES.index("MG")] = 5
    w[BRAZILIAN_STATES.index("RS")] = 3
    w[BRAZILIAN_STATES.index("PR")] = 3
    w[BRAZILIAN_STATES.index("BA")] = 2
    return w / w.sum()


# ---------------------------------------------------------------------------
# Data loading (cached)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=600)
def load_kpi_data(
    start_date: str, end_date: str, states: list[str]
) -> pd.DataFrame:
    """Load order-level data used for KPI computation."""
    conn = get_snowflake_connection()
    if conn is None:
        df = _generate_demo_orders()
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
                f.total_order_amount AS payment_value,
                f.review_score,
                'unknown' AS product_category,
                f.primary_payment_type AS payment_type
            FROM MARTS.fct_orders f
            LEFT JOIN STAGING.stg_customers c ON f.customer_id = c.customer_id
            WHERE f.purchased_at BETWEEN '{start_date}' AND '{end_date}'
            {state_filter}
        """
        df = conn.execute_query(query)

    # Apply filters to demo data as well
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
# Sidebar filters
# ---------------------------------------------------------------------------

st.sidebar.title("Filters")

if is_demo_mode():
    st.sidebar.info("Running in **demo mode** with sample data.")

default_start = datetime.date(2017, 1, 1)
default_end = datetime.date(2018, 8, 31)

date_range = st.sidebar.date_input(
    "Date range",
    value=(default_start, default_end),
    min_value=datetime.date(2016, 9, 1),
    max_value=datetime.date(2018, 10, 17),
    help="Olist dataset covers Sep 2016 – Aug 2018. Data after Aug 2018 is sparse.",
)

if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = default_start, default_end

selected_states = st.sidebar.multiselect(
    "Customer state",
    options=BRAZILIAN_STATES,
    default=[],
    help="Leave empty to include all states.",
)

# Persist filter values in session state for other pages
st.session_state["filter_start_date"] = str(start_date)
st.session_state["filter_end_date"] = str(end_date)
st.session_state["filter_states"] = selected_states

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

df = load_kpi_data(str(start_date), str(end_date), selected_states)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("DataFlow Pro Analytics")
st.markdown(
    "Real-time insights from the Brazilian E-Commerce (Olist) data pipeline."
)

if is_demo_mode():
    st.warning(
        "Snowflake is not connected. Displaying **demo data** generated from "
        "synthetic distributions that mirror the real Olist dataset."
    )

# ---------------------------------------------------------------------------
# KPI cards
# ---------------------------------------------------------------------------

total_revenue = df["payment_value"].sum()
total_orders = df["order_id"].nunique()
avg_order_value = total_revenue / total_orders if total_orders > 0 else 0
avg_review = df["review_score"].mean()

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Total Revenue",
        value=f"R$ {total_revenue:,.2f}",
    )

with col2:
    st.metric(
        label="Total Orders",
        value=f"{total_orders:,}",
    )

with col3:
    st.metric(
        label="Avg Order Value",
        value=f"R$ {avg_order_value:,.2f}",
    )

with col4:
    st.metric(
        label="Avg Review Score",
        value=f"{avg_review:.2f} / 5",
    )

# ---------------------------------------------------------------------------
# Quick charts
# ---------------------------------------------------------------------------

st.markdown("---")

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("Monthly Revenue")
    monthly = (
        df.assign(month=df["order_purchase_timestamp"].dt.to_period("M").astype(str))
        .groupby("month", as_index=False)["payment_value"]
        .sum()
        .rename(columns={"month": "Month", "payment_value": "Revenue"})
    )
    st.bar_chart(monthly, x="Month", y="Revenue", use_container_width=True)

with right_col:
    st.subheader("Orders by State (Top 10)")
    state_counts = (
        df.groupby("customer_state", as_index=False)["order_id"]
        .nunique()
        .rename(columns={"customer_state": "State", "order_id": "Orders"})
        .sort_values("Orders", ascending=False)
        .head(10)
    )
    st.bar_chart(state_counts, x="State", y="Orders", use_container_width=True)

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown("---")
st.caption(
    "DataFlow Pro Analytics | Powered by Snowflake, dbt, Airflow & Streamlit"
)
