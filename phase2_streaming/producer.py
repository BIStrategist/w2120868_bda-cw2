"""Replays Kaggle warehouse rows (Silver export) as Event Hubs events.
ORIGIN: replayed-from-kaggle. These are NOT live sensor readings."""
import asyncio
import json
import logging
import os
import signal
import uuid
from datetime import datetime, timezone

import pandas as pd
from dotenv import load_dotenv
from azure.eventhub import EventData
from azure.eventhub.aio import EventHubProducerClient
from azure.eventhub.exceptions import EventHubError

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("producer")
logging.getLogger("azure").setLevel(logging.WARNING)   # hide SDK connection chatter

RATE = int(os.getenv("RATE", "10"))              # events per second (brief: 5-20)
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"       # 1 = print instead of sending
MAX_EVENTS = int(os.getenv("MAX_EVENTS", "0"))   # 0 = all rows
SOURCE = "data/silver_export.csv"


def risk_ratio(stock: float, capacity: float) -> float:
    """1 - stock/capacity, clipped to [0, 1]. Zero/negative capacity -> 1.0 (documented rule)."""
    if capacity <= 0:
        return 1.0
    return min(max(1 - stock / capacity, 0.0), 1.0)


def event_type(row, risk: float, median_fulfil: float) -> str:
    """Documented rule, checked in this order."""
    if risk > 0.75:
        return "alert"
    if row.Order_Fulfillment_Time_sec > median_fulfil:
        return "pack"
    if row.Order_Quantity > 0:
        return "pick"
    return "rfid_scan"


def build_event(row, median_fulfil: float, replay_start: str) -> dict:
    risk = risk_ratio(float(row.Current_Stock_Level), float(row.Stock_Capacity))
    return {
        # 7-field streaming contract (brief Section 2.4)
        "event_id": str(uuid.uuid5(uuid.NAMESPACE_URL, row.record_id)),
        "product_id": str(row.product_id),
        "category": str(row.category),
        "event_type": event_type(row, risk, median_fulfil),
        "metric_value": round(risk, 4),
        "latency_ms": int(float(row.Transport_Delay_sec) * 1000),
        "event_timestamp": datetime.now(timezone.utc).isoformat(),   # REPLAY time
        # provenance labels
        "original_timestamp": str(row.Timestamp),
        "replay_start": replay_start,
        "origin": "replayed-from-kaggle",
    }


async def send_with_retry(client, events, attempts=3) -> bool:
    for attempt in range(1, attempts + 1):
        try:
            batch = await client.create_batch()
            for e in events:
                batch.add(EventData(json.dumps(e)))
            await client.send_batch(batch)
            return True
        except EventHubError as exc:
            log.warning("send failed (attempt %s/%s): %s", attempt, attempts, exc)
            await asyncio.sleep(2 ** attempt)          # back off: 2s, 4s, 8s
    return False


async def main():
    df = pd.read_csv(SOURCE).sort_values(["Timestamp", "record_id"])   # replay in source order
    if MAX_EVENTS:
        df = df.head(MAX_EVENTS)
    median_fulfil = df["Order_Fulfillment_Time_sec"].median()
    replay_start = datetime.now(timezone.utc).isoformat()
    log.info("replay_start=%s rows=%s rate=%s/s dry_run=%s", replay_start, len(df), RATE, DRY_RUN)

    stop = asyncio.Event()
    try:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop.set)    # Ctrl+C -> graceful stop
    except NotImplementedError:
        pass                                          # Windows: handled by KeyboardInterrupt below

    client = None if DRY_RUN else EventHubProducerClient.from_connection_string(
        os.environ["EVENTHUB_CONN"], eventhub_name=os.environ["EVENTHUB_NAME"])
    sent = failed = 0
    try:
        for start in range(0, len(df), RATE):
            if stop.is_set():
                break
            chunk = df.iloc[start:start + RATE]
            events = [build_event(r, median_fulfil, replay_start) for r in chunk.itertuples(index=False)]
            if DRY_RUN:
                print(json.dumps(events[0]))
                sent += len(events)
            elif await send_with_retry(client, events):
                sent += len(events)
            else:
                failed += len(events)
            if start % (RATE * 10) == 0:
                log.info("progress sent=%s failed=%s", sent, failed)
            await asyncio.sleep(1)                    # throttle to ~RATE events/sec
    except (KeyboardInterrupt, asyncio.CancelledError):
        log.info("interrupted, shutting down")
    finally:
        if client:
            await client.close()
        log.info("FINISHED sent=%s failed=%s", sent, failed)


if __name__ == "__main__":
    asyncio.run(main())
