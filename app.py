# ============================================================
# FRESHMART KPI DASHBOARD (FILTERS + KPIs + DEPLOY READY)
# ============================================================

import streamlit as st
import pandas as pd
import snowflake.connector

# ------------------------------------------------------------
# PAGE CONFIG
# ------------------------------------------------------------
st.set_page_config(page_title="FreshMart Dashboard", layout="wide")

st.title("🛒 FreshMart Retail Analytics Dashboard")
st.markdown("Snowflake + Streamlit | KPI + Filters Dashboard")

# ------------------------------------------------------------
# CONNECTION
# ------------------------------------------------------------
@st.cache_resource
def get_connection():
    return snowflake.connector.connect(
        user=st.secrets["snowflake"]["user"],
        password=st.secrets["snowflake"]["password"],
        account=st.secrets["snowflake"]["account"],
        warehouse=st.secrets["snowflake"]["warehouse"],
        database=st.secrets["snowflake"]["database"],
        schema=st.secrets["snowflake"]["schema"],
        role=st.secrets["snowflake"]["role"]
    )

conn = get_connection()

@st.cache_data(ttl=600)
def run_query(query):
    return pd.read_sql(query, conn)

# ------------------------------------------------------------
# FILTERS
# ------------------------------------------------------------
st.sidebar.header("🔍 Filters")

filter_df = run_query("""
SELECT DISTINCT 
    ST.region,
    ST.store_name,
    P.category
FROM FACT_SALES S
JOIN DIM_STORES ST ON S.store_id = ST.store_id
JOIN DIM_PRODUCTS P ON S.product_id = P.product_id
""")

regions = ["All"] + list(filter_df["REGION"].dropna().unique())
stores = ["All"] + list(filter_df["STORE_NAME"].dropna().unique())
categories = ["All"] + list(filter_df["CATEGORY"].dropna().unique())

region = st.sidebar.selectbox("Region", regions)
store = st.sidebar.selectbox("Store", stores)
category = st.sidebar.selectbox("Category", categories)

# ------------------------------------------------------------
# WHERE CLAUSE
# ------------------------------------------------------------
conditions = []

if region != "All":
    conditions.append(f"ST.region = '{region}'")

if store != "All":
    conditions.append(f"ST.store_name = '{store}'")

if category != "All":
    conditions.append(f"P.category = '{category}'")

where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

# ------------------------------------------------------------
# MAIN DATA (USED FOR FILTERED KPIs)
# ------------------------------------------------------------
df = run_query(f"""
SELECT 
    S.sale_id,
    S.total_amount,
    S.quantity_sold,
    S.product_id,
    ST.store_name,
    ST.region,
    P.category
FROM FACT_SALES S
JOIN DIM_STORES ST ON S.store_id = ST.store_id
JOIN DIM_PRODUCTS P ON S.product_id = P.product_id
{where_clause}
""")

# ------------------------------------------------------------
# KPI CALCULATIONS (FILTERED)
# ------------------------------------------------------------
st.subheader("📊 Business KPIs")

if df.empty:
    st.warning("No data for selected filters")
else:
    col1, col2, col3, col4 = st.columns(4)

    # KPI 1
    stockout = run_query("""
    SELECT COUNT(*) FROM FACT_INVENTORY WHERE on_hand_qty = 0
    """).iloc[0,0]

    total_inventory = run_query("""
    SELECT COUNT(*) FROM FACT_INVENTORY
    """).iloc[0,0]

    stockout_rate = round((stockout / total_inventory) * 100, 2)

    # KPI 2
    inv_turnover = round(df["TOTAL_AMOUNT"].sum() / max(df["QUANTITY_SOLD"].mean(),1), 2)

    # KPI 3
    revenue = round(df["TOTAL_AMOUNT"].sum(), 2)

    # KPI 5
    rps = round(df["TOTAL_AMOUNT"].sum() / df["STORE_NAME"].nunique(), 2)

    col1.metric("📉 Stockout Rate (%)", stockout_rate)
    col2.metric("🔄 Inventory Turnover", inv_turnover)
    col3.metric("💰 Total Revenue", revenue)
    col4.metric("🏬 Revenue per Store", rps)

# ------------------------------------------------------------
# CATEGORY CONTRIBUTION
# ------------------------------------------------------------
st.subheader("📦 Category Contribution")

if not df.empty:
    cat_df = df.groupby("CATEGORY")["TOTAL_AMOUNT"].sum()
    cat_pct = (cat_df / cat_df.sum()) * 100
    st.bar_chart(cat_pct)

# ------------------------------------------------------------
# PROMOTION PERFORMANCE
# ------------------------------------------------------------
st.subheader("🎯 Promotion Performance")

promo_df = run_query(f"""
SELECT 
    P.promo_id,
    SUM(S.total_amount) AS SALES
FROM FACT_SALES S
JOIN FACT_PROMO P ON S.product_id = P.product_id
JOIN DIM_STORES ST ON S.store_id = ST.store_id
JOIN DIM_PRODUCTS PR ON S.product_id = PR.product_id
{where_clause}
GROUP BY P.promo_id
ORDER BY SALES DESC
""")

if not promo_df.empty:
    st.bar_chart(promo_df.set_index("PROMO_ID"))

# ------------------------------------------------------------
# STORE PERFORMANCE
# ------------------------------------------------------------
st.subheader("🏬 Store Performance")

if not df.empty:
    st.bar_chart(df.groupby("STORE_NAME")["TOTAL_AMOUNT"].sum())

# ------------------------------------------------------------
# REGION PERFORMANCE
# ------------------------------------------------------------
st.subheader("🌍 Region Performance")

if not df.empty:
    st.bar_chart(df.groupby("REGION")["TOTAL_AMOUNT"].sum())

# ------------------------------------------------------------
# ALERTS
# ------------------------------------------------------------
st.subheader("🚨 Alerts")

if stockout_rate > 0:
    st.error(f"⚠️ Stockout Rate: {stockout_rate}%")
else:
    st.success("✅ Inventory Healthy")

# ------------------------------------------------------------
# TABLE
# ------------------------------------------------------------
st.subheader("📋 Data Preview")

if not df.empty:
    st.dataframe(df.head(200), width="stretch")

st.caption("Built with Snowflake + Streamlit 🚀")