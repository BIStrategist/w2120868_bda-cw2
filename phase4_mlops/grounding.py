"""Phase 4.2 - Evidence building and grounding rules for the LLM summary (pure functions, no network).

build_evidence()  : selects 10 native records for one warehouse or product and computes truthful
                    aggregates in Python (the LLM never does the arithmetic).
validate_output() : JSON-schema check + grounding rules:
                    G1 every evidence_fields entry points at a real record/field with the exact value
                    G2 every number written in the text appears somewhere in the evidence
                    G3 no quotation marks (the model must not invent quotes or reviews)
"""
import json
import re
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator

SCHEMA = json.loads((Path(__file__).parent / "schema" / "summary_schema.json").read_text())
RECORD_FIELDS = {
    "Timestamp": "timestamp", "Warehouse_ID": "warehouse", "Section_ID": "section",
    "Product_ID": "product_id", "Current_Stock_Level": "stock_units",
    "Stock_Capacity": "capacity_units", "Temperature_C": "temperature_c",
    "Humidity_%": "humidity_pct", "Transport_Delay_sec": "transport_delay_sec",
    "Actual_Demand": "actual_demand_units", "Target": "status",
}
QUOTE_CHARS = ('"', "\u201c", "\u201d")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def load_native(path="data/raw/warehouse_iot_dataset.csv"):
    df = pd.read_csv(path)
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    return df


def build_evidence(df, warehouse=None, product=None, n=10):
    """Return the evidence dict sent to the model: group label, Python aggregates, R1..Rn records."""
    if product:
        group, part = f"product {product}", df[df["Product_ID"] == product]
    else:
        warehouse = warehouse or "W2"
        group, part = f"warehouse {warehouse}", df[df["Warehouse_ID"] == warehouse]
    if part.empty:
        raise ValueError(f"No native records for {group}")
    part = part.sort_values("Timestamp", kind="stable").tail(n)  # the n most recent readings

    records = []
    for i, row in enumerate(part.to_dict("records"), 1):
        rec = {"record_ref": f"R{i}"}
        for src, name in RECORD_FIELDS.items():
            value = row[src]
            if src == "Timestamp":
                value = value.strftime("%Y-%m-%d %H:%M")
            elif src == "Target":
                value = "at-risk" if int(value) == 1 else "normal"
            elif isinstance(value, float):
                value = round(value, 2)
            elif hasattr(value, "item"):
                value = value.item()
            rec[name] = value
        records.append(rec)

    at_risk = int((part["Target"] == 1).sum())
    aggregates = {
        "record_count": len(part),
        "time_from": part["Timestamp"].min().strftime("%Y-%m-%d %H:%M"),
        "time_to": part["Timestamp"].max().strftime("%Y-%m-%d %H:%M"),
        "at_risk_count": at_risk,
        "at_risk_share_pct": round(100 * at_risk / len(part), 1),
        "mean_stock_units": round(float(part["Current_Stock_Level"].mean()), 1),
        "min_stock_units": int(part["Current_Stock_Level"].min()),
        "mean_capacity_units": round(float(part["Stock_Capacity"].mean()), 1),
        "mean_stock_to_capacity_pct": round(float(100 * (part["Current_Stock_Level"] / part["Stock_Capacity"]).mean()), 1),
        "mean_temperature_c": round(float(part["Temperature_C"].mean()), 2),
        "max_temperature_c": round(float(part["Temperature_C"].max()), 2),
        "mean_transport_delay_sec": round(float(part["Transport_Delay_sec"].mean()), 1),
        "max_transport_delay_sec": round(float(part["Transport_Delay_sec"].max()), 1),
        "mean_actual_demand_units": round(float(part["Actual_Demand"].mean()), 1),
    }
    return {"group": group, "aggregates": aggregates, "records": records,
            "source": "Kaggle colabsss Warehouse IoT (CC0), native fields; aggregates computed in Python"}


def evidence_lookup(evidence):
    """Map (record_ref, field) -> value for AGG and every record."""
    table = {("AGG", k): v for k, v in evidence["aggregates"].items()}
    for rec in evidence["records"]:
        for k, v in rec.items():
            if k != "record_ref":
                table[(rec["record_ref"], k)] = v
    return table


def _same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 0.051
    return str(a).strip().lower() == str(b).strip().lower()


def _allowed_numbers(evidence):
    nums = set()
    for value in evidence_lookup(evidence).values():
        for token in NUMBER.findall(str(value)):
            nums.add(abs(float(token)))
    return nums


def validate_output(output, evidence):
    """Return a list of problems; an empty list means schema + grounding rules all pass."""
    problems = [f"schema: {e.message}" for e in Draft202012Validator(SCHEMA).iter_errors(output)]
    if problems:
        return problems

    table = evidence_lookup(evidence)
    for item in output["evidence_fields"]:                                       # G1
        key = (item["record_ref"], item["field"])
        if key not in table:
            problems.append(f"G1 unknown evidence {key}")
        elif not _same(item["value"], table[key]):
            problems.append(f"G1 wrong value for {key}: {item['value']} != {table[key]}")

    allowed = _allowed_numbers(evidence) | {float(i) for i in range(1, 11)}  # R1..R10 labels
    text = " ".join(output["key_findings"] + [output["recommended_action"]])
    for token in NUMBER.findall(text):                                           # G2
        if not any(abs(abs(float(token)) - a) <= 0.051 for a in allowed):
            problems.append(f"G2 number not in evidence: {token}")

    if any(q in text for q in QUOTE_CHARS):                                      # G3
        problems.append("G3 quotation marks found (possible invented quote)")
    return problems
