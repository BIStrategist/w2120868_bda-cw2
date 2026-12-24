"""Shared fixtures: a small synthetic warehouse dataset (CI has no access to the gitignored raw CSV)."""
import pandas as pd
import pytest


@pytest.fixture
def native_df():
    rows = []
    for i in range(12):
        stock, demand = (5 + i, 40) if i % 3 == 0 else (120 + i, 30)
        rows.append({
            "Timestamp": pd.Timestamp("2024-01-18 00:00") + pd.Timedelta(minutes=10 * i),
            "Warehouse_ID": "W2" if i < 11 else "W1", "Section_ID": f"A{i:02d}", "Product_ID": f"P1{i:02d}",
            "Current_Stock_Level": stock, "Stock_Capacity": 200, "Temperature_C": 20.5 + i,
            "Humidity_%": 45.25, "Transport_Delay_sec": 30 + i, "Actual_Demand": demand,
            "Target": int(stock < demand),
        })
    return pd.DataFrame(rows)


@pytest.fixture
def evidence(native_df):
    from grounding import build_evidence

    return build_evidence(native_df, warehouse="W2")


@pytest.fixture
def good_output(evidence):
    a = evidence["aggregates"]
    return {
        "group": evidence["group"],
        "key_findings": [
            f"{a['at_risk_count']} of {a['record_count']} recent readings are at-risk.",
            f"Mean stock is {a['mean_stock_units']} units against mean capacity {a['mean_capacity_units']} units.",
        ],
        "evidence_fields": [
            {"record_ref": "AGG", "field": "at_risk_count", "value": a["at_risk_count"]},
            {"record_ref": "R1", "field": "stock_units", "value": evidence["records"][0]["stock_units"]},
        ],
        "recommended_action": "Prioritise replenishment for sections where stock is below actual demand.",
    }
