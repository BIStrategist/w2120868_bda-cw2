"""Blob-triggered validation of Stream Analytics 10-second window files (Phase 2.3).

Each new JSON file in the `streaming-sink` container holds one line per
(warehouse, 10-s window). Every window is logged as structured JSON to
Application Insights; an alert is raised when the average stock-risk ratio
is above the threshold.
"""
import json
import logging

import azure.functions as func

app = func.FunctionApp()

# COURSEWORK THRESHOLD, not an observed operational policy:
# average risk ratio (1 - stock/capacity) above 0.75 = under 25% of shelf capacity left.
THRESHOLD = 0.75


def evaluate_window(window: dict, blob_name: str) -> dict:
    """Pure function (no Azure calls) so it can be unit-tested in CI."""
    w = {k.lower(): v for k, v in window.items()}          # ASA may change field-name case
    value = float(w.get("avgmetricvalue", 0) or 0)
    return {
        "event": "LOW_CAPACITY_ALERT" if value > THRESHOLD else "window_ok",
        "blob": blob_name,
        "category": w.get("category"),
        "window_end": w.get("window_end"),
        "event_volume": w.get("eventvolume"),
        "avg_metric_value": round(value, 4),
        "max_latency_ms": w.get("maxlatencyms"),
        "threshold": THRESHOLD,
    }


@app.blob_trigger(arg_name="blob", path="streaming-sink/{name}", connection="SINK_CONN",
                  source=func.BlobSource.EVENT_GRID)
def validate_window(blob: func.InputStream):
    windows = alerts = bad = 0
    for line in blob.read().decode("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = evaluate_window(json.loads(line), blob.name)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            bad += 1
            logging.warning(json.dumps({"event": "bad_line", "blob": blob.name, "error": str(exc)}))
            continue
        windows += 1
        if record["event"] == "LOW_CAPACITY_ALERT":
            alerts += 1
            logging.warning(json.dumps(record))
        else:
            logging.info(json.dumps(record))
    logging.info(json.dumps({"event": "file_summary", "blob": blob.name,
                             "windows": windows, "alerts": alerts, "bad_lines": bad}))
