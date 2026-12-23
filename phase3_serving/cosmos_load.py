"""Phase 3.1 - Bulk-upsert curated Silver documents into Azure Cosmos DB (Serverless).

Source : data/silver_export.csv  (local export of the Phase 1 Silver Delta table)
Target : Cosmos DB for NoSQL -> database warehouse_db / container products
         partition key /product_id
Rule   : the 1,000 earliest Silver records by event_timestamp (ties broken by record_id),
         so the selection is deterministic and repeatable.
Secrets: COSMOS_ENDPOINT and COSMOS_KEY are read from .env (never committed).
"""
import json
import os
import re
import time

import pandas as pd
from azure.cosmos import CosmosClient, PartitionKey, exceptions
from dotenv import load_dotenv

load_dotenv()
ENDPOINT = os.environ["COSMOS_ENDPOINT"]
KEY = os.environ["COSMOS_KEY"]
DB_NAME = os.getenv("COSMOS_DB", "warehouse_db")
CONTAINER_NAME = os.getenv("COSMOS_CONTAINER", "products")
SOURCE = "data/silver_export.csv"
MAX_DOCS = 1000

UNITS = {
    "primary_metric": "units (Current_Stock_Level)",
    "secondary_metric": "seconds (Order_Fulfillment_Time_sec)",
}


def request_charge(client, result=None):
    """Return the RU charge the SDK reported for the last request."""
    if result is not None and hasattr(result, "get_response_headers"):
        headers = result.get_response_headers()
    else:
        headers = client.client_connection.last_response_headers
    return float(headers.get("x-ms-request-charge", 0))


def safe_id(value):
    """Cosmos DB ids cannot contain / \\ ? or #."""
    return re.sub(r"[/\\?#]", "_", str(value))


def build_docs():
    df = pd.read_csv(
        SOURCE,
        dtype={"product_id": str, "record_id": str, "category": str,
               "Section_ID": str, "Shelf_ID": str},
    )
    df = df[df["product_id"].notna() & (df["product_id"].str.strip() != "")]
    df["event_timestamp"] = pd.to_datetime(df["event_timestamp"])
    df = df.sort_values(["event_timestamp", "record_id"]).head(MAX_DOCS)

    docs = []
    for r in df.to_dict("records"):
        docs.append({
            "id": safe_id(r["record_id"]),
            "record_id": r["record_id"],
            "product_id": r["product_id"],
            "category": r["category"],
            "primary_metric": float(r["primary_metric"]),
            "secondary_metric": float(r["secondary_metric"]),
            "target_label": int(r["target_label"]),
            "section_id": r["Section_ID"],
            "shelf_id": r["Shelf_ID"],
            "stock_capacity": float(r["Stock_Capacity"]),
            "event_timestamp": r["event_timestamp"].isoformat(),
            "units": UNITS,
            "origin": "silver-derived from Kaggle colabsss Warehouse IoT (CC0)",
        })
    return df, docs


def skew(df, key):
    counts = df[key].value_counts()
    return {
        "key": key,
        "distinct_values": int(counts.size),
        "min_docs_per_value": int(counts.min()),
        "max_docs_per_value": int(counts.max()),
        "mean_docs_per_value": round(float(counts.mean()), 2),
        "largest_value": str(counts.index[0]),
        "largest_value_share_pct": round(100 * float(counts.iloc[0]) / len(df), 2),
    }


def main():
    df, docs = build_docs()
    print(f"[source] {SOURCE}: selected {len(docs)} docs (earliest by event_timestamp)")
    print(f"[source] time range {df['event_timestamp'].min()} -> {df['event_timestamp'].max()}")
    for key in ("product_id", "category"):
        print("[skew]", json.dumps(skew(df, key)))

    client = CosmosClient(ENDPOINT, credential=KEY)
    db = client.create_database_if_not_exists(id=DB_NAME)
    container = db.create_container_if_not_exists(
        id=CONTAINER_NAME, partition_key=PartitionKey(path="/product_id")
    )
    print(f"[cosmos] database={DB_NAME} container={CONTAINER_NAME} "
          f"partition_key=/product_id (serverless: no throughput set)")

    total_ru, ok, failed = 0.0, 0, 0
    t0 = time.time()
    for i, doc in enumerate(docs, 1):
        for attempt in range(3):
            try:
                result = container.upsert_item(doc)
                total_ru += request_charge(client, result)
                ok += 1
                break
            except exceptions.CosmosHttpResponseError as err:
                if err.status_code == 429 and attempt < 2:  # throttled: back off and retry
                    time.sleep(2 ** attempt)
                    continue
                failed += 1
                print(f"[error] id={doc['id']} status={err.status_code}")
                break
        if i % 100 == 0:
            print(f"[upsert] {i}/{len(docs)} cumulative_RU={total_ru:.2f}")

    elapsed = time.time() - t0
    print(f"[done] upserted={ok} failed={failed} total_RU={total_ru:.2f} "
          f"avg_RU_per_doc={total_ru / max(ok, 1):.2f} elapsed_s={elapsed:.1f}")


if __name__ == "__main__":
    main()
