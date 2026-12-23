"""Phase 3.3 - Warehouse operations dashboard (Streamlit + Plotly).

Data source, in order of preference:
  1. Azure Cosmos DB  warehouse_db/products  (partition key /product_id)
  2. data/cosmos_snapshot.parquet  - written automatically after every successful Cosmos read,
     so the dashboard still works after the Cosmos account is torn down
  3. data/silver_export.csv        - local Silver export (first 1,000 records by event_timestamp)
Run:  streamlit run phase3_serving/app.py
"""
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
SNAPSHOT = Path("data/cosmos_snapshot.parquet")
SILVER_CSV = Path("data/silver_export.csv")
QUERY = ("SELECT c.id, c.product_id, c.category, c.primary_metric, c.secondary_metric, "
         "c.target_label, c.section_id, c.shelf_id, c.stock_capacity, c.event_timestamp FROM c")


def read_cosmos():
    from azure.cosmos import CosmosClient

    client = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=os.environ["COSMOS_KEY"])
    container = (client.get_database_client(os.getenv("COSMOS_DB", "warehouse_db"))
                 .get_container_client(os.getenv("COSMOS_CONTAINER", "products")))
    rows, ru = [], 0.0
    for page in container.query_items(QUERY, enable_cross_partition_query=True).by_page():
        rows.extend(list(page))
        ru += float(client.client_connection.last_response_headers.get("x-ms-request-charge", 0))
    return pd.DataFrame(rows), ru


def read_silver_csv():
    df = pd.read_csv(SILVER_CSV, dtype={"product_id": str, "Section_ID": str, "Shelf_ID": str})
    df = df.sort_values(["event_timestamp", "record_id"]).head(1000)
    return df.rename(columns={"record_id": "id", "Section_ID": "section_id",
                              "Shelf_ID": "shelf_id", "Stock_Capacity": "stock_capacity"})


@st.cache_data(ttl=600, show_spinner="Loading warehouse data...")
def load_data():
    """Cached for 10 minutes: filter changes re-use the result instead of re-querying Cosmos DB."""
    try:
        df, ru = read_cosmos()
        SNAPSHOT.parent.mkdir(exist_ok=True)
        df.to_parquet(SNAPSHOT, index=False)
        source = f"Azure Cosmos DB (live query, {ru:.2f} RU)"
    except Exception as err:  # noqa: BLE001  (any Cosmos failure -> fall back)
        if SNAPSHOT.exists():
            df, source = pd.read_parquet(SNAPSHOT), f"Parquet snapshot (Cosmos unavailable: {type(err).__name__})"
        else:
            df, source = read_silver_csv(), f"Local Silver CSV (Cosmos unavailable: {type(err).__name__})"
    df["event_timestamp"] = pd.to_datetime(df["event_timestamp"], utc=True)
    df["utilisation_pct"] = (100 * df["primary_metric"] / df["stock_capacity"]).round(1)
    df["status"] = df["target_label"].map({0: "normal", 1: "at-risk"})
    return df, source


st.set_page_config(page_title="Warehouse IoT Operations", layout="wide")
st.title("Warehouse IoT Operations Dashboard")
st.caption("Track EVEN - Kaggle colabsss Warehouse IoT (CC0), Silver layer, Jan 2024 source timestamps. "
           "Stock = Current_Stock_Level (units); fulfilment = Order_Fulfillment_Time_sec (seconds).")

df, source = load_data()

with st.sidebar:
    st.header("Filters")
    warehouses = sorted(df["category"].unique())
    choice = st.selectbox("Warehouse", ["All warehouses"] + warehouses)
    st.divider()
    st.caption(f"**Data source:** {source}")
    st.caption(f"**Rows loaded:** {len(df):,}")
    if st.button("Refresh data (clear cache)"):
        st.cache_data.clear()
        st.rerun()

view = df if choice == "All warehouses" else df[df["category"] == choice]

k1, k2, k3, k4 = st.columns(4)
k1.metric("Records", f"{len(view):,}")
k2.metric("At-risk share (Target = 1)", f"{100 * view['target_label'].mean():.1f}%")
k3.metric("Mean fulfilment time", f"{view['secondary_metric'].mean():.0f} s")
k4.metric("Median stock level", f"{view['primary_metric'].median():.0f} units")

left, right = st.columns([3, 2])
with left:
    st.subheader("Distribution of order fulfilment time")
    fig = px.histogram(
        view, x="secondary_metric", color="category", nbins=30, barmode="stack",
        labels={"secondary_metric": "Order fulfilment time (seconds)", "category": "Warehouse"},
    )
    fig.update_layout(yaxis_title="Number of records", legend_title_text="Warehouse")
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Mean {view['secondary_metric'].mean():.1f} s, "
               f"median {view['secondary_metric'].median():.1f} s, n = {len(view):,}.")

with right:
    st.subheader("Stock vs capacity by status")
    fig2 = px.box(
        view, x="status", y="utilisation_pct", color="status",
        labels={"utilisation_pct": "Stock / capacity (%)", "status": "Target status"},
        category_orders={"status": ["normal", "at-risk"]},
    )
    fig2.update_layout(showlegend=False)
    st.plotly_chart(fig2, width="stretch")

st.subheader("10 lowest-stock products and their locations")
st.caption("Lowest single reading per product (one row per product), then the 10 lowest overall.")
lowest = (view.sort_values(["primary_metric", "event_timestamp"])
              .drop_duplicates("product_id")
              .head(10))
table = lowest.assign(event_time=lowest["event_timestamp"].dt.strftime("%Y-%m-%d %H:%M UTC"))[
    ["product_id", "category", "section_id", "shelf_id", "primary_metric",
     "stock_capacity", "utilisation_pct", "status", "event_time"]
].rename(columns={
    "product_id": "Product", "category": "Warehouse", "section_id": "Section", "shelf_id": "Shelf",
    "primary_metric": "Stock (units)", "stock_capacity": "Capacity (units)",
    "utilisation_pct": "Stock / capacity (%)", "status": "Status", "event_time": "Reading time",
})
st.dataframe(table, hide_index=True, width="stretch")

fig3 = px.bar(
    lowest.assign(label=lowest["product_id"] + " @ " + lowest["category"] + "/" + lowest["section_id"]),
    x="primary_metric", y="label", orientation="h", color="status",
    labels={"primary_metric": "Stock (units)", "label": "Product @ warehouse/section", "status": "Status"},
)
fig3.update_layout(yaxis={"categoryorder": "total descending"})
st.plotly_chart(fig3, width="stretch")
