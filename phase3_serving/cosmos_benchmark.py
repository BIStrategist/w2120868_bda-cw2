"""Phase 3.1 - Three-way Request Unit (RU) benchmark on the /product_id container.

(a) point read by id + partition key
(b) projected single-partition query (WHERE c.product_id = @pid, three fields)
(c) cross-partition query filtering on secondary_metric (fulfilment time, seconds)

Each operation runs once as a warm-up, then RUNS times. RU values come from the
SDK-reported x-ms-request-charge header, summed over every result page.
Output: console table + evidence/p3_ru_benchmark.json
"""
import json
import os
import statistics
import time

from azure.cosmos import CosmosClient
from dotenv import load_dotenv

load_dotenv()
client = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=os.environ["COSMOS_KEY"])
container = (client.get_database_client(os.getenv("COSMOS_DB", "warehouse_db"))
             .get_container_client(os.getenv("COSMOS_CONTAINER", "products")))
RUNS = 5


def last_charge():
    return float(client.client_connection.last_response_headers.get("x-ms-request-charge", 0))


def run_query(query, params, **kwargs):
    """Drain every page of a query; return (rows, total RU)."""
    rows, ru = [], 0.0
    pages = container.query_items(query=query, parameters=params, **kwargs).by_page()
    for page in pages:
        rows.extend(list(page))
        ru += last_charge()
    return rows, ru


def measure(name, fn):
    fn()  # warm-up (connection set-up, routing map, query plan)
    rus, ms, n_rows = [], [], 0
    for _ in range(RUNS):
        t0 = time.perf_counter()
        n_rows, ru = fn()
        ms.append((time.perf_counter() - t0) * 1000)
        rus.append(ru)
    return {
        "operation": name,
        "rows_returned": n_rows,
        "ru_median": round(statistics.median(rus), 2),
        "ru_min": round(min(rus), 2),
        "ru_max": round(max(rus), 2),
        "latency_ms_median": round(statistics.median(ms), 1),
        "runs": RUNS,
    }


def main():
    # Pick a real document deterministically: the earliest record in the container.
    sample, _ = run_query(
        "SELECT TOP 1 c.id, c.product_id FROM c ORDER BY c.event_timestamp", [],
        enable_cross_partition_query=True)
    doc_id, pid = sample[0]["id"], sample[0]["product_id"]

    # Threshold for (c): 90th percentile of secondary_metric, rounded (documented, not tuned).
    values, _ = run_query("SELECT VALUE c.secondary_metric FROM c", [],
                          enable_cross_partition_query=True)
    threshold = round(statistics.quantiles(values, n=10)[-1])
    print(f"[setup] point-read target id={doc_id[:12]}... product_id={pid}; "
          f"cross-partition threshold secondary_metric > {threshold} s (p90 of {len(values)} docs)")

    def point_read():
        item = container.read_item(item=doc_id, partition_key=pid)
        return 1 if item else 0, last_charge()

    def single_partition():
        rows, ru = run_query(
            "SELECT c.id, c.primary_metric, c.secondary_metric FROM c WHERE c.product_id = @pid",
            [{"name": "@pid", "value": pid}], partition_key=pid)
        return len(rows), ru

    def cross_partition():
        rows, ru = run_query(
            "SELECT c.id, c.product_id, c.secondary_metric FROM c WHERE c.secondary_metric > @t",
            [{"name": "@t", "value": threshold}], enable_cross_partition_query=True)
        return len(rows), ru

    results = [
        measure("(a) point read (id + partition key)", point_read),
        measure("(b) projected single-partition query", single_partition),
        measure("(c) cross-partition query on secondary_metric", cross_partition),
    ]

    print(f"\n{'operation':<50}{'rows':>6}{'RU median':>11}{'RU min-max':>14}{'ms median':>11}")
    for r in results:
        print(f"{r['operation']:<50}{r['rows_returned']:>6}{r['ru_median']:>11}"
              f"{str(r['ru_min']) + '-' + str(r['ru_max']):>14}{r['latency_ms_median']:>11}")

    os.makedirs("evidence", exist_ok=True)
    with open("evidence/p3_ru_benchmark.json", "w") as f:
        json.dump({"partition_key": "/product_id", "product_id": pid,
                   "threshold_seconds": threshold, "results": results}, f, indent=2)
    print("\n[saved] evidence/p3_ru_benchmark.json")


if __name__ == "__main__":
    main()
